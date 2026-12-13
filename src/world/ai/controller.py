"""Run computer turns for the current round."""

from random import random
from typing import TYPE_CHECKING, Callable

from .economy import manage_economy
from .military import manage_military

if TYPE_CHECKING:
    from ..maps.model import WorldState


def play_computer_turns(
    world: "WorldState", roll: Callable[[], float] = random
) -> "WorldState":
    for player in world.players:
        if player.controller == "computer":
            world = play_computer_turn(world, player.key, roll)
    return world


def play_computer_turn(
    world: "WorldState", player_key: str, roll: Callable[[], float] = random
) -> "WorldState":
    return manage_military(manage_economy(world, player_key), player_key, roll)
