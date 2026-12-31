"""Capital loss, player elimination and conquest results."""

from collections import Counter
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Optional

from ..maps.production import Production
from ..maps.statistics import record_statistics
from .capitals import relocate_capital
from .game_mode import GameMode

if TYPE_CHECKING:
    from ..maps.model import WorldState


@dataclass(frozen=True)
class GameResult:
    """Record the decisive round and winning player ID, or None for a draw."""

    winner_id: Optional[str]
    round_number: int


def resolve_eliminations(world: "WorldState", defeated: set[str]) -> "WorldState":
    """Eliminate defeated players.

    Keep roster seats stable, remove defeated units, and neutralize land still
    held by defeated players. Call after applying all captures for the round.
    """
    players = tuple(
        replace(player, eliminated=True) if player.player_id in defeated else player
        for player in world.players
    )
    losses = Counter(
        unit.controller for unit in world.units if unit.controller in defeated
    )
    for player_id, count in losses.items():
        world = record_statistics(world, player_id, units_lost=count)
    return replace(
        world,
        players=players,
        units=tuple(unit for unit in world.units if unit.controller not in defeated),
        provinces=tuple(
            replace(
                province,
                capital_of=None,
                owner_id=None,
                production=Production(),
                increases=frozenset(),
                construction_manpower=0,
            )
            if province is not None and province.owner_id in defeated
            else province
            for province in world.provinces
        ),
    )


def land_counts(world):
    """Include neutral land (None), excluding all water."""
    return Counter(p.owner_id for p in world.provinces if p is not None)


def evaluate_victory(world: "WorldState") -> Optional[GameResult]:
    survivors = [p.player_id for p in world.players if not p.eliminated]
    if world.victory_settings.mode == GameMode.TERRITORIAL_DOMINATION:
        counts = land_counts(world)
        target = sum(counts.values()) * world.victory_settings.territory_percent
        for key in survivors:
            if counts[key] * 100 >= target:
                return GameResult(key, world.round_number)
    elif len(survivors) <= 1:
        return GameResult(next(iter(survivors), None), world.round_number)
    return None


def resolve_victory(world: "WorldState", lost_capitals: set[str]) -> "WorldState":
    """Resolve simultaneous losses before checking the selected victory condition."""
    if world.victory_settings.mode == GameMode.CAPITAL_CONQUEST:
        if not lost_capitals:
            return world
        defeated = lost_capitals
    else:
        owners = land_counts(world)
        defeated = {
            p.player_id
            for p in world.players
            if not p.eliminated and not owners[p.player_id]
        }
        for key in sorted(lost_capitals - defeated):
            world = relocate_capital(world, key)
    if defeated:
        world = resolve_eliminations(world, defeated)
    result = evaluate_victory(world)
    return replace(world, result=result) if result else world
