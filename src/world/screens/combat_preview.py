"""Explain the exchange before a player commits an attack."""

from ..maps.combat import HEAVY_DAMAGE, LIGHT_DAMAGE, preview_exchange
from ..maps.model import WorldState
from ..maps.units import MapUnit


def combat_prompt(world: WorldState, attacker: MapUnit, defender: MapUnit) -> str:
    """Show the same modifiers, odds and damage rules used by combat resolution."""
    preview = preview_exchange(attacker, defender, world=world)
    target = world.tiles[defender.tile_index]
    terrain = target.feature or ("Plains" if target.terrain == "Land" else "Sea")
    if preview.fire_damage:
        hit, miss = preview.fire_damage
        damage = f"Indirect fire deals {hit} HP on a win or {miss} HP on a loss. No retaliation."
        if defender.entrenched:
            damage = "Entrenchment reduces damage.\n" + damage
    elif preview.win_damage != HEAVY_DAMAGE:

        def lethal(bounds: tuple[int, int]) -> float:
            low, high = bounds
            return max(0, high - max(low, defender.health) + 1) / (high - low + 1)

        sink = preview.chance * lethal(preview.win_damage) + (
            1 - preview.chance
        ) * lethal(LIGHT_DAMAGE)
        damage = (
            f"Chance to sink transport: {sink:.1%}\n"
            f"On a win, the destroyer deals {preview.win_damage[0]}–{preview.win_damage[1]} HP "
            f"and loses {LIGHT_DAMAGE[0]}–{LIGHT_DAMAGE[1]} HP.\n"
            f"On a loss, it deals {LIGHT_DAMAGE[0]}–{LIGHT_DAMAGE[1]} HP "
            f"and loses {HEAVY_DAMAGE[0]}–{HEAVY_DAMAGE[1]} HP."
        )
    else:
        damage = (
            f"Winner loses {LIGHT_DAMAGE[0]}–{LIGHT_DAMAGE[1]} HP.\n"
            f"Loser loses {HEAVY_DAMAGE[0]}–{HEAVY_DAMAGE[1]} HP."
        )
    return (
        f"Exchange win chance {preview.chance:.1%}\n\n"
        f"Attacker · {attacker.display_name}\n"
        f"{attacker.health} HP · {attacker.defence} defence · {attacker.experience} XP\n"
        f"Attack {attacker.attack} → {preview.attack:.2f}\n"
        f"Territory {-preview.attack_penalty:g}%\n{terrain} {preview.terrain_attack:+d}%\n\n"
        f"Defender · {defender.display_name}\n"
        f"{defender.health} HP · {defender.attack} attack · {defender.experience} XP\n"
        f"Defence {defender.defence} → {preview.defence:.2f}\n"
        f"Territory {-preview.defence_penalty:g}% · Cover +{preview.cover}\n"
        f"Flanking {-preview.flank_penalty}% · Enemies {preview.adjacent_enemies}\n\n"
        f"{damage}\n\nAttack now?"
    )
