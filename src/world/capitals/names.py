"""Default capital names and validation for player edits."""

CITY_NAMES = (
    "Ashford",
    "Brightmere",
    "Dunwick",
    "Eastwatch",
    "Fairhaven",
    "Glenbrook",
    "Highridge",
    "Ironvale",
    "Kingsport",
    "Larkspur",
    "Oakrest",
    "Briarhold",
    "Redwater",
    "Silverbrook",
    "Stonehaven",
    "Westmere",
    "Whitecliff",
    "Windfall",
)


def validate_city_name(name: str) -> str:
    """Trim a city name and reject blank, multiline, or oversized names."""
    name = name.strip()
    if not 1 <= len(name) <= 40 or not name.isprintable():
        raise ValueError("Enter a city name of 1–40 printable characters.")
    return name
