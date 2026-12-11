"""Map unit positions and terrain-limited paths."""

from dataclasses import dataclass, replace

from .hexes import Tile, are_adjacent

UNIT_TERRAIN = {"division": "Land", "fleet": "Sea"}
MOVE_RANGE = {"division": 1, "fleet": 3}
MAX_STAT = 100
STAT_ACTIONS = {"health": "Repair", "attack": "Resupply", "defence": "Entrench"}
ROUND_ACTIONS = ("rename", "attack", "deploy", "conquer")
TACTICAL_ACTIONS = ("attack", "deploy", "conquer")


def validate_unit_name(name: str) -> str:
    name = name.strip()
    if not 1 <= len(name) <= 40 or not name.isprintable():
        raise ValueError("Enter a unit name of 1–40 printable characters.")
    return name


@dataclass(frozen=True)
class MapUnit:
    kind: str
    tile_index: int
    last_moved_round: int = 0
    name: str = ""
    health: int = MAX_STAT
    attack: int = MAX_STAT
    defence: int = MAX_STAT
    recovery: tuple[str, ...] = ()
    used_actions: tuple[str, ...] = ()
    deployed_round: int = 0
    controller: str = "human"

    @property
    def display_name(self) -> str:
        return self.name or (
            "Land Division" if self.kind == "division" else "Navy Fleet"
        )

    def has_recovery_action(self, stat: str) -> bool:
        return stat in STAT_ACTIONS and (stat != "defence" or self.kind == "division")

    def can_recover(self, stat: str) -> bool:
        return (
            self.has_recovery_action(stat)
            and stat not in self.recovery
            and getattr(self, stat) < MAX_STAT
        )

    def queue_recovery(self, stat: str) -> "MapUnit":
        if not self.can_recover(stat):
            return self
        return replace(self, recovery=(*self.recovery, stat))

    @property
    def secondary_action(self) -> str:
        return "conquer" if self.kind == "division" else "deploy"

    def can_move(self, round_number: int) -> bool:
        """Check the shared round limit for movement and tactical orders."""
        return round_number not in (self.deployed_round, self.last_moved_round) and all(
            action not in self.used_actions for action in TACTICAL_ACTIONS
        )

    def can_use_action(self, action: str, round_number: int) -> bool:
        return (
            action in ("rename", "attack", self.secondary_action)
            and action not in self.used_actions
            and (action == "rename" or self.can_move(round_number))
        )

    def use_action(self, action: str, round_number: int) -> "MapUnit":
        if not self.can_use_action(action, round_number):
            return self
        return replace(self, used_actions=(*self.used_actions, action))

    def recover(self, round_number: int) -> "MapUnit":
        updated = {
            stat: min(MAX_STAT, getattr(self, stat) + 10)
            for stat in self.recovery
            if self.has_recovery_action(stat)
        }
        if self.kind == "fleet" and self.last_moved_round != round_number:
            updated["defence"] = min(MAX_STAT, self.defence + 10)
        return replace(self, recovery=(), used_actions=(), **updated)


def reachable_tiles(
    tiles: list[Tile], start: Tile, terrain: str, distance: int, occupied: set[int]
) -> set[int]:
    """Find destinations connected by an unoccupied path of the given terrain."""
    candidates = {
        index
        for index, tile in enumerate(tiles)
        if tile is not start and tile.terrain == terrain and index not in occupied
    }
    frontier = [start]
    reachable = set()
    for _ in range(distance):
        neighbors = {
            index
            for index in candidates
            if any(are_adjacent(tile, tiles[index]) for tile in frontier)
        }
        if not neighbors:
            break
        candidates.difference_update(neighbors)
        reachable.update(neighbors)
        frontier = [tiles[index] for index in neighbors]
    return reachable
