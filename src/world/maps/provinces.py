"""Ownership and economic state attached to a land hex."""

from dataclasses import dataclass
from typing import Optional

from ..capitals.resources import CapitalResources
from .production import Production


@dataclass(frozen=True)
class Province:
    resources: CapitalResources
    owner_id: Optional[str] = None
    capital_of: Optional[str] = None
    production: Production = Production()
    increases: frozenset[str] = frozenset()
