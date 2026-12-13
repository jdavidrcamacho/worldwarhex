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
    pending: tuple[str, ...] = ()
    ready: tuple[str, ...] = ()
    deployed: tuple[str, ...] = ()
    prepaid: int = 0

    def available(self, manpower: int, factories: int) -> tuple[int, int]:
        """Return the manpower and factories still available this round."""
        unpaid = [UNIT_TYPES[kind] for kind in self.pending[self.prepaid :]]
        return (
            manpower - sum(spec.manpower_cost for spec in unpaid),
            factories - sum(spec.factory_cost for spec in unpaid),
        )

    def queue(self, unit: str) -> "Production":
        return replace(self, pending=(*self.pending, unit))

    def advance(self) -> "Production":
        return replace(self, pending=(), ready=self.ready + self.pending, prepaid=0)

    def deploy(self, unit: str) -> "Production":
        index = self.ready.index(unit)
        return replace(
            self,
            ready=self.ready[:index] + self.ready[index + 1 :],
            deployed=(*self.deployed, unit),
        )
