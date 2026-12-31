"""Mutually exclusive victory conditions chosen at match creation."""

from dataclasses import dataclass
from enum import Enum


class GameMode(str, Enum):
    CAPITAL_CONQUEST = "capital_conquest"
    TOTAL_CONQUEST = "total_conquest"
    TERRITORIAL_DOMINATION = "territorial_domination"

    @property
    def label(self):
        """Keep display names independent of the identifiers stored in saves."""
        return {
            GameMode.CAPITAL_CONQUEST: "Capture the Capital",
            GameMode.TOTAL_CONQUEST: "Total Conquest",
            GameMode.TERRITORIAL_DOMINATION: "World Domination",
        }[self]


@dataclass(frozen=True)
class VictorySettings:
    mode: GameMode = GameMode.CAPITAL_CONQUEST
    territory_percent: int = 70

    def __post_init__(self):
        if not isinstance(self.mode, GameMode):
            raise ValueError("Invalid game mode.")
        if (
            type(self.territory_percent) is not int
            or not 51 <= self.territory_percent <= 100
        ):
            raise ValueError("Choose a whole victory percentage from 51 to 100.")

    @property
    def label(self):
        if self.mode == GameMode.TERRITORIAL_DOMINATION:
            return f"{self.mode.label} · {self.territory_percent}%"
        return self.mode.label
