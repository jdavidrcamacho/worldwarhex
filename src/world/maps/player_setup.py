"""Names and territory colors available when starting a world."""

from dataclasses import dataclass

MIN_PLAYERS = 2
MAX_PLAYERS = 6
CONTROLLERS = ("human", "computer")
PERSONALITIES = ("balanced", "aggressive", "defensive", "industrial")

PLAYER_COLORS = {
    "Red": "#d64545",
    "Orange": "#ed8a35",
    "Yellow": "#edcf48",
    "Green": "#44b66c",
    "Blue": "#348ce0",
    "Indigo": "#5545ac",
    "Violet": "#b45bd6",
    "Pink": "#e875a5",
    "Cyan": "#35c9d0",
    "Lime": "#98c93c",
    "Brown": "#95613e",
    "Burgundy": "#8b2635",
    "Navy": "#233e82",
    "Olive": "#808532",
    "Silver": "#b8c2cc",
    "Charcoal": "#414650",
}


def validate_player_name(name: str) -> str:
    """Keep player names safe to include in saved combat reports."""
    name = name.strip()
    if not 1 <= len(name) <= 32 or not name.isprintable():
        raise ValueError("Enter each player name using 1–32 printable characters.")
    return name


@dataclass(frozen=True)
class PlayerSetup:
    """Describe one new-game roster entry using a named palette color and controller."""

    name: str
    color: str
    controller: str = "human"
    personality: str = "balanced"

    def __post_init__(self) -> None:
        """Trim and validate the player name, palette color, and controller."""
        name = validate_player_name(self.name)
        if self.color not in PLAYER_COLORS:
            raise ValueError("Choose a color for each player.")
        if self.controller not in CONTROLLERS:
            raise ValueError("Choose Human or Computer for each player.")
        if self.personality not in PERSONALITIES:
            raise ValueError("Choose a valid computer personality.")
        object.__setattr__(self, "name", name)


DEFAULT_PLAYER = PlayerSetup("Player 1", "Red")
DEFAULT_COMPUTER = PlayerSetup("Player 2", "Blue", "computer")
