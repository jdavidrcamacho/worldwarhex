"""Build the in-game screen and handle hex selection."""

import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog
from typing import Callable

from ..capitals.names import validate_city_name
from ..maps.canvas import draw_map
from ..maps.model import WorldState
from ..maps.production import UNIT_LABELS
from ..maps.units import validate_unit_name
from ..maps.viewport import MapViewport
from ..save_file import save_world
from .hex_stats import build_hex_stats
from .map_navigation import bind_map_navigation
from .panel_resize import DEFAULT_PANEL_WIDTH, build_panel_divider
from .theme import BACKGROUND, INK, MUTED, PANEL, action_button
from .unit_controls import build_unit_controls
from .unit_panel import build_unit_panel


def show_game(
    screen: tk.Frame, world: WorldState, on_exit: Callable[[], None], save_path: Path
) -> None:
    """Populate the game screen with a map and its controls."""
    header = tk.Frame(screen, bg=BACKGROUND)
    header.pack(fill="x", padx=24, pady=(16, 8))
    tk.Label(
        header,
        text="World",
        bg=BACKGROUND,
        fg=INK,
        font=("TkDefaultFont", 24, "bold"),
    ).pack(side="left")
    round_label = tk.Label(
        header, text=f"Round {world.round_number}", bg=BACKGROUND, fg=INK
    )
    footer = tk.Frame(screen, bg=BACKGROUND)
    footer.pack(side="bottom", fill="x", padx=24, pady=(8, 16))
    map_area = tk.Frame(screen, bg=BACKGROUND)
    map_area.pack(fill="both", expand=True)
    canvas = tk.Canvas(map_area, bg=BACKGROUND, highlightthickness=0)
    panel = tk.Frame(map_area, bg=PANEL, width=DEFAULT_PANEL_WIDTH)
    panel.pack_propagate(False)
    show_panel, hide_panel = build_panel_divider(map_area, canvas, panel)
    province = tk.Frame(panel, bg=PANEL)
    title_row = tk.Frame(province, bg=PANEL)
    title_text = tk.Frame(title_row, bg=PANEL)
    panel_title = tk.Label(
        title_text, bg=PANEL, fg=INK, font=("TkDefaultFont", 11, "bold")
    )
    owner_label = tk.Label(
        title_text,
        bg=PANEL,
        fg=MUTED,
    )
    deployment_status = tk.Label(
        province, bg=PANEL, fg=INK, justify="left", wraplength=300
    )

    selected_tile = None
    unit_selected = False
    unit_destination_order = None
    pending_deploy = None
    destinations = frozenset()
    tile_items = {}
    viewport = MapViewport(world.tiles)

    def redraw(_event=None) -> None:
        nonlocal tile_items
        tile_items = draw_map(
            canvas,
            world.tiles,
            world.players,
            selected_tile,
            viewport,
            world.units,
            destinations,
            unit_selected=unit_selected,
            pending_conquests=world.pending_conquests,
        )

    def refresh_resources_and_units() -> None:
        nonlocal destinations
        if selected_tile is None:
            return
        if unit_selected:
            unit = world.unit_at(selected_tile)
            if unit is not None:
                available_moves = world.movement_tiles(selected_tile)
                landing_tiles = world.landing_tiles(selected_tile)
                if unit_destination_order == "move":
                    destinations = frozenset(available_moves)
                elif unit_destination_order == "deploy":
                    destinations = frozenset(landing_tiles)
                else:
                    destinations = frozenset()
                province.pack_forget()
                refresh_unit(
                    unit,
                    bool(available_moves),
                    unit_destination_order is not None,
                    world.round_number,
                    world.can_conquer(selected_tile)
                    if unit.kind == "division"
                    else bool(landing_tiles),
                )
                unit_panel.pack(fill="both", expand=True)
                return
        unit_panel.pack_forget()
        province.pack(fill="both", expand=True)
        owner = world.owner(selected_tile)
        capital = owner is not None and selected_tile is owner.start
        resources = world.resources_at(selected_tile)
        editable = owner is world.players[0]
        panel_title.configure(
            text=owner.capital_name if capital else selected_tile.terrain
        )
        if owner:
            owner_label.configure(text=f"({owner.name})")
            owner_label.pack(fill="x")
        else:
            owner_label.pack_forget()
        if editable and capital:
            rename_button.pack(
                side="right", before=title_text, padx=(12, 0), anchor="n"
            )
        else:
            rename_button.pack_forget()
        available = None
        if editable and resources is not None:
            available = world.available_production(selected_tile)
        refresh_stats(resources, editable, world.increases_at(selected_tile), available)
        refresh_units(world, selected_tile)
        if pending_deploy:
            destinations = frozenset(
                world.deployment_tiles(selected_tile, pending_deploy)
            )
            deployment_status.configure(
                text=f"Deploy {UNIT_LABELS[pending_deploy]}\nChoose a highlighted hex · Esc cancels"
            )
            deployment_status.pack(fill="x", padx=12, pady=(12, 0), after=title_row)
        else:
            destinations = frozenset()
            deployment_status.pack_forget()

    def select_tile(event: tk.Event) -> None:
        nonlocal \
            selected_tile, \
            pending_deploy, \
            world, \
            unit_selected, \
            unit_destination_order
        canvas.focus_set()
        items = canvas.find_overlapping(event.x, event.y, event.x, event.y)
        if items:
            target = tile_items[items[-1]]
            destination = world.tiles.index(target)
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
                else:
                    world = world.move(selected_tile, destination)
                unit_destination_order = None
            else:
                unit = world.unit_at(target)
                unit_selected = (
                    "map-unit" in canvas.gettags(items[-1])
                    and unit is not None
                    and unit.controller == "human"
                )
            selected_tile = target
            refresh_resources_and_units()
            show_panel()
            redraw()

    def close_panel() -> None:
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
        nonlocal pending_deploy, unit_destination_order
        if pending_deploy or unit_destination_order:
            pending_deploy = None
            unit_destination_order = None
            refresh_resources_and_units()
            redraw()
        else:
            close_panel()

    def rename_capital() -> None:
        nonlocal world
        human, computer = world.players
        name = simpledialog.askstring(
            "Rename capital",
            "City name",
            initialvalue=human.capital_name,
            parent=screen,
        )
        if name is None:
            return
        try:
            name = validate_city_name(name)
        except ValueError as error:
            messagebox.showerror("Could not rename capital", str(error), parent=screen)
            return
        world = replace(world, players=(replace(human, capital_name=name), computer))
        panel_title.configure(text=name)

    def increase_resource(resource: str) -> None:
        nonlocal world, selected_tile
        if selected_tile is not None and world.owner(selected_tile) is world.players[0]:
            index = world.tiles.index(selected_tile)
            world = world.increase_resource(resource, selected_tile)
            selected_tile = world.tiles[index]
            refresh_resources_and_units()
            redraw()

    def produce_unit(unit: str) -> None:
        nonlocal world
        if selected_tile is not None and world.owner(selected_tile) is world.players[0]:
            world = world.produce(selected_tile, unit)
            refresh_resources_and_units()

    def deploy_unit(unit: str) -> None:
        nonlocal pending_deploy
        if (
            selected_tile is not None
            and world.owner(selected_tile) is world.players[0]
            and world.can_deploy(selected_tile, unit)
        ):
            pending_deploy = unit
            canvas.focus_set()
            refresh_resources_and_units()
            redraw()

    def rename_unit() -> None:
        nonlocal world
        unit = world.unit_at(selected_tile)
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
        refresh_resources_and_units()

    def start_move() -> None:
        nonlocal unit_destination_order
        unit_destination_order = "move"
        canvas.focus_set()
        refresh_resources_and_units()
        redraw()

    def delete_unit() -> None:
        nonlocal world, unit_selected
        unit = world.unit_at(selected_tile)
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
        refresh_resources_and_units()
        redraw()

    def queue_recovery(stat: str) -> None:
        nonlocal world
        unit = world.unit_at(selected_tile)
        world = world.update_unit(unit.queue_recovery(stat))
        refresh_resources_and_units()

    def use_unit_order(action: str) -> None:
        nonlocal world, unit_destination_order
        if unit_destination_order:
            return
        unit = world.unit_at(selected_tile)
        if unit is not None:
            if action == "conquer":
                world = world.conquer(selected_tile)
            elif action == "deploy":
                if world.landing_tiles(selected_tile):
                    unit_destination_order = "deploy"
                    canvas.focus_set()
            else:
                world = world.update_unit(unit.use_action(action, world.round_number))
            refresh_resources_and_units()
            redraw()

    def next_round() -> None:
        nonlocal world
        world = world.next_round()
        round_label.configure(text=f"Round {world.round_number}")
        refresh_resources_and_units()
        redraw()

    def save_game() -> None:
        filename = filedialog.asksaveasfilename(
            parent=screen,
            title="Save game",
            initialfile=save_path.name,
            initialdir=save_path.parent,
            defaultextension=".json",
            filetypes=[("World save", "*.json")],
        )
        if filename:
            try:
                save_world(Path(filename), world)
            except OSError as error:
                messagebox.showerror("Could not save game", str(error), parent=screen)

    action_button(header, text="Next round", command=next_round, primary=True).pack(
        side="right"
    )
    round_label.pack(side="right", padx=(0, 8))
    action_button(footer, text="Exit", command=on_exit).pack(side="right")
    action_button(footer, text="Save game", command=save_game).pack(
        side="right", padx=(0, 8)
    )
    title_row.pack(side="top", fill="x", padx=12, pady=(16, 0))
    title_text.pack(side="left", fill="x", expand=True, anchor="n")
    panel_title.pack(fill="x")

    def wrap_title(event: tk.Event) -> None:
        width = max(1, event.width - 4)
        panel_title.configure(wraplength=width)
        owner_label.configure(wraplength=width)

    title_text.bind("<Configure>", wrap_title)
    rename_button = action_button(
        title_row, text="Rename", command=rename_capital, width=9
    )
    action_button(panel, text="Close", command=close_panel).pack(
        side="bottom", anchor="w", padx=12, pady=(4, 12)
    )
    refresh_stats = build_hex_stats(province, increase_resource)
    refresh_units = build_unit_controls(province, produce_unit, deploy_unit)
    unit_panel, refresh_unit = build_unit_panel(
        panel, rename_unit, start_move, delete_unit, queue_recovery, use_unit_order
    )
    canvas.pack(side="left", fill="both", expand=True)
    canvas.bind("<Configure>", redraw)
    canvas.bind("<Button-1>", select_tile)
    canvas.bind("<Escape>", cancel_selection)
    bind_map_navigation(canvas, footer, viewport, redraw)
