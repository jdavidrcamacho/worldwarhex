"""Player and world state shared by generation, saves, and screens."""

from dataclasses import dataclass, replace

from ..capitals.resources import CapitalResources
from .hexes import Tile, has_sea_neighbor
from .production import FACTORY_COST, MANPOWER_COST, Production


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
    production: Production = Production()

    def supports_unit(self, tile: Tile, unit: str) -> bool:
        return tile.terrain == "Land" and (
            unit == "division"
            or (unit == "fleet" and has_sea_neighbor(tile, self.tiles))
        )

    def can_produce(self, tile: Tile, unit: str) -> bool:
        human = self.players[0]
        if tile is not human.start or not self.supports_unit(tile, unit):
            return False
        manpower, factories = self.production.available(
            human.resources.manpower, human.resources.factories
        )
        return manpower >= MANPOWER_COST and factories >= FACTORY_COST

    def can_deploy(self, tile: Tile, unit: str) -> bool:
        return (
            tile is self.players[0].start
            and unit in self.production.ready
            and self.supports_unit(tile, unit)
        )

    def produce(self, tile: Tile, unit: str) -> "WorldState":
        if not self.can_produce(tile, unit):
            return self
        return replace(self, production=self.production.queue(unit))

    def deploy(self, tile: Tile, unit: str) -> "WorldState":
        if not self.can_deploy(tile, unit):
            return self
        return replace(self, production=self.production.deploy(unit))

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
            self,
            round_number=self.round_number + 1,
            increased_resources=frozenset(),
            production=self.production.advance(),
        )
