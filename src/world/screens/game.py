"""Build the in-game screen and handle hex selection."""

import tkinter as tk
from dataclasses import replace
from pathlib import Path
from random import random
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable, Optional

from .. import GAME_NAME
from ..maps.canvas import draw_map
from ..maps.combat_overlay import CombatFlash
from ..maps.display import MODES
from ..maps.hexes import Tile
from ..maps.model import Player, WorldState
from ..maps.unit_markers import marker_ink
from ..maps.unit_types import UNIT_TYPES
from ..maps.units import STAT_ACTIONS, MapUnit, validate_unit_name
from ..maps.viewport import MapViewport
from ..rules.game_mode import GameMode
from ..rules.victory import land_counts
from ..save_file import autosave, save_world
from .combat_preview import combat_prompt
from .computer_turn import ComputerTurn, Step
from .icons import make_icon
from .map_navigation import bind_map_navigation
from .minimap import Minimap
from .panel_resize import DEFAULT_PANEL_WIDTH, build_panel_body, build_panel_divider
from .preferences import apply_theme, preferences, settings
from .province_panel import build_province_panel
from .results import show_match_results
from .round_summary import round_summary
from .theme import BACKGROUND, INK, PANEL, action_button
from .timeline import resources, snapshot
from .unit_panel import build_unit_panel


