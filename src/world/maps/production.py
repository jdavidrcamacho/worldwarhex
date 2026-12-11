"""Unit production that reserves capacity until the next round."""

from dataclasses import dataclass, replace

UNIT_LABELS = {"division": "Land Division", "fleet": "Navy Fleet"}
MANPOWER_COST = 1000
FACTORY_COST = 10


@dataclass(frozen=True)
class Production:
    pending: tuple[str, ...] = ()
    ready: tuple[str, ...] = ()
    deployed: tuple[str, ...] = ()

    def available(self, manpower: int, factories: int) -> tuple[int, int]:
        """Return the manpower and factories still available this round."""
        count = len(self.pending)
        return manpower - count * MANPOWER_COST, factories - count * FACTORY_COST

    def queue(self, unit: str) -> "Production":
        return replace(self, pending=(*self.pending, unit))

    def advance(self) -> "Production":
        return replace(self, pending=(), ready=self.ready + self.pending)

    def deploy(self, unit: str) -> "Production":
        index = self.ready.index(unit)
        return replace(
            self,
            ready=self.ready[:index] + self.ready[index + 1 :],
            deployed=(*self.deployed, unit),
        )
