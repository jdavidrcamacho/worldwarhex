"""Run computer turns for the current round."""

from random import random
from typing import TYPE_CHECKING, Callable, Optional

from ..maps.combat import CombatObserver
from .economy import manage_economy
from .military import ActionObserver, manage_military

if TYPE_CHECKING:
    from ..maps.model import WorldState


def play_computer_turn(
    world: "WorldState",
    player_key: str,
    roll: Callable[[], float] = random,
    *,
    on_combat: Optional[CombatObserver] = None,
    on_action: Optional[ActionObserver] = None,
) -> "WorldState":
    """Develop the player's provinces, then issue unit orders using the supplied combat roll."""
    if world.result:
        return world
    return manage_military(
        manage_economy(world, player_key), player_key, roll, on_combat, on_action
    )
