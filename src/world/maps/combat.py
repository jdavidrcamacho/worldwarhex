"""Resolve one weighted exchange between two opposing map units."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, Optional

from .hexes import DEFENCE_BONUS, Tile
from .units import MapUnit

if TYPE_CHECKING:
    from .model import WorldState


TANK_ATTACK_MODIFIER = {
    None: 10,
    "Hills": -5,
    "Forest": -10,
    "Mountain": -20,
    "River": -15,
}


@dataclass(frozen=True)
class CombatExchange:
    """Record the winner and health damage suffered by each side in one exchange."""

    attacker_won: bool
    attacker_damage: int
    defender_damage: int


CombatObserver = Callable[[Tile, Tile, CombatExchange], None]


def territory_penalty(
    world: "WorldState", unit: MapUnit, *, attacking: bool = False
) -> float:
    """Return the percentage lost from the active combat stat on this hex."""
    province = world.provinces[unit.tile_index]
    if province is None or province.owner_id == unit.controller:
        return 0
    penalty = 5 if province.owner_id is None else 10
    return penalty / 2 if attacking else penalty


def attacker_win_chance(
    attacker: MapUnit,
    defender: MapUnit,
    target: Optional[Tile] = None,
    *,
    world: Optional["WorldState"] = None,
) -> float:
    """Return the attacker's win probability from cubed, weighted unit statistics."""
    cover = DEFENCE_BONUS.get(target.feature, 0) if target else 0
    attack_penalty = (
        territory_penalty(world, attacker, attacking=True) if world is not None else 0
    )
    attack = attacker.attack * (100 - attack_penalty) / 100
    if attacker.kind == "tank" and target is not None:
        attack *= (100 + TANK_ATTACK_MODIFIER[target.feature]) / 100
    attack_weight = (5 * attack + 3 * attacker.health + 2 * attacker.defence) ** 3
    penalty = territory_penalty(world, defender) if world is not None else 0
    defence = defender.defence * (100 - penalty) / 100
    defence_weight = (
        5 * (defence + cover) + 3 * defender.health + 2 * defender.attack
    ) ** 3
    attack_weight *= 100 + 5 * attacker.experience
    defence_weight *= 100 + 5 * defender.experience
    total = attack_weight + defence_weight
    return attack_weight / total if total else 0.5


def resolve_exchange(
    attacker: MapUnit,
    defender: MapUnit,
    roll: float,
    target: Optional[Tile] = None,
    *,
    world: Optional["WorldState"] = None,
) -> CombatExchange:
    """Compare a roll in [0, 1) with the win probability and cap damage at remaining health."""
    won = roll < attacker_win_chance(attacker, defender, target, world=world)
    return CombatExchange(
        attacker_won=won,
        attacker_damage=min(attacker.health, 10 if won else 35),
        defender_damage=min(defender.health, 35 if won else 10),
    )
