"""Capital resources and the capacity rules for increases."""

from dataclasses import dataclass, fields, replace

ENERGY_PER_FACTORY = 100


@dataclass(frozen=True)
class CapitalResources:
    manpower: int = 1000
    food: int = 1000
    energy: int = 1000
    factories: int = 10

    def __post_init__(self) -> None:
        if any(type(value) is not int or value < 0 for value in vars(self).values()):
            raise ValueError("Capital resources must be nonnegative whole numbers.")
        if (
            self.manpower > self.food
            or self.factories * ENERGY_PER_FACTORY > self.energy
        ):
            raise ValueError("Capital resources exceed available food or energy.")

    def can_increase(self, resource: str) -> bool:
        """Check whether the capital can support one more unit."""
        if resource == "manpower":
            return self.manpower + 1 <= self.food
        if resource == "factories":
            return (self.factories + 1) * ENERGY_PER_FACTORY <= self.energy
        return resource in ("food", "energy")

    def increase(self, resource: str) -> "CapitalResources":
        """Increase one resource by one when capacity allows it."""
        if not self.can_increase(resource):
            return self
        return replace(self, **{resource: getattr(self, resource) + 1})


RESOURCE_FIELDS = tuple(field.name for field in fields(CapitalResources))
