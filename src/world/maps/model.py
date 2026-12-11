"""Player and world state shared by generation, saves, and screens."""

from dataclasses import dataclass, replace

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
    increased_resources: frozenset[str] = frozenset()

    def increase_resource(self, resource: str) -> "WorldState":
        """Increase one player resource if capacity and this round allow it."""
        human, computer = self.players
        if resource in self.increased_resources or not human.resources.can_increase(
            resource
        ):
            return self
        return replace(
            self,
            players=(
                replace(human, resources=human.resources.increase(resource)),
                computer,
            ),
            increased_resources=self.increased_resources | {resource},
        )

    def next_round(self) -> "WorldState":
        """Advance the round and make new increases available."""
        return replace(
            self, round_number=self.round_number + 1, increased_resources=frozenset()
        )
