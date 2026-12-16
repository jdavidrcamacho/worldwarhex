"""Resolve one weighted exchange between two opposing map units."""

from dataclasses import dataclass
from typing import Callable, Optional

from .hexes import DEFENCE_BONUS, Tile
from .units import MapUnit


@dataclass(frozen=True)
class CombatExchange:
    """Record the winner and health damage suffered by each side in one exchange."""

    attacker_won: bool
    attacker_damage: int
    defender_damage: int


CombatObserver = Callable[[Tile, Tile, CombatExchange], None]


def attacker_win_chance(
    attacker: MapUnit, defender: MapUnit, target: Optional[Tile] = None
) -> float:
    """Return the attacker's win probability from cubed, weighted unit statistics."""
    cover = DEFENCE_BONUS.get(target.feature, 0) if target else 0
    attack_weight = (
        5 * attacker.attack + 3 * attacker.health + 2 * attacker.defence
    ) ** 3
    defence_weight = (
        5 * (defender.defence + cover) + 3 * defender.health + 2 * defender.attack
    ) ** 3
    attack_weight *= 100 + 5 * attacker.experience
    defence_weight *= 100 + 5 * defender.experience
    total = attack_weight + defence_weight
    return attack_weight / total if total else 0.5


def resolve_exchange(
    attacker: MapUnit, defender: MapUnit, roll: float, target: Optional[Tile] = None
) -> CombatExchange:
    """Compare a roll in [0, 1) with the win probability and cap damage at remaining health."""
    won = roll < attacker_win_chance(attacker, defender, target)
    return CombatExchange(
        attacker_won=won,
        attacker_damage=min(attacker.health, 10 if won else 35),
        defender_damage=min(defender.health, 35 if won else 10),
    )
