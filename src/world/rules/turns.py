"""Local turns, bounded computer turns, and round resolution."""

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, Callable, Optional

from ..ai.controller import play_computer_turn
from ..ai.military import ActionObserver
from ..maps.combat import CombatObserver
from ..maps.statistics import record_statistics
from .territory import resolve_conquests
from .victory import resolve_victory

if TYPE_CHECKING:
    from ..maps.model import Player, WorldState

RoundObserver = Callable[["WorldState", "WorldState"], None]
TurnObserver = Callable[[int, "Player"], None]


def turn_order(world: "WorldState") -> tuple[int, ...]:
    """Return surviving seat indices in roster order rotated to the designated opener."""
    first = world.first_seat
    seats = (*range(first, len(world.players)), *range(first))
    return tuple(seat for seat in seats if not world.players[seat].eliminated)


def next_turn(
    world: "WorldState",
    *,
    on_combat: Optional[CombatObserver] = None,
    on_turn: Optional[TurnObserver] = None,
    on_round: Optional[RoundObserver] = None,
    on_action: Optional[ActionObserver] = None,
) -> "WorldState":
    """Pass play to the next human or advance one round in spectator mode.

    Call on_combat for each computer attack resolved during the transition.
    """
    if world.result:
        return world
    order = turn_order(world)
    if not world.human_seats:
        return next_round(
            play_computers(world, order, on_combat, on_turn, on_action), on_round
        )
    remaining = order[order.index(world.active_seat) + 1 :]
    return play_until_human(world, remaining, on_combat, on_turn, on_round, on_action)


def play_computers(
    world: "WorldState",
    seats: tuple[int, ...],
    on_combat: Optional[CombatObserver] = None,
    on_turn: Optional[TurnObserver] = None,
    on_action: Optional[ActionObserver] = None,
) -> "WorldState":
    """Run the supplied computer seats in order, carrying forward each update."""
    for seat in seats:
        if on_turn is not None:
            on_turn(world.round_number, world.players[seat])
        world = play_computer_turn(
            world,
            world.players[seat].player_id,
            on_combat=on_combat,
            on_action=on_action,
        )
    return world


def play_until_human(
    world: "WorldState",
    seats: tuple[int, ...],
    on_combat: Optional[CombatObserver] = None,
    on_turn: Optional[TurnObserver] = None,
    on_round: Optional[RoundObserver] = None,
    on_action: Optional[ActionObserver] = None,
) -> "WorldState":
    """Run computer seats until a human can act, wrapping through round resolution as needed."""
    for index, seat in enumerate(seats):
        if world.players[seat].controller == "human":
            world = play_computers(world, seats[:index], on_combat, on_turn, on_action)
            return replace(world, active_seat=seat)
    world = play_computers(world, seats, on_combat, on_turn, on_action)
    world = next_round(world, on_round)
    if world.result or not world.human_seats:
        return world
    order = turn_order(world)
    first_human = next(seat for seat in order if seat in world.human_seats)
    world = play_computers(
        world, order[: order.index(first_human)], on_combat, on_turn, on_action
    )
    return replace(world, active_seat=first_human)


def next_round(
    world: "WorldState", on_round: Optional[RoundObserver] = None
) -> "WorldState":
    """Report the completed round before any opening computer moves."""
    updated = resolve_round(world)
    if on_round is not None and updated is not world:
        on_round(world, updated)
    return updated


def resolve_round(world: "WorldState") -> "WorldState":
    """Resolve claims and eliminations, then advance production, recovery, and round counters.

    Stop at the decisive round if conquest produces a winner or a draw.
    """
    if world.result:
        return world
    world, lost_capitals = resolve_conquests(world)
    world = resolve_victory(world, lost_capitals)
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
                construction_manpower=0,
            )
            if province and (province.production.pending or province.increases)
            else province
            for province in world.provinces
        ),
        units=tuple(
            unit.recover(world.round_number, supplied=world.supply_level(unit))
            for unit in world.units
        ),
    )
