"""Player and world state shared by generation, saves, and screens."""

from dataclasses import dataclass, replace
from typing import Optional

from ..ai.controller import play_computer_turn, play_computer_turns
from ..capitals.resources import CapitalResources
from .combat import CombatExchange, resolve_exchange
from .hexes import Tile, are_adjacent, has_sea_neighbor
from .production import Production, unit_capacity
from .unit_types import UNIT_TYPES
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
    player_id: str = ""

    @property
    def key(self) -> str:
        """Return the stable owner ID, including original two-player saves."""
        return self.player_id or self.controller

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
    players: tuple[Player, ...]
    round_number: int = 1
    increased_resources: frozenset[str] = frozenset()
    production: Production = Production()
    units: tuple[MapUnit, ...] = ()
    pending_conquests: tuple[tuple[int, str], ...] = ()
    province_production: tuple[tuple[int, Production], ...] = ()
    province_increases: tuple[tuple[int, str], ...] = ()
    active_seat: int = 0
    first_seat: Optional[int] = None

    @property
    def active_player(self) -> Player:
        return self.players[self.active_seat]

    @property
    def human_seats(self) -> tuple[int, ...]:
        return tuple(
            index
            for index, player in enumerate(self.players)
            if player.controller == "human"
        )

    def update_player(self, updated: Player) -> "WorldState":
        return replace(
            self,
            players=tuple(
                updated if player.key == updated.key else player
                for player in self.players
            ),
        )

    def next_turn(self) -> "WorldState":
        """Pass to the next local human or advance the round after the last."""
        if self.first_seat is not None:
            order = self.turn_order()
            remaining = order[order.index(self.active_seat) + 1 :]
            return self.play_until_human(remaining)
        for seat in self.human_seats:
            if seat > self.active_seat:
                return replace(self, active_seat=seat)
        return play_computer_turns(self).next_round()

    def turn_order(self) -> tuple[int, ...]:
        first = self.first_seat if self.first_seat is not None else 0
        return tuple(range(first, len(self.players))) + tuple(range(first))

    def play_until_human(self, seats: tuple[int, ...]) -> "WorldState":
        world = self
        for seat in seats:
            player = world.players[seat]
            if player.controller == "human":
                return replace(world, active_seat=seat)
            world = play_computer_turn(world, player.key)
        next_round = world.next_round()
        return next_round.play_until_human(next_round.turn_order())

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
        tile = self.active_player.start if tile is None else tile
        resources = self.resources_at(tile)
        if resources is None:
            return 0, 0
        return self.production_at(tile).available(
            resources.manpower, resources.factories
        )

    @property
    def player_unit_count(self) -> int:
        """Count the active player's queued, ready, and deployed units."""
        return self.unit_count(self.active_player)

    def unit_count(self, player: Player) -> int:
        queues = (self.production_at(tile) for tile in player.controlled_tiles)
        return sum(len(queue.pending) + len(queue.ready) for queue in queues) + sum(
            unit.controller == player.key for unit in self.units
        )

    def supports_unit(self, tile: Tile, unit: str) -> bool:
        spec = UNIT_TYPES.get(unit)
        return (
            spec is not None
            and tile.terrain == "Land"
            and (spec.terrain == "Land" or has_sea_neighbor(tile, self.tiles))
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
        spec = UNIT_TYPES[unit]
        return manpower >= spec.manpower_cost and factories >= spec.factory_cost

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
                    controller=self.owner(tile).key,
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
            or not unit.spec.can_deploy
            or tile.terrain != "Sea"
            or not unit.can_use_action("deploy", self.round_number)
        ):
            return set()
        return reachable_tiles(
            self.tiles, tile, "Land", 1, {other.tile_index for other in self.units}
        )

    def attack_tiles(self, tile: Tile) -> set[int]:
        """Find reachable enemies without allowing travel through occupied hexes."""
        attacker = self.unit_at(tile)
        if attacker is None or not attacker.can_use_action("attack", self.round_number):
            return set()
        terrain = UNIT_TERRAIN[attacker.kind]
        approaches = reachable_tiles(
            self.tiles,
            tile,
            terrain,
            MOVE_RANGE[attacker.kind] - 1,
            {unit.tile_index for unit in self.units},
        )
        origins = (tile, *(self.tiles[index] for index in approaches))
        return {
            unit.tile_index
            for unit in self.units
            if unit.controller != attacker.controller
            and self.tiles[unit.tile_index].terrain == terrain
            and any(
                are_adjacent(origin, self.tiles[unit.tile_index]) for origin in origins
            )
        }

    def attack(
        self, tile: Tile, destination: int, roll: float
    ) -> tuple["WorldState", Optional[CombatExchange]]:
        if destination not in self.attack_tiles(tile):
            return self, None
        attacker = self.unit_at(tile)
        defender = self.unit_at(self.tiles[destination])
        exchange = resolve_exchange(attacker, defender, roll)
        attacker_health = attacker.health - exchange.attacker_damage
        defender_health = defender.health - exchange.defender_damage
        updated_attacker = replace(
            attacker.use_action("attack", self.round_number),
            health=attacker_health,
            tile_index=destination if not defender_health else attacker.tile_index,
            last_moved_round=self.round_number
            if not defender_health
            else attacker.last_moved_round,
        )
        updated_defender = replace(defender, health=defender_health)
        units = tuple(
            updated_attacker
            if unit is attacker
            else updated_defender
            if unit is defender
            else unit
            for unit in self.units
            if (unit is not attacker or attacker_health)
            and (unit is not defender or defender_health)
        )
        return replace(self, units=units), exchange

    def land_fleet(self, tile: Tile, destination: int) -> "WorldState":
        if destination not in self.landing_tiles(tile):
            return self
        return replace(
            self,
            units=tuple(
                replace(
                    unit,
                    kind="infantry",
                    health=max(
                        1,
                        UNIT_TYPES["infantry"].max_health
                        - (unit.spec.max_health - unit.health),
                    ),
                    attack=max(
                        0,
                        UNIT_TYPES["infantry"].max_attack
                        - (unit.spec.max_attack - unit.attack),
                    ),
                    defence=max(
                        0,
                        UNIT_TYPES["infantry"].max_defence
                        - (unit.spec.max_defence - unit.defence),
                    ),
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
        tile = self.active_player.start if tile is None else tile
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
        if tile is self.players[0].start:
            return replace(
                self.update_player(
                    replace(owner, resources=resources.increase(resource))
                ),
                increased_resources=self.increased_resources | {resource},
            )
        increases = (*self.province_increases, (index, resource))
        if tile is owner.start:
            return replace(
                self.update_player(
                    replace(owner, resources=resources.increase(resource))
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
        return replace(
            self.update_player(updated_owner), tiles=tiles, province_increases=increases
        )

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
                        if controller == player.key
                    ),
                )
                for player in self.players
            ),
            pending_conquests=(),
            round_number=self.round_number + 1,
            active_seat=self.human_seats[0],
            increased_resources=frozenset(),
            province_increases=(),
            production=self.production.advance(),
            province_production=tuple(
                (index, production.advance())
                for index, production in self.province_production
            ),
            units=tuple(unit.recover(self.round_number) for unit in self.units),
        )
