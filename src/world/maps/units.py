"""Map unit positions and terrain-limited paths."""

from dataclasses import dataclass, replace
from enum import Enum
from typing import Optional, Union

from .unit_types import UNIT_TYPES, UnitType

STAT_ACTIONS = {"health": "Repair", "attack": "Resupply", "defence": "Entrench"}
TACTICAL_ACTIONS = ("attack", "deploy", "conquer")
ROUND_ACTIONS = ("rename", *TACTICAL_ACTIONS)


class Supply(Enum):
    """Supply location and the points restored by repair and resupply orders."""

    ISOLATED = ("Out of supply", 0, 0)
    ADJACENT = ("Adjacent to friendly land", 10, 20)
    FRIENDLY = ("Friendly territory", 20, 30)
    CAPITAL = ("Friendly capital", 30, 40)

    def __init__(self, label: str, repair: int, resupply: int):
        self.label = label
        self.repair = repair
        self.resupply = resupply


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
    experience: int = 0
    entrenched: bool = False
    legacy_claim: bool = False  # A pre-v8 artillery claim awaiting round resolution.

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

    def can_recover(self, stat: str, round_number: int) -> bool:
        """Check whether a supported, depleted stat can be queued for recovery."""
        return (
            self.has_recovery_action(stat)
            and self.can_move(round_number)
            and getattr(self, stat) < self.stat_limit(stat)
        )

    def queue_recovery(self, stat: str, round_number: int) -> "MapUnit":
        """Schedule one supported stat to recover at the next round boundary."""
        if not self.can_recover(stat, round_number):
            return self
        return replace(self, recovery=(stat,))

    @property
    def secondary_action(self) -> Optional[str]:
        """Return Conquer for eligible land units, Deploy for transports, or None."""
        if self.spec.can_conquer:
            return "conquer"
        return "deploy" if self.spec.can_deploy else None

    def can_move(self, round_number: int) -> bool:
        """Movement, tactical orders and recovery share one decision per round."""
        return (
            not self.recovery
            and round_number not in (self.deployed_round, self.last_moved_round)
            and all(action not in self.used_actions for action in TACTICAL_ACTIONS)
        )

    def can_use_action(self, action: str, round_number: int) -> bool:
        """Check the named round action and the shared limit on tactical orders."""
        return (
            action in ROUND_ACTIONS
            and action in ("rename", "attack", self.secondary_action)
            and (action != "attack" or self.attack > 0)
            and action not in self.used_actions
            and (action == "rename" or self.can_move(round_number))
        )

    def use_action(self, action: str, round_number: int) -> "MapUnit":
        """Record the named action if permitted, or return the unit unchanged."""
        if not self.can_use_action(action, round_number):
            return self
        return replace(self, used_actions=(*self.used_actions, action))

    def recovery_amount(self, stat: str, supply: Supply) -> int:
        """Return the capped gain for a recovery order at the current supply level."""
        if not self.has_recovery_action(stat):
            return 0
        if stat == "defence":
            amount = 15 if self.entrenched else 10
            if self.kind == "infantry":
                amount *= 2
        else:
            amount = supply.repair if stat == "health" else supply.resupply
        return min(amount, self.stat_limit(stat) - getattr(self, stat))

    def recover(
        self, round_number: int, *, supplied: Union[Supply, bool] = True
    ) -> "MapUnit":
        """Resolve one order or passive rest, then clear the round's actions."""
        # Calls without world context use the basic adjacent supply rate.
        if isinstance(supplied, bool):
            supplied = Supply.ADJACENT if supplied else Supply.ISOLATED
        updated = {}
        if self.recovery:
            stat = self.recovery[0]
            updated[stat] = getattr(self, stat) + self.recovery_amount(stat, supplied)
        elif self.can_move(round_number):
            for stat in STAT_ACTIONS:
                if stat == "defence" or supplied is not Supply.ISOLATED:
                    updated[stat] = min(self.stat_limit(stat), getattr(self, stat) + 5)
        if self.spec.terrain == "Sea" and self.last_moved_round != round_number:
            updated["defence"] = min(self.spec.max_defence, self.defence + 10)
        return replace(
            self,
            recovery=(),
            used_actions=(),
            legacy_claim=False,
            entrenched="defence" in self.recovery,
            **updated,
        )
