"""Ownership and economic state attached to a land hex."""

from dataclasses import dataclass
from typing import Optional

from ..capitals.resources import CapitalResources
from .production import Production


@dataclass(frozen=True)
class Province:
    """Store a land hex's current owner, original capital affiliation, and economy."""

    resources: CapitalResources
    owner_id: Optional[str] = None
    capital_of: Optional[str] = None
    production: Production = Production()
    increases: frozenset[str] = frozenset()
    former_city_name: Optional[str] = None
    construction_manpower: int = 0  # Reserved locally until the round ends.
