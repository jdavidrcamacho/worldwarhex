"""Shared production, statistics, and capabilities for each unit type."""

from dataclasses import dataclass


@dataclass(frozen=True)
class UnitType:
    """Define a unit type's terrain, production costs, stat limits, and available abilities."""

    name: str
    terrain: str
    symbol: str
    manpower_cost: int
    factory_cost: int
    max_health: int
    max_attack: int
    max_defence: int
    move_range: int

    can_conquer: bool = False
    can_entrench: bool = False
    can_deploy: bool = False
    fire_range: int = 0

    def fire_range_against(self, terrain: str) -> int:
        """Ship-to-ship combat uses an open approach instead of bombardment."""
        if self.terrain == terrain == "Sea":
            return 0
        return self.fire_range


UNIT_TYPES = {
    "infantry": UnitType(
        "Infantry Division",
        "Land",
        "X",
        1000,
        10,
        100,
        50,
        100,
        1,
        can_conquer=True,
        can_entrench=True,
    ),
    "artillery": UnitType(
        "Artillery Division",
        "Land",
        "●",
        300,
        20,
        60,
        90,
        20,
        1,
        can_conquer=True,
        can_entrench=True,
        fire_range=2,
    ),
    "tank": UnitType(
        "Tank Division",
        "Land",
        "⬭",
        500,
        25,
        120,
        100,
        60,
        2,
        can_conquer=True,
        can_entrench=True,
    ),
    "transport": UnitType(
        "Transport", "Sea", "T", 500, 20, 100, 10, 30, 3, can_deploy=True
    ),
    "destroyer": UnitType(
        "Destroyer", "Sea", "DD", 300, 40, 120, 100, 80, 3, fire_range=2
    ),
}
