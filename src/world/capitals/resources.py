"""Capital resources and the capacity rules for increases."""

from dataclasses import dataclass, fields, replace
from math import ceil

ENERGY_PER_FACTORY = 100
INCREMENTS = {"manpower": 100, "food": 100, "energy": 200, "factories": 2}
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
        if any(getattr(self, name) > limit for name, limit in RESOURCE_CAPS.items()):
            raise ValueError("Capital resources exceed province caps.")
        if (
            self.manpower > self.food
            or self.factories * ENERGY_PER_FACTORY > self.energy
        ):
            raise ValueError("Capital resources exceed available food or energy.")

    def increase_amount(self, resource: str) -> int:
        """Limit each improvement to the available food, energy and province caps."""
        if resource not in INCREMENTS:
            return 0
        limit = RESOURCE_CAPS[resource]
        if resource == "manpower":
            limit = min(limit, self.food)
        elif resource == "factories":
            limit = min(limit, self.energy // ENERGY_PER_FACTORY)
        return max(0, min(INCREMENTS[resource], limit - getattr(self, resource)))

    def can_increase(self, resource: str) -> bool:
        return self.increase_amount(resource) > 0

    def increase(self, resource: str) -> "CapitalResources":
        """Apply one improvement, returning the same object if blocked."""
        amount = self.increase_amount(resource)
        if not amount:
            return self
        return replace(self, **{resource: getattr(self, resource) + amount})

    def development_rounds(self, manpower: int, factories: int) -> int:
        """Minimum full improvement rounds, growing all four resources in parallel."""
        required = {
            "manpower": manpower,
            "food": manpower,
            "factories": factories,
            "energy": factories * ENERGY_PER_FACTORY,
        }
        return max(
            ceil(max(0, target - getattr(self, name)) / INCREMENTS[name])
            for name, target in required.items()
        )


RESOURCE_FIELDS = tuple(field.name for field in fields(CapitalResources))
