"""Local turns, bounded computer turns, and round resolution."""

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, Optional

from ..ai.controller import play_computer_turn
from ..maps.combat import CombatObserver
from ..maps.statistics import record_statistics
from .territory import resolve_conquests
from .victory import resolve_eliminations

if TYPE_CHECKING:
    from ..maps.model import WorldState


def turn_order(world: "WorldState") -> tuple[int, ...]:
    """Return surviving seat indices in roster order rotated to the designated opener."""
    first = world.first_seat
    seats = (*range(first, len(world.players)), *range(first))
    return tuple(seat for seat in seats if not world.players[seat].eliminated)


def next_turn(
    world: "WorldState", *, on_combat: Optional[CombatObserver] = None
) -> "WorldState":
    """Pass play to the next human or advance one round in spectator mode.

    Call on_combat for each computer attack resolved during the transition.
    """
    if world.result:
        return world
    order = turn_order(world)
    if not world.human_seats:
        return next_round(play_computers(world, order, on_combat))
    remaining = order[order.index(world.active_seat) + 1 :]
    return play_until_human(world, remaining, on_combat)


def play_computers(
    world: "WorldState",
    seats: tuple[int, ...],
    on_combat: Optional[CombatObserver] = None,
) -> "WorldState":
    """Run the supplied computer seats in order, carrying forward each update."""
    for seat in seats:
        world = play_computer_turn(
            world, world.players[seat].player_id, on_combat=on_combat
        )
    return world


def play_until_human(
    world: "WorldState",
    seats: tuple[int, ...],
    on_combat: Optional[CombatObserver] = None,
) -> "WorldState":
    """Run computer seats until a human can act, wrapping through round resolution as needed."""
    for seat in seats:
        if world.players[seat].controller == "human":
            return replace(world, active_seat=seat)
        world = play_computer_turn(
            world, world.players[seat].player_id, on_combat=on_combat
        )
    world = next_round(world)
    if world.result or not world.human_seats:
        return world
    order = turn_order(world)
    first_human = next(seat for seat in order if seat in world.human_seats)
    world = play_computers(world, order[: order.index(first_human)], on_combat)
    return replace(world, active_seat=first_human)


def next_round(world: "WorldState") -> "WorldState":
    """Resolve claims and eliminations, then advance production, recovery, and round counters.

    Stop at the decisive round if conquest produces a winner or a draw.
    """
    if world.result:
        return world
    world, defeated = resolve_conquests(world)
    if defeated:
        world = resolve_eliminations(world, defeated)
    if world.result:
        return world
    completed = Counter()
    for province in world.provinces:
        if province is not None and province.production.pending:
            completed[province.owner_id] += len(province.production.pending)
    for player_id, count in completed.items():
        world = record_statistics(world, player_id, units_built=count)
    return replace(
        world,
        round_number=world.round_number + 1,
        active_seat=next(iter(world.human_seats), world.active_seat),
        provinces=tuple(
            replace(
                province,
                production=province.production.advance(),
                increases=frozenset(),
            )
            if province is not None
            else None
            for province in world.provinces
        ),
        units=tuple(unit.recover(world.round_number) for unit in world.units),
    )
