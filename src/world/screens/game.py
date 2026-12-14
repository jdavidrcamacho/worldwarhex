"""Build the in-game screen and handle hex selection."""

import tkinter as tk
from dataclasses import replace
from pathlib import Path
from random import random
from tkinter import filedialog, messagebox, simpledialog
from typing import Callable, Optional

from .. import GAME_NAME
from ..capitals.names import validate_city_name
from ..maps.canvas import draw_map
from ..maps.combat_overlay import CombatFlash
from ..maps.hexes import Tile
from ..maps.model import WorldState
from ..maps.unit_types import UNIT_TYPES
from ..maps.units import MapUnit, validate_unit_name
from ..maps.viewport import MapViewport
from ..save_file import save_world
from .map_navigation import bind_map_navigation
from .panel_resize import DEFAULT_PANEL_WIDTH, build_panel_divider
from .province_panel import build_province_panel
from .results import show_match_results
from .theme import BACKGROUND, INK, PANEL, action_button
from .unit_panel import build_unit_panel


def show_game(
    screen: tk.Frame, world: WorldState, on_exit: Callable[[], None], save_path: Path
) -> None:
    """Populate the game screen with a map and its controls."""
    header = tk.Frame(screen, bg=BACKGROUND)
    header.pack(fill="x", padx=24, pady=(16, 8))
    tk.Label(
        header,
        text=GAME_NAME,
        bg=BACKGROUND,
        fg=INK,
        font=("TkDefaultFont", 20, "bold"),
    ).pack(side="left")
    round_label = tk.Label(
        header, text=f"Round {world.round_number}", bg=BACKGROUND, fg=INK
    )
    local_multiplayer = len(world.human_seats) > 1
    active_label = tk.Label(
        header,
        text=world.active_player.name,
        bg=BACKGROUND,
        fg=world.active_player.color,
        font=("TkDefaultFont", 11, "bold"),
        wraplength=155,
    )
    if local_multiplayer:
        active_label.pack(side="left", padx=(16, 8))
    footer = tk.Frame(screen, bg=BACKGROUND)
    footer.pack(side="bottom", fill="x", padx=24, pady=(8, 16))
    map_area = tk.Frame(screen, bg=BACKGROUND)
    map_area.pack(fill="both", expand=True)
    canvas = tk.Canvas(map_area, bg=BACKGROUND, highlightthickness=0)
    panel = tk.Frame(map_area, bg=PANEL, width=DEFAULT_PANEL_WIDTH)
    panel.pack_propagate(False)
    show_panel, hide_panel = build_panel_divider(map_area, canvas, panel)

    selected_tile = None
    unit_selected = False
    unit_destination_order = None
    pending_deploy = None
    combat_feedback = ""
    destinations = frozenset()
    tile_items = {}
    viewport = MapViewport(world.tiles)
    player_numbers = {
        player.player_id: number for number, player in enumerate(world.players, 1)
    }
    combat_flash = CombatFlash(canvas, viewport)

    def redraw(_event=None) -> None:
        """Render the current map and rebuild the canvas hit-test lookup."""
        nonlocal tile_items
        targeting = "deploy" if pending_deploy else unit_destination_order or "move"
        unit = world.unit_at(selected_tile) if targeting == "attack" else None
        if unit is not None and unit.spec.fire_range:
            targeting = "fire"
        tile_items = draw_map(
            canvas,
            world,
            selected_tile,
            viewport,
            world.units,
            destinations,
            unit_selected=unit_selected,
            pending_conquests=world.pending_conquests,
            targeting=targeting,
        )
        combat_flash.draw()

    def refresh_selection() -> None:
        """Refresh the selected panel and highlight legal destinations for pending orders."""
        nonlocal destinations
        if selected_tile is None:
            return
        if unit_selected:
            unit = world.unit_at(selected_tile)
            if unit is not None:
                number = player_numbers[unit.controller]
                available_moves = world.movement_tiles(selected_tile)
                landing_tiles = world.landing_tiles(selected_tile)
                attack_tiles = world.attack_tiles(selected_tile)
                if unit_destination_order == "move":
                    destinations = frozenset(available_moves)
                elif unit_destination_order == "deploy":
                    destinations = frozenset(landing_tiles)
                elif unit_destination_order == "attack":
                    destinations = frozenset(attack_tiles)
                else:
                    destinations = frozenset()
                province.pack_forget()
                refresh_unit(
                    unit,
                    world.players[number - 1],
                    number,
                    bool(available_moves),
                    unit_destination_order is not None,
                    world.round_number,
                    world.can_conquer(selected_tile)
                    if unit.spec.can_conquer
                    else bool(landing_tiles),
                    bool(attack_tiles),
                    combat_feedback,
                    world.can_issue_orders
                    and unit.controller == world.active_player.player_id,
                )
                unit_panel.pack(fill="both", expand=True)
                return
        unit_panel.pack_forget()
        province.pack(fill="both", expand=True)
        if pending_deploy:
            destinations = frozenset(
                world.deployment_tiles(selected_tile, pending_deploy)
            )
            message = f"Deploy {UNIT_TYPES[pending_deploy].name}\nChoose a highlighted hex · Esc cancels"
        else:
            destinations = frozenset()
            message = combat_feedback
        refresh_province(world, selected_tile, message)

    def resolve_attack(target: Tile) -> Tile:
        """Apply a targeted attack and return the tile that should remain selected."""
        nonlocal world, unit_selected, combat_feedback
        attacker = world.unit_at(selected_tile)
        defender = world.unit_at(target)
        world, exchange = world.attack(
            selected_tile, world.graph.index(target), random()
        )
        if exchange is None:
            return selected_tile
        combat_flash.show(selected_tile, target, exchange)
        outcome = "Exchange won" if exchange.attacker_won else "Exchange lost"
        combat_feedback = f"{outcome} · Dealt {exchange.defender_damage}, took {exchange.attacker_damage}"
        if exchange.defender_damage == defender.health:
            combat_feedback += "\nEnemy unit destroyed"
        if exchange.attacker_damage == attacker.health:
            combat_feedback += "\nYour unit was destroyed"
            unit_selected = False
            return selected_tile
        return target if world.unit_at(selected_tile) is None else selected_tile

    def select_tile(event: tk.Event) -> None:
        """Handle a map click as either an order destination or a new selection."""
        nonlocal \
            selected_tile, \
            pending_deploy, \
            world, \
            unit_selected, \
            unit_destination_order, \
            combat_feedback
        canvas.focus_set()
        items = [
            item
            for item in canvas.find_overlapping(event.x, event.y, event.x, event.y)
            if item in tile_items
        ]
        if items:
            combat_feedback = ""
            target = tile_items[items[-1]]
            destination = world.graph.index(target)
            if pending_deploy:
                if destination not in destinations:
                    return
                world = world.deploy(selected_tile, pending_deploy, destination)
                pending_deploy = None
                unit_selected = True
            elif unit_destination_order:
                if destination not in destinations:
                    return
                if unit_destination_order == "deploy":
                    world = world.land_fleet(selected_tile, destination)
                elif unit_destination_order == "attack":
                    target = resolve_attack(target)
                else:
                    world = world.move(selected_tile, destination)
                unit_destination_order = None
            else:
                unit_selected = (
                    "map-unit" in canvas.gettags(items[-1])
                    and world.unit_at(target) is not None
                )
            selected_tile = target
            refresh_selection()
            show_panel()
            redraw()

    def close_panel() -> None:
        """Clear selection and targeting, hide the details panel, and redraw the map."""
        nonlocal \
            selected_tile, \
            pending_deploy, \
            destinations, \
            unit_selected, \
            unit_destination_order
        selected_tile = None
        pending_deploy = None
        unit_selected = False
        unit_destination_order = None
        destinations = frozenset()
        hide_panel()
        redraw()

    def cancel_selection(_event: tk.Event) -> None:
        """Cancel active targeting first, or close the panel if no order is pending."""
        nonlocal pending_deploy, unit_destination_order
        if pending_deploy or unit_destination_order:
            pending_deploy = None
            unit_destination_order = None
            refresh_selection()
            redraw()
        else:
            close_panel()

    def rename_capital() -> None:
        """Prompt for and validate a new name for the selected controlled capital."""
        nonlocal world
        if (
            not world.can_issue_orders
            or world.owner(selected_tile) is not world.active_player
        ):
            return
        player = world.capital_player(selected_tile)
        if player is None or not world.can_manage(selected_tile):
            return
        name = simpledialog.askstring(
            "Rename capital",
            "City name",
            initialvalue=player.capital_name,
            parent=screen,
        )
        if name is None:
            return
        try:
            name = validate_city_name(name)
        except ValueError as error:
            messagebox.showerror("Could not rename capital", str(error), parent=screen)
            return
        world = world.update_player(replace(player, capital_name=name))
        refresh_selection()

    def increase_resources(resources: tuple[str, ...]) -> None:
        """Apply legal increases at the selected province and refresh once."""
        nonlocal world, selected_tile
        if (
            selected_tile is not None
            and world.owner(selected_tile) is world.active_player
        ):
            index = world.graph.index(selected_tile)
            for resource in resources:
                world = world.increase_resource(resource, world.tiles[index])
            selected_tile = world.tiles[index]
            refresh_selection()
            redraw()

    def produce_unit(unit: str) -> None:
        """Queue a unit for the selected province and update its production controls."""
        nonlocal world
        if (
            selected_tile is not None
            and world.owner(selected_tile) is world.active_player
        ):
            world = world.produce(selected_tile, unit)
            refresh_selection()

    def deploy_unit(unit: str) -> None:
        """Enter deployment targeting for a ready unit with a legal destination."""
        nonlocal pending_deploy
        if (
            selected_tile is not None
            and world.owner(selected_tile) is world.active_player
            and world.can_deploy(selected_tile, unit)
        ):
            pending_deploy = unit
            canvas.focus_set()
            refresh_selection()
            redraw()

    def editable_unit() -> Optional[MapUnit]:
        """Return the selected unit only when the active player can give it orders."""
        if not world.can_issue_orders or selected_tile is None:
            return None
        unit = world.unit_at(selected_tile)
        if unit is None or unit.controller != world.active_player.player_id:
            return None
        return unit

    def rename_unit() -> None:
        """Prompt for a unit name and spend its rename action if the name is valid."""
        nonlocal world
        unit = editable_unit()
        if unit is None or not unit.can_use_action("rename", world.round_number):
            return
        name = simpledialog.askstring(
            "Rename unit", "Unit name", initialvalue=unit.display_name, parent=screen
        )
        if name is None:
            return
        try:
            name = validate_unit_name(name)
        except ValueError as error:
            messagebox.showerror("Could not rename unit", str(error), parent=screen)
            return
        world = world.update_unit(
            replace(unit.use_action("rename", world.round_number), name=name)
        )
        refresh_selection()

    def start_move() -> None:
        """Enter movement targeting and highlight the selected unit's destinations."""
        nonlocal unit_destination_order
        if editable_unit() is None:
            return
        unit_destination_order = "move"
        canvas.focus_set()
        refresh_selection()
        redraw()

    def delete_unit() -> None:
        """Confirm removal of an eligible unit and refresh the map and panel."""
        nonlocal world, unit_selected
        unit = editable_unit()
        if (
            unit is None
            or not unit.can_move(world.round_number)
            or unit_destination_order
        ):
            return
        if not messagebox.askyesno(
            "Delete unit",
            f"Delete {unit.display_name} and free its unit slot?",
            default=messagebox.NO,
            parent=screen,
        ):
            return
        world = world.delete_unit(selected_tile)
        unit_selected = False
        refresh_selection()
        redraw()

    def queue_recovery(stat: str) -> None:
        """Schedule recovery of the selected unit's named statistic."""
        nonlocal world
        unit = editable_unit()
        if unit is None:
            return
        world = world.update_unit(unit.queue_recovery(stat))
        refresh_selection()

    def use_unit_order(action: str) -> None:
        """Queue conquest immediately or begin targeting for deployment or attack."""
        nonlocal world, unit_destination_order, combat_feedback
        if unit_destination_order:
            return
        unit = editable_unit()
        if unit is not None:
            if action == "conquer":
                world = world.conquer(selected_tile)
            elif action == "deploy":
                if world.landing_tiles(selected_tile):
                    unit_destination_order = "deploy"
                    canvas.focus_set()
            elif action == "attack" and world.attack_tiles(selected_tile):
                combat_feedback = ""
                unit_destination_order = "attack"
                canvas.focus_set()
            refresh_selection()
            redraw()

    def result_text() -> str:
        """Return the winner's display text or the draw label."""
        if world.result.winner_id is None:
            return "Draw"
        winner = next(
            player
            for player in world.players
            if player.player_id == world.result.winner_id
        )
        return f"{winner.name} wins"

    def show_result() -> None:
        """Show the final round, standings, and cumulative statistics."""
        show_match_results(screen, world, result_text())

    def refresh_turn() -> None:
        """Update the header and primary button for active play, spectating, or results."""
        round_label.configure(text=f"Round {world.round_number}")
        if world.result:
            active_label.configure(text=result_text(), fg=INK)
            next_button.configure(text="Results", command=show_result)
        elif not world.human_seats:
            active_label.configure(text="Spectating", fg=INK)
            next_button.configure(text="Next round")
        else:
            active_label.configure(
                text=world.active_player.name, fg=world.active_player.color
            )
            next_button.configure(
                text="Next turn" if len(world.human_seats) > 1 else "Next round"
            )
        if local_multiplayer or world.result or not world.human_seats:
            active_label.pack(side="left", padx=(16, 8))

    def next_turn() -> None:
        """Advance play, reconcile the selection with the new state, and announce any result."""
        nonlocal \
            world, \
            combat_feedback, \
            pending_deploy, \
            unit_destination_order, \
            unit_selected
        combat_feedback = ""
        previous_player = world.active_player
        combat_flash.clear()
        world = world.next_turn(on_combat=combat_flash.show)
        if world.result or world.active_player.player_id != previous_player.player_id:
            close_panel()
        else:
            pending_deploy = None
            unit_destination_order = None
            if unit_selected:
                unit_selected = world.unit_at(selected_tile) is not None
            refresh_selection()
            redraw()
        refresh_turn()
        if world.result:
            show_result()

    def save_game() -> None:
        """Prompt for a save path and report write failures without leaving the map."""
        filename = filedialog.asksaveasfilename(
            parent=screen,
            title="Save game",
            initialfile=save_path.name,
            initialdir=save_path.parent,
            defaultextension=".json",
            filetypes=[(f"{GAME_NAME} save", "*.json")],
        )
        if filename:
            try:
                save_world(Path(filename), world)
            except OSError as error:
                messagebox.showerror("Could not save game", str(error), parent=screen)

    def show_players() -> None:
        """Show which player name corresponds to each numbered map badge."""
        messagebox.showinfo(
            "Players",
            "\n".join(
                f"{number} · {player.name}"
                for number, player in enumerate(world.players, 1)
            ),
            parent=screen,
        )

    next_button = action_button(
        header, text="Next round", command=next_turn, primary=True
    )
    next_button.pack(side="right")
    refresh_turn()
    round_label.pack(side="right", padx=(0, 8))
    action_button(footer, text="Exit", command=on_exit).pack(side="right")
    action_button(footer, text="Save game", command=save_game).pack(
        side="right", padx=(0, 8)
    )
    action_button(footer, text="Players", width=7, command=show_players).pack(
        side="right", padx=(0, 8)
    )
    action_button(panel, text="Close", command=close_panel).pack(
        side="bottom", anchor="w", padx=12, pady=(4, 12)
    )
    province, refresh_province = build_province_panel(
        panel, rename_capital, increase_resources, produce_unit, deploy_unit
    )
    unit_panel, refresh_unit = build_unit_panel(
        panel, rename_unit, start_move, delete_unit, queue_recovery, use_unit_order
    )
    canvas.pack(side="left", fill="both", expand=True)
    canvas.bind("<Configure>", redraw)
    canvas.bind("<Button-1>", select_tile)
    canvas.bind("<Escape>", cancel_selection)
    bind_map_navigation(canvas, footer, viewport, redraw)
