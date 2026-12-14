"""Capital loss, player elimination and conquest results."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Optional

from ..maps.production import Production

if TYPE_CHECKING:
    from ..maps.model import WorldState


@dataclass(frozen=True)
class GameResult:
    winner_id: Optional[str]
    round_number: int


def resolve_eliminations(world: "WorldState", defeated: set[str]) -> "WorldState":
    players = tuple(
        replace(player, eliminated=True) if player.player_id in defeated else player
        for player in world.players
    )
    survivors = [player.player_id for player in players if not player.eliminated]
    result = (
        GameResult(next(iter(survivors), None), world.round_number)
        if len(survivors) <= 1
        else None
    )
    return replace(
        world,
        players=players,
        result=result,
        units=tuple(unit for unit in world.units if unit.controller not in defeated),
        provinces=tuple(
            replace(
                province, owner_id=None, production=Production(), increases=frozenset()
            )
            if province is not None and province.owner_id in defeated
            else province
            for province in world.provinces
        ),
    )
