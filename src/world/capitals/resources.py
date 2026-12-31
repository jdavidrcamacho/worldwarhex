"""Capital resources and the capacity rules for increases."""

from dataclasses import dataclass, fields, replace
from math import ceil
from typing import Optional

ENERGY_PER_FACTORY = 100
INCREMENTS = {"manpower": 100, "food": 100, "energy": 200, "factories": 2}
CONSTRUCTION_MANPOWER = {"energy": 100, "factories": 200}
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

    def increase_amount(
        self, resource: str, available_manpower: Optional[int] = None
    ) -> int:
        """Return a full step if capacity and unreserved manpower permit it."""
        if resource not in INCREMENTS:
            return 0
        if available_manpower is None:
            available_manpower = self.manpower
        if available_manpower < CONSTRUCTION_MANPOWER.get(resource, 0):
            return 0
        limit = RESOURCE_CAPS[resource]
        if resource == "manpower":
            limit = min(limit, self.food)
        elif resource == "factories":
            limit = min(limit, self.energy // ENERGY_PER_FACTORY)
        step = INCREMENTS[resource]
        return step if getattr(self, resource) + step <= limit else 0

    def can_increase(
        self, resource: str, available_manpower: Optional[int] = None
    ) -> bool:
        """Check capacity and the workforce left after other orders."""
        return self.increase_amount(resource, available_manpower) > 0

    def increase(self, resource: str) -> "CapitalResources":
        """Apply one improvement, returning the same object if blocked."""
        amount = self.increase_amount(resource)
        if not amount:
            return self
        return replace(self, **{resource: getattr(self, resource) + amount})

    def development_rounds(self, manpower: int, factories: int) -> int:
        """Minimum rounds to reach gross capacity, before military reservations."""
        workers = ceil(max(0, manpower - self.manpower) / INCREMENTS["manpower"])
        batches = ceil(max(0, factories - self.factories) / INCREMENTS["factories"])
        if not batches:
            return workers
        # Food and energy can each grow enough to support one full step per round.
        # A small workforce may need the first round to prepare the first batch.
        first_cost = CONSTRUCTION_MANPOWER["factories"]
        if (
            self.energy
            < (self.factories + INCREMENTS["factories"]) * ENERGY_PER_FACTORY
        ):
            first_cost += CONSTRUCTION_MANPOWER["energy"]
        delay = self.manpower + INCREMENTS["manpower"] < first_cost
        return max(workers, batches + int(delay))


RESOURCE_FIELDS = tuple(field.name for field in fields(CapitalResources))
