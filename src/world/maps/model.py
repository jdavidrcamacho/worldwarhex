"""Player identity and immutable world state shared by rules, saves, and screens."""

from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import Optional

from ..capitals.names import validate_city_name
from ..capitals.resources import CapitalResources
from ..rules import economy, military, production, territory, turns
from ..rules.game_mode import VictorySettings
from ..rules.victory import GameResult
from .graph import TileGraph
from .hexes import Tile
from .production import Production, unit_capacity
from .provinces import Province
from .statistics import PlayerStatistics
from .units import MapUnit, Supply


@dataclass(frozen=True)
class Player:
    """Identify a roster seat, its controller, and the original capital it founded."""

    name: str
    controller: str
    color: str
    start: Tile
    capital_name: str
    player_id: str
    eliminated: bool = False
    personality: str = "balanced"


@dataclass(frozen=True)
class WorldState:
    """Hold the game snapshot shared by the rules, AI, save layer, and screens.

    Province entries align with tile indices. A sea tile has no province. Player
    records retain original capitals while province records track current ownership.
    Rule methods return replacement snapshots when an order changes the game.
    """

    tiles: list[Tile]
    players: tuple[Player, ...]
    round_number: int = 1
    units: tuple[MapUnit, ...] = ()
    pending_conquests: tuple[tuple[int, str], ...] = ()
    active_seat: int = 0
    first_seat: int = 0
    provinces: tuple[Optional[Province], ...] = ()
    result: Optional[GameResult] = None
    statistics: tuple[PlayerStatistics, ...] = ()
    statistics_start_round: Optional[int] = None
    history: tuple[tuple[int, str, str, str], ...] = ()
    victory_settings: VictorySettings = field(default_factory=VictorySettings)
    _graph: Optional[TileGraph] = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        """Initialize omitted province records with starting capitals and neutral land."""
        if self._graph is None or self._graph.tiles is not self.tiles:
            object.__setattr__(self, "_graph", TileGraph(self.tiles))
        if not self.statistics:
            object.__setattr__(
                self, "statistics", tuple(PlayerStatistics() for _ in self.players)
            )
        if self.provinces:
            return
        capitals = {player.start: player.player_id for player in self.players}
        provinces = []
        for tile in self.tiles:
            if tile in capitals:
                capital = capitals[tile]
                provinces.append(Province(CapitalResources(), capital, capital))
            elif tile.terrain == "Land":
                provinces.append(Province(CapitalResources(0, 0, 0, 0)))
            else:
                provinces.append(None)
        object.__setattr__(self, "provinces", tuple(provinces))

    @property
    def graph(self) -> TileGraph:
        """Reuse map geometry across snapshots with the same tile list."""
        assert self._graph is not None
        return self._graph

    @property
    def active_player(self) -> Player:
        """Return the player at the current local seat."""
        return self.players[self.active_seat]

    @property
    def human_seats(self) -> tuple[int, ...]:
        """Return the roster indices of surviving human players."""
        return tuple(
            index
            for index, player in enumerate(self.players)
            if player.controller == "human" and not player.eliminated
        )

    @property
    def can_issue_orders(self) -> bool:
        """Check whether a local player can act in the current game."""
        return self.result is None and bool(self.human_seats)

    def update_player(self, updated: Player) -> "WorldState":
        """Replace the roster entry with the matching player ID during an active game."""
        if self.result:
            return self
        return replace(
            self,
            players=tuple(
                updated if player.player_id == updated.player_id else player
                for player in self.players
            ),
        )

    def province_at(self, tile: Tile) -> Optional[Province]:
        """Return the province for a map tile, or None for sea."""
        return self.provinces[self.graph.index(tile)]

    def with_province(self, tile: Tile, province: Province) -> "WorldState":
        """Return a snapshot with the province record at this tile replaced."""
        provinces = list(self.provinces)
        provinces[self.graph.index(tile)] = province
        return replace(self, provinces=tuple(provinces))

    def owner(self, tile: Tile) -> Optional[Player]:
        """Return the current owner of the tile, if any."""
        province = self.province_at(tile)
        return next(
            (
                player
                for player in self.players
                if province and province.owner_id == player.player_id
            ),
            None,
        )

    def capital_player(self, tile: Tile) -> Optional[Player]:
        """Identify the active capital at a province."""
        province = self.province_at(tile)
        if not province or not province.capital_of:
            return None
        return next(
            (
                p
                for p in self.players
                if not p.eliminated and p.player_id == province.capital_of
            ),
            None,
        )

    def city_name(self, tile: Tile) -> Optional[str]:
        province = self.province_at(tile)
        if not province:
            return None
        capital = self.capital_player(tile)
        return capital.capital_name if capital else province.former_city_name

    def rename_city(self, tile: Tile, name: str) -> "WorldState":
        """Only the current local owner can rename an administered city."""
        if (
            not self.can_issue_orders
            or self.owner(tile) is not self.active_player
            or not self.can_manage(tile)
            or not self.city_name(tile)
        ):
            return self
        name = validate_city_name(name)
        if self.capital_player(tile):
            return self.update_player(replace(self.active_player, capital_name=name))
        return self.with_province(
            tile, replace(self.province_at(tile), former_city_name=name)
        )

    def capital_tile(self, player: Player) -> Optional[Tile]:
        return next(
            (
                tile
                for tile, p in zip(self.tiles, self.provinces)
                if p and p.capital_of == player.player_id
            ),
            None,
        )

    def controlled_tiles(self, player: Player) -> tuple[Tile, ...]:
        """Return the map tiles currently owned by the player."""
        return tuple(
            tile
            for tile, province in zip(self.tiles, self.provinces)
            if province and province.owner_id == player.player_id
        )

    def unit_limit(self, player: Player) -> int:
        """Compute the player's combined land and naval unit capacity."""
        return unit_capacity(len(self.controlled_tiles(player)))

    def can_manage(self, tile: Tile) -> bool:
        """Allow province administration while owned, unoccupied by enemies, and in play."""
        owner = self.owner(tile)
        unit = self.unit_at(tile)
        return (
            self.result is None
            and owner is not None
            and (unit is None or unit.controller == owner.player_id)
        )

    def production_at(self, tile: Tile) -> Production:
        """Return the province's production orders, or an empty queue for sea."""
        province = self.province_at(tile)
        return province.production if province else Production()

    def with_production(self, tile: Tile, queue: Production) -> "WorldState":
        """Replace the production queue of the given land province."""
        return self.with_province(
            tile, replace(self.province_at(tile), production=queue)
        )

    def resources_at(self, tile: Tile) -> Optional[CapitalResources]:
        """Return current province resources, or None for sea."""
        province = self.province_at(tile)
        return province.resources if province else None

    def increases_at(self, tile: Tile) -> frozenset[str]:
        """Return the province's resource increases already used this round."""
        province = self.province_at(tile)
        return province.increases if province else frozenset()

    @property
    def player_unit_count(self) -> int:
        """Count all deployed, queued, and ready units belonging to the active player."""
        return self.unit_count(self.active_player)

    def can_deploy(self, tile: Tile, unit: str) -> bool:
        """Check whether a ready unit has a legal deployment destination."""
        return bool(self.deployment_tiles(tile, unit))

    def supply_level(self, unit: MapUnit) -> Supply:
        """Classify supply by current ownership, including captured capitals."""
        return self.supply_at(unit.tile_index, unit.controller)

    def supply_at(self, tile_index: int, controller: str) -> Supply:
        """Check supply at a current or proposed position without moving the unit."""
        province = self.provinces[tile_index]
        if province and province.owner_id == controller:
            return Supply.CAPITAL if province.capital_of else Supply.FRIENDLY
        for index in self.graph.neighbors[tile_index]:
            neighbor = self.provinces[index]
            if neighbor and neighbor.owner_id == controller:
                return Supply.ADJACENT
        return Supply.ISOLATED

    def supplied(self, unit: MapUnit) -> bool:
        """Friendly land supplies units on the province or one hex away."""
        return self.supply_level(unit) is not Supply.ISOLATED

    def can_recover(self, unit: MapUnit, stat: str) -> bool:
        return (
            not self.result
            and unit.can_recover(stat, self.round_number)
            and (stat == "defence" or self.supplied(unit))
        )

    def record_event(self, actor: str, other: str, detail: str) -> "WorldState":
        """Keep the last 500 combat and capture reports with their participants."""
        entry = (self.round_number, actor, other, detail)
        return replace(self, history=(*self.history[-499:], entry))

    def visible_history(self) -> list[str]:
        names = {p.player_id: p.name for p in self.players}
        return [
            f"R{number} · {names[actor]} {text}"
            for number, actor, other, text in reversed(self.history)
        ]

    def visible_units(self) -> tuple[MapUnit, ...]:
        """Every seat can inspect every deployed unit."""
        return self.units

    @cached_property
    def _occupants(self) -> dict[int, MapUnit]:
        """Index units lazily for this immutable snapshot only."""
        return {unit.tile_index: unit for unit in self.units}

    def unit_at(self, tile: Tile) -> Optional[MapUnit]:
        """Return the unit occupying this map tile, if any."""
        index = self.graph.indices.get(tile)
        return self._occupants.get(index)

    def update_unit(self, unit: MapUnit) -> "WorldState":
        """Replace the unit at the supplied position during an active game."""
        if self.result:
            return self
        return replace(
            self,
            units=tuple(
                unit if other.tile_index == unit.tile_index else other
                for other in self.units
            ),
        )

    next_turn = turns.next_turn
    turn_order = turns.turn_order
    play_until_human = turns.play_until_human
    next_round = turns.next_round
    increase_resource = economy.increase_resource
    remaining_increases = economy.remaining_increases
    can_conquer = territory.can_conquer
    conquer = territory.conquer
    available_production = production.available_production
    unit_count = production.unit_count
    supports_unit = production.supports_unit
    can_produce = production.can_produce
    deployment_tiles = production.deployment_tiles
    produce = production.produce
    deploy = production.deploy
    idle_units = military.idle_units
    cancel_order = military.cancel_order
    delete_unit = military.delete_unit
    movement_tiles = military.movement_tiles
    landing_tiles = military.landing_tiles
    attack_range = military.attack_range
    attack_tiles = military.attack_tiles
    attack = military.attack
    land_fleet = military.land_fleet
    move = military.move
