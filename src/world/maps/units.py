"""Map unit positions and terrain-limited paths."""

from dataclasses import dataclass, replace
from typing import Optional

from .hexes import Tile, are_adjacent
from .unit_types import UNIT_TYPES, UnitType

UNIT_TERRAIN = {kind: spec.terrain for kind, spec in UNIT_TYPES.items()}
MOVE_RANGE = {kind: spec.move_range for kind, spec in UNIT_TYPES.items()}
STAT_ACTIONS = {"health": "Repair", "attack": "Resupply", "defence": "Entrench"}
ROUND_ACTIONS = ("rename", "attack", "deploy", "conquer")
TACTICAL_ACTIONS = ("attack", "deploy", "conquer")


def validate_unit_name(name: str) -> str:
    """Trim a unit name and reject names outside 1–40 printable characters."""
    name = name.strip()
    if not 1 <= len(name) <= 40 or not name.isprintable():
        raise ValueError("Enter a unit name of 1–40 printable characters.")
    return name


@dataclass(frozen=True)
class MapUnit:
    """Store a deployed unit's tile index, owner ID, stats, and round orders.

    The controller field holds the owning player's ID. Turn checks use the
    round of deployment, the last movement round, and the recorded actions.
    """

    kind: str
    tile_index: int
    last_moved_round: int = 0
    name: str = ""
    health: int = -1
    attack: int = -1
    defence: int = -1
    recovery: tuple[str, ...] = ()
    used_actions: tuple[str, ...] = ()
    deployed_round: int = 0
    controller: str = "human"

    def __post_init__(self) -> None:
        """Initialize unspecified statistics to their unit type limits."""
        for stat in STAT_ACTIONS:
            if getattr(self, stat) == -1:
                object.__setattr__(self, stat, self.stat_limit(stat))

    @property
    def spec(self) -> UnitType:
        """Look up this unit's type definition by kind."""
        return UNIT_TYPES[self.kind]

    def stat_limit(self, stat: str) -> int:
        """Return the unit type's maximum value for the named statistic."""
        return getattr(self.spec, f"max_{stat}")

    @property
    def display_name(self) -> str:
        """Return the custom name or the unit type's display name."""
        return self.name or self.spec.name

    def has_recovery_action(self, stat: str) -> bool:
        """Check whether the unit type supports the named recovery action."""
        return stat in STAT_ACTIONS and (stat != "defence" or self.spec.can_entrench)

    def can_recover(self, stat: str) -> bool:
        """Check whether a supported, depleted stat can be queued for recovery."""
        return (
            self.has_recovery_action(stat)
            and stat not in self.recovery
            and getattr(self, stat) < self.stat_limit(stat)
        )

    def queue_recovery(self, stat: str) -> "MapUnit":
        """Schedule one supported stat to recover at the next round boundary."""
        if not self.can_recover(stat):
            return self
        return replace(self, recovery=(*self.recovery, stat))

    @property
    def secondary_action(self) -> Optional[str]:
        """Return Conquer for eligible land units, Deploy for transports, or None."""
        if self.spec.can_conquer:
            return "conquer"
        return "deploy" if self.spec.can_deploy else None

    def can_move(self, round_number: int) -> bool:
        """Check the shared round limit for movement and tactical orders."""
        return round_number not in (self.deployed_round, self.last_moved_round) and all(
            action not in self.used_actions for action in TACTICAL_ACTIONS
        )

    def can_use_action(self, action: str, round_number: int) -> bool:
        """Check the named round action and the shared limit on tactical orders."""
        return (
            action in ("rename", "attack", self.secondary_action)
            and action not in self.used_actions
            and (action == "rename" or self.can_move(round_number))
        )

    def use_action(self, action: str, round_number: int) -> "MapUnit":
        """Record the named action if permitted, or return the unit unchanged."""
        if not self.can_use_action(action, round_number):
            return self
        return replace(self, used_actions=(*self.used_actions, action))

    def recover(self, round_number: int) -> "MapUnit":
        """Apply queued recovery, restore stationary naval defence, and clear round orders."""
        updated = {
            stat: min(self.stat_limit(stat), getattr(self, stat) + 10)
            for stat in self.recovery
            if self.has_recovery_action(stat)
        }
        if self.spec.terrain == "Sea" and self.last_moved_round != round_number:
            updated["defence"] = min(self.spec.max_defence, self.defence + 10)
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