def show_game(
    screen: tk.Frame, world: WorldState, on_exit: Callable[[], None], save_path: Path
) -> None:
    """Populate the game screen with a map and its controls."""
    display = settings(screen)
    display.mode = "Standard"
    frames = [snapshot(world)]
    bar = tk.Frame(screen, bg="#183337", pady=4)
    bar.pack(fill="x")
    totals = []
    for field in ("manpower", "food", "energy", "factories"):
        icon = make_icon(bar, field)
        label = tk.Label(
            bar,
            image=icon,
            compound="left",
            font=("TkDefaultFont", 10, "bold"),
            bg="#183337",
            fg="#fff4d8",
        )
        label.image = icon
        label.pack(side="left", expand=True)
        totals.append(label)

    last_totals = None

    def update_resources(state, player):
        nonlocal last_totals
        if (
            last_totals is not None
            and last_totals[0] is state
            and last_totals[1] == player
        ):
            return
        last_totals = (state, player)
        goal = state.victory_settings.label
        if state.victory_settings.mode == GameMode.TERRITORIAL_DOMINATION:
            counts = land_counts(state)
            total = sum(counts.values())

            # Never round a player up to the victory threshold.
            def share(key):
                return f"{counts[key] * 1000 // total / 10:g}%"

            shares = [
                f"P{i} {share(p.player_id)}" for i, p in enumerate(state.players, 1)
            ]
            goal += "    " + "   ".join(shares) + f"   Neutral {share(None)}"
        progress.configure(text=goal)
        seat = state.players.index(player)
        values = resources(state, player)
        previous = next(
            (frame for frame in reversed(frames) if frame[0] < state.round_number),
            frames[0],
        )[2][seat][5:]
        for label, value, old in zip(totals, values, previous):
            delta = value - old
            label.configure(
                text=f"  {value:,}" + (f"\n{delta:+,}" if delta else ""),
                fg="#95ecc4" if delta > 0 else "#ff998f" if delta < 0 else "#fff4d8",
            )

    def results(title):
        current = snapshot(world)
        timeline = [f for f in frames if f[0] < world.round_number] + [current]
        show_match_results(screen, world, title, summary, timeline)
        apply_theme(screen)

    progress = tk.Label(
        screen, bg=BACKGROUND, fg=INK, wraplength=590, font=("TkDefaultFont", 9, "bold")
    )
    progress.pack(fill="x")
    header = tk.Frame(screen, bg=BACKGROUND)
    header.pack(fill="x", padx=10, pady=(8, 6))
    tools = tk.Frame(header, bg=BACKGROUND)
    tools.pack(side="left")
    heading = tk.Frame(tools, bg=BACKGROUND)
    heading.pack(fill="x")
    tk.Label(
        heading,
        text=GAME_NAME,
        bg=BACKGROUND,
        fg=INK,
        font=("TkDefaultFont", 14, "bold"),
    ).pack(side="left")
    counts = tk.Label(
        heading,
        bg=BACKGROUND,
        fg=INK,
        justify="left",
        font=("TkDefaultFont", 9, "bold"),
    )
    counts.pack(side="right", padx=(8, 0))
    turn_info = tk.Frame(header, bg=BACKGROUND)
    round_label = tk.Label(turn_info, bg=BACKGROUND, fg=INK)
    round_label.pack()
    active_label = tk.Label(
        turn_info,
        bg=BACKGROUND,
        fg=INK,
        font=("TkDefaultFont", 10, "bold"),
        wraplength=108,
    )
    active_label.pack()
    views = tk.Frame(screen, bg=BACKGROUND)
    views.pack(fill="x", padx=8, pady=(0, 4))
    mode = ttk.Combobox(views, values=tuple(MODES), state="readonly", width=15)
    mode.set(display.mode)
    mode.grid(row=0, column=0)
    views.columnconfigure(1, weight=1, minsize=170)
    views.columnconfigure(3, weight=1)
    legend = tk.Label(
        views,
        bg=BACKGROUND,
        fg=INK,
        font=("TkDefaultFont", 9),
        text=MODES[display.mode],
        anchor="w",
        justify="left",
    )
    legend.grid(row=0, column=1, padx=6, sticky="ew")
    # Leave room for the label's padding and border at any display scale.
    legend.bind(
        "<Configure>",
        lambda event: legend.configure(wraplength=max(1, event.width - 4)),
    )
    footer = tk.Frame(screen, bg=BACKGROUND)
    footer.pack(side="bottom", fill="x", padx=8, pady=(6, 8))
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
    combat_flash = CombatFlash(canvas, viewport)

    baseline = world.statistics
    summary = ""
    playing: Optional[ComputerTurn] = None

    def report_round(before: WorldState, after: WorldState) -> None:
        nonlocal baseline, summary
        summary = f"Round {before.round_number}\n\n" + round_summary(
            before, after, baseline
        )
        baseline = after.statistics
        frames.append(snapshot(after))

    def select_idle() -> None:
        """Cycle through actionable units and bring the selection into view."""
        nonlocal \
            selected_tile, \
            unit_selected, \
            pending_deploy, \
            unit_destination_order, \
            combat_feedback
        idle = world.idle_units()
        if not idle:
            return
        current = world.unit_at(selected_tile) if unit_selected else None
        index = (idle.index(current) + 1) % len(idle) if current in idle else 0
        selected_tile = world.tiles[idle[index].tile_index]
        unit_selected = True
        pending_deploy = unit_destination_order = None
        combat_feedback = ""
        refresh_selection()
        show_panel()
        canvas.update_idletasks()
        viewport.center_on(selected_tile)
        canvas.focus_set()
        redraw()

    idle_button = action_button(tools, compact=True, command=select_idle)
    idle_button.pack(side="left", padx=(0, 5))
    statistics_button = action_button(
        tools,
        compact=True,
        text="Statistics",
        command=lambda: results("Statistics"),
    )
    statistics_button.pack(side="left")

    speed = display.speed

    def cycle_speed() -> None:
        nonlocal speed
        speed = 1 if speed == 4 else speed * 2
        display.speed = speed
        speed_button.configure(text=f"AI {speed}×")
        if playing:
            playing.speed = speed

    speed_button = action_button(
        tools, compact=True, width=-6, text=f"AI {speed}×", command=cycle_speed
    )
    speed_button.pack(side="left", padx=(5, 0))

    def eligible(unit: MapUnit, stat: str) -> bool:
        return unit.controller == world.active_player.player_id and world.can_recover(
            unit, stat
        )

    def recover_all(stat: str) -> None:
        """Queue one recovery order per eligible unit without replacing prior orders."""
        nonlocal world
        if (
            playing
            or not world.can_issue_orders
            or pending_deploy
            or unit_destination_order
        ):
            return
        world = replace(
            world,
            units=tuple(
                unit.queue_recovery(stat, world.round_number)
                if eligible(unit, stat)
                else unit
                for unit in world.units
            ),
        )
        refresh_selection()
        redraw()

    actions = tk.Frame(views, bg=BACKGROUND)
    recovery_buttons = {}
    for stat in ("defence", "attack", "health"):
        button = action_button(
            actions,
            compact=True,
            text=f"{STAT_ACTIONS[stat]} all units",
            command=lambda stat=stat: recover_all(stat),
        )
        button.pack(side="left", padx=3)
        recovery_buttons[stat] = button

    def redraw(_event=None) -> None:
        """Render the current map and rebuild the canvas hit-test lookup."""
        nonlocal tile_items
        if playing:
            return
        targeting = "deploy" if pending_deploy else unit_destination_order or "move"
        unit = world.unit_at(selected_tile) if targeting == "attack" else None
        if unit is not None and unit.spec.fire_range:
            targeting = "fire"
        idle_tiles = frozenset(u.tile_index for u in world.idle_units())
        tile_items = draw_map(
            canvas,
            world,
            selected_tile,
            viewport,
            world.visible_units(),
            destinations,
            unit_selected=unit_selected,
            idle_tiles=idle_tiles,
            pending_conquests=world.pending_conquests,
            targeting=targeting,
            display=display,
        )
        update_resources(world, world.active_player)
        combat_flash.draw()
        minimap.refresh(world)
        idle_count = len(idle_tiles)
        counts.configure(
            text=(
                f"Units: {world.player_unit_count}/{world.unit_limit(world.active_player)}\nAvailable: {idle_count}"
                if world.can_issue_orders
                else ""
            )
        )
        for stat, button in recovery_buttons.items():
            enabled = (
                world.can_issue_orders
                and not pending_deploy
                and not unit_destination_order
                and any(eligible(unit, stat) for unit in world.units)
            )
            button.configure(state=tk.NORMAL if enabled else tk.DISABLED)
        idle_button.configure(
            text="Next unit",
            state=tk.NORMAL if idle_count else tk.DISABLED,
        )

    minimap = Minimap(canvas, world, viewport, redraw)
    minimap.display = display

    def changed():
        nonlocal speed
        speed = display.speed
        speed_button.configure(text=f"AI {speed}×")
        refresh_turn()
        redraw()

    def choose(_=None):
        display.mode = mode.get()
        legend.configure(text=MODES[display.mode])
        canvas.focus_set()
        redraw()

    def preview_order(event):
        canvas.delete("preview")
        if not destinations or not selected_tile or playing:
            return
        for item in reversed(
            canvas.find_overlapping(event.x, event.y, event.x, event.y)
        ):
            target = tile_items.get(item)
            if target and world.graph.index(target) in destinations:
                r, left, t = viewport.layout(
                    canvas.winfo_width(), canvas.winfo_height()
                )
                canvas.create_line(
                    left + selected_tile.x * r,
                    t + selected_tile.y * r,
                    left + target.x * r,
                    t + target.y * r,
                    arrow="last",
                    width=3,
                    fill="#a42536" if unit_destination_order == "attack" else "#135770",
                    tags="preview",
                    state="disabled",
                )
                break

    canvas.bind("<Motion>", preview_order)
    canvas.bind("<Leave>", lambda _: canvas.delete("preview"))

    def refresh_selection() -> None:
        """Refresh the selected panel and highlight legal destinations for pending orders."""
        nonlocal destinations
        if selected_tile is None:
            return
        if unit_selected:
            unit = world.unit_at(selected_tile)
            if unit is not None:
                province.pack_forget()
                destinations = refresh_unit(
                    world, unit, unit_destination_order, combat_feedback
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
        refresh_province(world, selected_tile, message, pending_deploy is not None)

    def resolve_attack(target: Tile) -> Tile:
        """Apply a targeted attack and return the tile that should remain selected."""
        nonlocal world, unit_selected, combat_feedback
        attacker = world.unit_at(selected_tile)
        defender = world.unit_at(target)
        if not messagebox.askyesno(
            "Combat preview",
            combat_prompt(world, attacker, defender),
            parent=screen,
            default=messagebox.NO,
        ):
            return selected_tile
        world, exchange = world.attack(
            selected_tile, world.graph.index(target), random()
        )
        if exchange is None:
            return selected_tile
        if display.animations:
            combat_flash.show(
                selected_tile,
                target,
                exchange,
                speed,
                attacker.kind,
                exchange.defender_damage == defender.health,
            )
        outcome = "Exchange won" if exchange.attacker_won else "Exchange lost"
        combat_feedback = f"{outcome} · Dealt {exchange.defender_damage}, took {exchange.attacker_damage}"
        if exchange.defender_damage == defender.health:
            combat_feedback += "\nEnemy unit destroyed"
        if exchange.attacker_damage == attacker.health:
            combat_feedback += "\nYour unit was destroyed"
            unit_selected = False
        return selected_tile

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

    def rename_city() -> None:
        nonlocal world
        current = world.city_name(selected_tile)
        if not current:
            return
        name = simpledialog.askstring(
            "Rename city", "City name", initialvalue=current, parent=screen
        )
        if name is None:
            return
        try:
            world = world.rename_city(selected_tile, name)
        except ValueError as error:
            messagebox.showerror("Could not rename city", str(error), parent=screen)
            return
        refresh_selection()
        redraw()

    def increase_resources(resources: tuple[str, ...]) -> None:
        """Apply legal increases at the selected province and refresh once."""
        nonlocal world
        if (
            selected_tile is not None
            and world.owner(selected_tile) is world.active_player
        ):
            for resource in resources:
                world = world.increase_resource(resource, selected_tile)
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
            redraw()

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
        redraw()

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
        nonlocal world, unit_selected, unit_destination_order
        unit = editable_unit()
        if unit is None:
            return
        if not messagebox.askyesno(
            "Delete unit",
            f"Delete {unit.display_name} and free its unit slot?",
            default=messagebox.NO,
            parent=screen,
        ):
            return
        world = world.delete_unit(selected_tile)
        unit_destination_order = None
        unit_selected = False
        refresh_selection()
        redraw()

    def queue_recovery(stat: str) -> None:
        """Schedule recovery of the selected unit's named statistic."""
        nonlocal world
        unit = editable_unit()
        if unit is None:
            return
        if not world.can_recover(unit, stat):
            return
        world = world.update_unit(unit.queue_recovery(stat, world.round_number))
        refresh_selection()
        redraw()

    def cancel_order() -> None:
        nonlocal world
        if editable_unit() is not None:
            world = world.cancel_order(selected_tile)
            refresh_selection()
            redraw()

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
        results(result_text())

    def show_turn(round_number: int, player: Player) -> None:
        """Paint each seat before its orders run, including automatic computer turns."""
        round_label.configure(text=f"Round {round_number}")
        color = display.colors(world.players)[player.player_id]
        active_label.configure(text=f"({player.name})", bg=color, fg=marker_ink(color))
        turn_info.update_idletasks()

    def refresh_turn() -> None:
        """Show the active player or the next computer to play in spectator mode."""
        if world.result:
            round_label.configure(text=f"Round {world.round_number}")
            active_label.configure(
                text=result_text(), bg=round_label["bg"], fg=round_label["fg"]
            )
            next_button.configure(text="Results", command=show_result)
            return
        player = (
            world.active_player
            if world.human_seats
            else world.players[world.turn_order()[0]]
        )
        show_turn(world.round_number, player)
        next_button.configure(
            text="Next turn" if len(world.human_seats) > 1 else "Next round"
        )

    def next_turn() -> None:
        """Advance play, reconcile the selection with the new state, and announce any result."""
        nonlocal world, combat_feedback, playing
        if playing:
            playing.finish()
            return
        combat_feedback = ""
        previous_player = world.active_player
        combat_flash.clear()
        playback = ComputerTurn(speed, display)

        def resolved(before: WorldState, after: WorldState) -> None:
            report_round(before, after)
            if display.animations:
                playback.resolution(before, after)

        world = world.next_turn(
            on_action=playback.action if display.animations else None, on_round=resolved
        )
        try:
            autosave(save_path, world)
        except OSError as error:
            messagebox.showwarning("Autosave failed", str(error), parent=screen)
        if playback.steps:
            playing = playback
            mode.configure(state="disabled")
            options.state(["disabled"])
            hide_panel()
            idle_button.configure(state=tk.DISABLED)
            statistics_button.configure(state=tk.DISABLED)
            for button in recovery_buttons.values():
                button.configure(state=tk.DISABLED)
            for button in footer.winfo_children():
                if button.cget("text") != "Exit":
                    button.configure(state=tk.DISABLED)
            next_button.configure(text="Skip")
            playback.play(map_area, announce_step, lambda: finish_turn(previous_player))
        else:
            finish_turn(previous_player)

    def announce_step(step: Step) -> None:
        if step.player is None:
            round_label.configure(text=f"Round {step.world.round_number}")
            active_label.configure(
                text="Round resolved", bg=round_label["bg"], fg=round_label["fg"]
            )
            counts.configure(text="")
            return
        update_resources(step.world, step.player)
        show_turn(step.world.round_number, step.player)
        if step.exchange:
            action = "Combat"
        elif step.source is None:
            action = "Computer turn"
        elif step.source == step.target:
            action = "Conquering"
        else:
            action = "Moving"
        counts.configure(text=action)

    def finish_turn(previous_player: Player) -> None:
        nonlocal playing, pending_deploy, unit_destination_order, unit_selected
        if playing:
            playing = None
            mode.configure(state="readonly")
            options.state(["!disabled"])
            for button in footer.winfo_children():
                button.configure(state=tk.NORMAL)
            statistics_button.configure(state=tk.NORMAL)
            if selected_tile is not None:
                show_panel()
            canvas.focus_set()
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
        """Use the last successful manual save as the base for future checkpoints."""
        nonlocal save_path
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
                save_path = Path(filename)
            except OSError as error:
                messagebox.showerror("Could not save game", str(error), parent=screen)

    next_button = action_button(
        header, text="Next round", command=next_turn, primary=True
    )
    next_button.pack(side="right")
    turn_info.pack(side="right", padx=(0, 8))
    refresh_turn()
    action_button(footer, text="Exit", width=4, command=on_exit).pack(side="right")
    action_button(footer, text="Save game", command=save_game).pack(
        side="right", padx=(0, 8)
    )
    action_button(panel, text="Close", command=close_panel).pack(
        side="bottom", anchor="w", padx=12, pady=(4, 12)
    )
    body = build_panel_body(panel)
    province, refresh_province = build_province_panel(
        body, rename_city, increase_resources, produce_unit, deploy_unit
    )
    unit_panel, refresh_unit = build_unit_panel(
        body,
        rename_unit,
        start_move,
        delete_unit,
        cancel_order,
        queue_recovery,
        use_unit_order,
    )
    canvas.pack(side="left", fill="both", expand=True)
    canvas.bind("<Configure>", redraw)
    canvas.bind("<Button-1>", select_tile)
    canvas.bind("<Escape>", cancel_selection)
    bind_map_navigation(canvas, footer, viewport, redraw)
    action_button(footer, text="Minimap", width=-8, command=minimap.toggle).pack(
        side="left", padx=4
    )
    for key, command in (
        ("n", select_idle),
        ("m", minimap.toggle),
        ("p", statistics_button.invoke),
        ("r", statistics_button.invoke),
        ("Control-s", save_game),
        ("Control-Return", next_button.invoke),
    ):
        canvas.bind(f"<{key}>", lambda _event, run=command: None if playing else run())
    canvas.focus_set()
    options = action_button(
        views,
        compact=True,
        text="Settings",
        command=lambda: preferences(screen, changed),
    )
    options.grid(row=0, column=4)

    def layout_actions(event):
        """Keep space for the map legend when the toolbar is narrow."""
        required = sum(w.winfo_reqwidth() for w in (mode, actions, options))
        if event.width >= required + 200:
            actions.grid(row=0, column=2, columnspan=1, padx=(0, 12))
        else:
            actions.grid(row=1, column=0, columnspan=5, padx=0)

    actions.grid(row=1, column=0, columnspan=5)
    views.bind("<Configure>", layout_actions)
    mode.bind("<<ComboboxSelected>>", choose)
    for button, icon in ((idle_button, "division"), (statistics_button, "factories")):
        button.image = make_icon(button, icon)
        button.configure(image=button.image, compound="left", width=0)
    apply_theme(screen)
