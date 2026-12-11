"""Player and world state shared by generation, saves, and screens."""

from dataclasses import dataclass

from ..capitals.resources import CapitalResources
from .hexes import Tile


@dataclass(frozen=True)
class Player:
    name: str
    controller: str
    color: str
    start: Tile
    capital_name: str
    resources: CapitalResources = CapitalResources()


@dataclass(frozen=True)
class WorldState:
    tiles: list[Tile]
    players: tuple[Player, Player]
    round_number: int = 1
