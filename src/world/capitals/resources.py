"""Capital resources and the capacity rules for increases."""

from dataclasses import dataclass, fields, replace

ENERGY_PER_FACTORY = 100
ENERGY_INCREASE = 10
RESOURCE_CAPS = {"manpower": 5000, "food": 5000, "energy": 10000, "factories": 100}


@dataclass(frozen=True)
class CapitalResources:
    """Store manpower, food, energy, and factories subject to province capacity rules."""

    manpower: int = 1000
    food: int = 1000
    energy: int = 1000
    factories: int = 10

    def __post_init__(self) -> None:
        """Reject negative or non-integer resources and enforce food and energy capacity."""
        if any(type(value) is not int or value < 0 for value in vars(self).values()):
            raise ValueError("Capital resources must be nonnegative whole numbers.")
        if (
            self.manpower > self.food
            or self.factories * ENERGY_PER_FACTORY > self.energy
        ):
            raise ValueError("Capital resources exceed available food or energy.")

    def can_increase(self, resource: str) -> bool:
        """Check whether the requested resource can grow within its cap and capacity."""
        if (
            resource not in RESOURCE_CAPS
            or getattr(self, resource) >= RESOURCE_CAPS[resource]
        ):
            return False
        if resource == "manpower":
            return self.manpower + 1 <= self.food
        if resource == "factories":
            return (self.factories + 1) * ENERGY_PER_FACTORY <= self.energy
        return True

    def increase(self, resource: str) -> "CapitalResources":
        """Add ten energy or one unit of another resource, up to its province cap.

        Return the current value object if the resource cannot increase.
        """
        if not self.can_increase(resource):
            return self
        increment = ENERGY_INCREASE if resource == "energy" else 1
        total = min(RESOURCE_CAPS[resource], getattr(self, resource) + increment)
        return replace(self, **{resource: total})


RESOURCE_FIELDS = tuple(field.name for field in fields(CapitalResources))
