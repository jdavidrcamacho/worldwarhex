"""Resolve one weighted exchange between two opposing map units."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, Optional

from .hexes import DEFENCE_BONUS, Tile
from .units import MapUnit

if TYPE_CHECKING:
    from .model import WorldState


ATTACK_MODIFIER = {
    "infantry": {"Hills": 5, "Forest": 10, "River": -10, "Mountain": 15},
    "tank": {None: 10, "Hills": -5, "Forest": -15, "River": -20, "Mountain": -30},
}
FLANK_PENALTY = (0, 0, 5, 10, 15, 20, 30)
LIGHT_DAMAGE = (5, 15)
HEAVY_DAMAGE = (30, 40)
ANTI_TRANSPORT_DAMAGE = (80, 119)


@dataclass(frozen=True)
class CombatPreview:
    """Shared combat inputs and result for the player, AI and exchange roll."""

    attack_penalty: float
    terrain_attack: int
    attack: float
    defence_penalty: float
    cover: int
    adjacent_enemies: int
    flank_penalty: int
    defence: float
    chance: float
    fire_damage: Optional[tuple[int, int]]
    can_retaliate: bool
    win_damage: tuple[int, int] = HEAVY_DAMAGE

    @property
    def indirect(self) -> bool:
        """Indirect fire has fixed damage on a win and a loss, without retaliation."""
        return self.fire_damage is not None


@dataclass(frozen=True)
class CombatExchange:
    """Record the winner and health damage suffered by each side in one exchange."""

    attacker_won: bool
    attacker_damage: int
    defender_damage: int
    indirect: bool = False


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


def preview_exchange(
    attacker: MapUnit,
    defender: MapUnit,
    target: Optional[Tile] = None,
    *,
    world: Optional["WorldState"] = None,
) -> CombatPreview:
    """Apply territory first, then target terrain and flanking, before weighting stats."""
    attack_penalty = defence_penalty = 0.0
    enemies = 0
    radius = attacker.spec.fire_range_against(defender.spec.terrain)
    indirect = bool(radius and attacker.spec.terrain != defender.spec.terrain)
    if world is not None:
        target = world.tiles[defender.tile_index]
        attack_penalty = territory_penalty(world, attacker, attacking=True)
        defence_penalty = territory_penalty(world, defender)
        adjacent = world.graph.neighbors[defender.tile_index]
        enemies = sum(
            unit.controller != defender.controller and unit.tile_index in adjacent
            for unit in world.units
        )
        if radius and attacker.tile_index not in adjacent:
            indirect = True

    terrain_attack = cover = 0
    if target is not None:
        terrain_attack = ATTACK_MODIFIER.get(attacker.kind, {}).get(target.feature, 0)
        cover = DEFENCE_BONUS.get(target.feature, {}).get(defender.kind, 0)
    flank = FLANK_PENALTY[enemies]
    attack = attacker.attack * (100 - attack_penalty) / 100
    attack *= (100 + terrain_attack) / 100
    defence = defender.defence * (100 - defence_penalty) / 100
    defence = (defence + cover) * (100 - flank) / 100

    attack_weight = (5 * attack + 3 * attacker.health + 2 * attacker.defence) ** 3
    defence_weight = (5 * defence + 3 * defender.health + 2 * defender.attack) ** 3
    attack_weight *= 100 + 5 * attacker.experience
    defence_weight *= 100 + 5 * defender.experience
    total = attack_weight + defence_weight
    chance = attack_weight / total if total else 0.5
    fire_damage = None
    if indirect:
        fire_damage = (4, 1) if defender.entrenched else (20, 5)
    return CombatPreview(
        attack_penalty,
        terrain_attack,
        attack,
        defence_penalty,
        cover,
        enemies,
        flank,
        defence,
        chance,
        fire_damage,
        not indirect
        and (not attacker.spec.fire_range or bool(defender.spec.fire_range)),
        ANTI_TRANSPORT_DAMAGE
        if attacker.kind == "destroyer" and defender.kind == "transport"
        else HEAVY_DAMAGE,
    )


def attacker_win_chance(
    attacker: MapUnit,
    defender: MapUnit,
    target: Optional[Tile] = None,
    *,
    world: Optional["WorldState"] = None,
) -> float:
    """Return the probability of winning one exchange."""
    return preview_exchange(attacker, defender, target, world=world).chance


def resolve_exchange(
    attacker: MapUnit,
    defender: MapUnit,
    roll: float,
    target: Optional[Tile] = None,
    *,
    world: Optional["WorldState"] = None,
) -> CombatExchange:
    """Resolve the exchange deterministically from a single uniform roll."""
    preview = preview_exchange(attacker, defender, target, world=world)
    won = roll < preview.chance
    if preview.fire_damage:
        hit, miss = preview.fire_damage
        return CombatExchange(
            won, 0, min(defender.health, hit if won else miss), indirect=True
        )

    # Within either outcome the roll is uniform. Split its interval equally
    # among all damage pairs so both damage rolls stay independent and replayable.
    low, high = (0, preview.chance) if won else (preview.chance, 1)
    fraction = (roll - low) / (high - low)
    light_count = LIGHT_DAMAGE[1] - LIGHT_DAMAGE[0] + 1
    heavy_min, heavy_max = preview.win_damage if won else HEAVY_DAMAGE
    heavy_count = heavy_max - heavy_min + 1
    pairs = light_count * heavy_count
    light, heavy = divmod(min(int(fraction * pairs), pairs - 1), heavy_count)
    light += LIGHT_DAMAGE[0]
    heavy += heavy_min
    return CombatExchange(
        attacker_won=won,
        attacker_damage=min(attacker.health, light if won else heavy)
        if preview.can_retaliate
        else 0,
        defender_damage=min(defender.health, heavy if won else light),
    )
