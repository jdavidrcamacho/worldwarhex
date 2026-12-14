"""Unit production that reserves capacity until the next round."""

from dataclasses import dataclass, replace

from .unit_types import UNIT_TYPES

UNIT_LABELS = {kind: spec.name for kind, spec in UNIT_TYPES.items()}
UNITS_PER_CONTROLLED_TILE = 2
MAX_UNITS_PER_PLAYER = 20


def unit_capacity(controlled_tiles: int) -> int:
    """Return a player's combined division and fleet limit."""
    return min(MAX_UNITS_PER_PLAYER, UNITS_PER_CONTROLLED_TILE * controlled_tiles)


@dataclass(frozen=True)
class Production:
    """Track orders awaiting the next round, ready units, and deployment history."""

    pending: tuple[str, ...] = ()
    ready: tuple[str, ...] = ()
    deployed: tuple[str, ...] = ()

    def available(self, manpower: int, factories: int) -> tuple[int, int]:
        """Return the manpower and factories still available this round."""
        orders = [UNIT_TYPES[kind] for kind in self.pending]
        return (
            manpower - sum(spec.manpower_cost for spec in orders),
            factories - sum(spec.factory_cost for spec in orders),
        )

    def queue(self, unit: str) -> "Production":
        """Append a unit order to this round's pending production."""
        return replace(self, pending=(*self.pending, unit))

    def advance(self) -> "Production":
        """Move all pending orders to the ready queue at the round boundary."""
        return replace(self, pending=(), ready=self.ready + self.pending)

    def deploy(self, unit: str) -> "Production":
        """Consume one ready unit and record its deployment. Raise ValueError if absent."""
        index = self.ready.index(unit)
        return replace(
            self,
            ready=self.ready[:index] + self.ready[index + 1 :],
            deployed=(*self.deployed, unit),
        )
