"""Player and world state shared by generation, saves, and screens."""

from dataclasses import dataclass, replace
from typing import Optional

from ..capitals.resources import CapitalResources
from .hexes import Tile, has_sea_neighbor
from .production import FACTORY_COST, MANPOWER_COST, Production, unit_capacity
from .units import MOVE_RANGE, UNIT_TERRAIN, MapUnit, reachable_tiles


@dataclass(frozen=True)
class Player:
    name: str
    controller: str
    color: str
    start: Tile
    capital_name: str
    resources: CapitalResources = CapitalResources()
    claimed_tiles: tuple[Tile, ...] = ()

    @property
    def controlled_tiles(self) -> tuple[Tile, ...]:
        """Return the capital and claimed provinces."""
        return (self.start, *self.claimed_tiles)

    @property
    def unit_limit(self) -> int:
        return unit_capacity(len(self.controlled_tiles))


@dataclass(frozen=True)
class WorldState:
    tiles: list[Tile]
    players: tuple[Player, Player]
    round_number: int = 1
    increased_resources: frozenset[str] = frozenset()
    production: Production = Production()
    units: tuple[MapUnit, ...] = ()
    pending_conquests: tuple[tuple[int, str], ...] = ()
    province_production: tuple[tuple[int, Production], ...] = ()
    province_increases: tuple[tuple[int, str], ...] = ()

    def owner(self, tile: Tile) -> Optional[Player]:
        return next(
            (player for player in self.players if tile in player.controlled_tiles), None
        )

    def can_conquer(self, tile: Tile) -> bool:
        unit = self.unit_at(tile)
        return (
            unit is not None
            and unit.can_use_action("conquer", self.round_number)
            and tile.terrain == "Land"
            and self.owner(tile) is None
            and all(index != unit.tile_index for index, _ in self.pending_conquests)
        )

    def conquer(self, tile: Tile) -> "WorldState":
        if not self.can_conquer(tile):
            return self
        unit = self.unit_at(tile)
        return replace(
            self.update_unit(unit.use_action("conquer", self.round_number)),
            pending_conquests=(
                *self.pending_conquests,
                (unit.tile_index, unit.controller),
            ),
        )

    def production_at(self, tile: Tile) -> Production:
        if tile is self.players[0].start:
            return self.production
        return dict(self.province_production).get(self.tiles.index(tile), Production())

    def with_production(self, tile: Tile, production: Production) -> "WorldState":
        if tile is self.players[0].start:
            return replace(self, production=production)
        provinces = dict(self.province_production)
        provinces[self.tiles.index(tile)] = production
        return replace(self, province_production=tuple(provinces.items()))

    def resources_at(self, tile: Tile) -> Optional[CapitalResources]:
        owner = self.owner(tile)
        return (
            owner.resources
            if owner is not None and owner.start is tile
            else tile.resources
        )

    def available_production(self, tile: Optional[Tile] = None) -> tuple[int, int]:
        """Return the selected province's unreserved manpower and factories."""
        tile = self.players[0].start if tile is None else tile
        resources = self.resources_at(tile)
        if resources is None:
            return 0, 0
        return self.production_at(tile).available(
            resources.manpower, resources.factories
        )

    @property
    def player_unit_count(self) -> int:
        """Count human units in production, awaiting deployment, or on the map."""
        return self.unit_count(self.players[0])

    def unit_count(self, player: Player) -> int:
        queues = (self.production_at(tile) for tile in player.controlled_tiles)
        return sum(len(queue.pending) + len(queue.ready) for queue in queues) + sum(
            unit.controller == player.controller for unit in self.units
        )

    def supports_unit(self, tile: Tile, unit: str) -> bool:
        return tile.terrain == "Land" and (
            unit == "division"
            or (unit == "fleet" and has_sea_neighbor(tile, self.tiles))
        )

    def can_produce(self, tile: Tile, unit: str) -> bool:
        owner = self.owner(tile)
        if (
            owner is None
            or self.unit_count(owner) >= owner.unit_limit
            or not self.supports_unit(tile, unit)
        ):
            return False
        manpower, factories = self.available_production(tile)
        return manpower >= MANPOWER_COST and factories >= FACTORY_COST

    def can_deploy(self, tile: Tile, unit: str) -> bool:
        return bool(self.deployment_tiles(tile, unit))

    def deployment_tiles(self, tile: Tile, kind: str) -> set[int]:
        if self.owner(tile) is None or kind not in self.production_at(tile).ready:
            return set()
        return reachable_tiles(
            self.tiles,
            tile,
            UNIT_TERRAIN[kind],
            1,
            {unit.tile_index for unit in self.units},
        )

    def produce(self, tile: Tile, unit: str) -> "WorldState":
        if not self.can_produce(tile, unit):
            return self
        return self.with_production(tile, self.production_at(tile).queue(unit))

    def deploy(self, tile: Tile, unit: str, destination: int) -> "WorldState":
        if destination not in self.deployment_tiles(tile, unit):
            return self
        return replace(
            self.with_production(tile, self.production_at(tile).deploy(unit)),
            units=(
                *self.units,
                MapUnit(
                    unit,
                    destination,
                    deployed_round=self.round_number,
                    controller=self.owner(tile).controller,
                ),
            ),
        )

    def unit_at(self, tile: Tile) -> Optional[MapUnit]:
        return next(
            (unit for unit in self.units if self.tiles[unit.tile_index] is tile), None
        )

    def update_unit(self, unit: MapUnit) -> "WorldState":
        return replace(
            self,
            units=tuple(
                unit if other.tile_index == unit.tile_index else other
                for other in self.units
            ),
        )

    def delete_unit(self, tile: Tile) -> "WorldState":
        """Remove a unit that has not spent its tactical action this round."""
        unit = self.unit_at(tile)
        if unit is None or not unit.can_move(self.round_number):
            return self
        return replace(
            self, units=tuple(other for other in self.units if other is not unit)
        )

    def movement_tiles(self, tile: Tile) -> set[int]:
        unit = self.unit_at(tile)
        if unit is None or not unit.can_move(self.round_number):
            return set()
        return reachable_tiles(
            self.tiles,
            tile,
            UNIT_TERRAIN[unit.kind],
            MOVE_RANGE[unit.kind],
            {other.tile_index for other in self.units},
        )

    def landing_tiles(self, tile: Tile) -> set[int]:
        """Return empty land hexes a fleet may deploy onto this round."""
        unit = self.unit_at(tile)
        if (
            unit is None
            or unit.kind != "fleet"
            or tile.terrain != "Sea"
            or not unit.can_use_action("deploy", self.round_number)
        ):
            return set()
        return reachable_tiles(
            self.tiles, tile, "Land", 1, {other.tile_index for other in self.units}
        )

    def land_fleet(self, tile: Tile, destination: int) -> "WorldState":
        if destination not in self.landing_tiles(tile):
            return self
        return replace(
            self,
            units=tuple(
                replace(
                    unit,
                    kind="division",
                    tile_index=destination,
                    last_moved_round=self.round_number,
                )
                if self.tiles[unit.tile_index] is tile
                else unit
                for unit in self.units
            ),
        )

    def move(self, tile: Tile, destination: int) -> "WorldState":
        if destination not in self.movement_tiles(tile):
            return self
        return replace(
            self,
            units=tuple(
                replace(
                    unit,
                    tile_index=destination,
                    last_moved_round=self.round_number,
                    defence=max(0, unit.defence - 50),
                )
                if self.tiles[unit.tile_index] is tile
                else unit
                for unit in self.units
            ),
        )

    def increases_at(self, tile: Tile) -> frozenset[str]:
        if tile is self.players[0].start:
            return self.increased_resources
        index = self.tiles.index(tile)
        return frozenset(
            resource for site, resource in self.province_increases if site == index
        )

    def increase_resource(
        self, resource: str, tile: Optional[Tile] = None
    ) -> "WorldState":
        """Increase one resource at a controlled tile once per round."""
        tile = self.players[0].start if tile is None else tile
        owner = self.owner(tile)
        resources = self.resources_at(tile)
        if (
            owner is None
            or resources is None
            or resource in self.increases_at(tile)
            or not resources.can_increase(resource)
        ):
            return self
        index = self.tiles.index(tile)
        human, computer = self.players
        if tile is human.start:
            return replace(
                self,
                players=(
                    replace(human, resources=resources.increase(resource)),
                    computer,
                ),
                increased_resources=self.increased_resources | {resource},
            )
        increases = (*self.province_increases, (index, resource))
        if tile is computer.start:
            return replace(
                self,
                players=(
                    human,
                    replace(computer, resources=resources.increase(resource)),
                ),
                province_increases=increases,
            )
        updated_tile = replace(tile, resources=resources.increase(resource))
        tiles = self.tiles.copy()
        tiles[index] = updated_tile
        updated_owner = replace(
            owner,
            claimed_tiles=tuple(
                updated_tile if claimed is tile else claimed
                for claimed in owner.claimed_tiles
            ),
        )
        players = (
            (updated_owner, computer) if owner is human else (human, updated_owner)
        )
        return replace(self, tiles=tiles, players=players, province_increases=increases)

    def next_round(self) -> "WorldState":
        """Advance the round and make new increases available."""
        return replace(
            self,
            players=tuple(
                replace(
                    player,
                    claimed_tiles=player.claimed_tiles
                    + tuple(
                        self.tiles[index]
                        for index, controller in self.pending_conquests
                        if controller == player.controller
                    ),
                )
                for player in self.players
            ),
            pending_conquests=(),
            round_number=self.round_number + 1,
            increased_resources=frozenset(),
            province_increases=(),
            production=self.production.advance(),
            province_production=tuple(
                (index, production.advance())
                for index, production in self.province_production
            ),
            units=tuple(unit.recover(self.round_number) for unit in self.units),
        )
