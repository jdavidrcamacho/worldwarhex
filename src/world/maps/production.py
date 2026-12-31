"""Unit production that reserves capacity until the next round."""

from dataclasses import dataclass, replace

from .unit_types import UNIT_TYPES

UNITS_PER_CONTROLLED_TILE = 1
MAX_UNITS_PER_PLAYER = 35
PREVIOUS_COSTS = {
    "infantry": (1000, 10),
    "tank": (500, 25),
    "artillery": (300, 20),
    "transport": (500, 20),
    "destroyer": (300, 40),
}
LEGACY_TANK_PREMIUM = 40 - PREVIOUS_COSTS["tank"][1]


def unit_capacity(controlled_tiles: int) -> int:
    """Return a player's combined division and fleet limit."""
    return min(MAX_UNITS_PER_PLAYER, UNITS_PER_CONTROLLED_TILE * controlled_tiles)


@dataclass(frozen=True)
class Production:
    """Track orders awaiting the next round, ready units, and deployment history."""

    pending: tuple[str, ...] = ()
    ready: tuple[str, ...] = ()
    deployed: tuple[str, ...] = ()
    legacy_pending: int = 0  # Prefix ordered before the v8 price change.
    legacy_tanks: int = 0  # Pending orders placed at the original 40-factory price.

    def available(self, manpower: int, factories: int) -> tuple[int, int]:
        """Return the manpower and factories still available this round."""
        for i, kind in enumerate(self.pending):
            spec = UNIT_TYPES[kind]
            workers, plants = (
                PREVIOUS_COSTS[kind]
                if i < self.legacy_pending
                else (spec.manpower_cost, spec.factory_cost)
            )
            manpower -= workers
            factories -= plants
        return manpower, factories - self.legacy_tanks * LEGACY_TANK_PREMIUM

    def queue(self, unit: str) -> "Production":
        """Append a unit order to this round's pending production."""
        return replace(self, pending=(*self.pending, unit))

    def advance(self) -> "Production":
        """Move all pending orders to the ready queue at the round boundary."""
        return replace(
            self,
            pending=(),
            ready=self.ready + self.pending,
            legacy_tanks=0,
            legacy_pending=0,
        )

    def deploy(self, unit: str) -> "Production":
        """Consume one ready unit and record its deployment. Raise ValueError if absent."""
        index = self.ready.index(unit)
        return replace(
            self,
            ready=self.ready[:index] + self.ready[index + 1 :],
            deployed=(*self.deployed, unit),
        )
