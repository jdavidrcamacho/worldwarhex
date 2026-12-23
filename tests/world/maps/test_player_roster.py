import unittest
from random import Random

from world.maps.generation import generate_world
from world.maps.player_setup import PlayerSetup

ROSTER = (
    PlayerSetup("Computer 1", "Blue", "computer"),
    PlayerSetup("Ada", "Red"),
    PlayerSetup("Computer 2", "Violet", "computer"),
    PlayerSetup("Grace", "Orange"),
    PlayerSetup("Lin", "Yellow"),
)


class PlayerRosterTests(unittest.TestCase):
    def test_five_players_have_distinct_owners_and_capitals(self):
        world = generate_world(Random(42), roster=ROSTER, first_seat=1)
        self.assertEqual(len(world.players), 5)
        self.assertEqual(len({player.player_id for player in world.players}), 5)
        self.assertEqual(len({player.start for player in world.players}), 5)
        self.assertTrue(
            all(world.owner(player.start) is player for player in world.players)
        )
        self.assertEqual(world.active_player.name, "Ada")

    def test_hot_seat_passes_between_humans_then_advances_the_round(self):
        world = generate_world(
            Random(42), roster=ROSTER, first_seat=1
        ).increase_resource("food")
        self.assertEqual(world.resources_at(world.active_player.start).food, 1100)
        world = world.next_turn()
        self.assertEqual((world.active_player.name, world.round_number), ("Grace", 1))
        world = world.increase_resource("food")
        self.assertEqual(world.resources_at(world.players[1].start).food, 1100)
        self.assertEqual(world.resources_at(world.players[3].start).food, 1100)
        world = world.next_turn()
        self.assertEqual((world.active_player.name, world.round_number), ("Lin", 1))
        world = world.next_turn()
        self.assertEqual((world.active_player.name, world.round_number), ("Ada", 2))
        self.assertFalse(world.increases_at(world.active_player.start))

    def test_selected_human_opens_and_turn_order_wraps(self):
        world = generate_world(Random(42), roster=ROSTER, first_seat=3)
        self.assertEqual(world.active_player.name, "Grace")
        world = world.next_turn()
        self.assertEqual(world.active_player.name, "Lin")
        world = world.next_turn()
        self.assertEqual((world.active_player.name, world.round_number), ("Ada", 1))
        self.assertEqual(world.resources_at(world.players[0].start).food, 1100)
        world = world.next_turn()
        self.assertEqual((world.active_player.name, world.round_number), ("Grace", 2))
        self.assertEqual(world.resources_at(world.players[2].start).food, 1100)

    def test_selected_computer_acts_before_first_human(self):
        world = generate_world(Random(42), roster=ROSTER, first_seat=2)
        self.assertEqual((world.active_player.name, world.round_number), ("Grace", 1))
        self.assertEqual(world.resources_at(world.players[2].start).food, 1100)
        self.assertEqual(world.resources_at(world.players[0].start).food, 1000)

    def test_computer_only_game_starts_in_spectator_mode_before_any_turns(self):
        world = generate_world(Random(42), roster=(ROSTER[0], ROSTER[2]), first_seat=1)
        self.assertEqual(world.round_number, 1)
        self.assertFalse(world.can_issue_orders)
        self.assertEqual(world.turn_order(), (1, 0))
        for player in world.players:
            self.assertEqual(world.resources_at(player.start).food, 1000)
        advanced = world.next_turn()
        self.assertEqual(advanced.round_number, 2)
        for player in advanced.players:
            self.assertEqual(advanced.resources_at(player.start).food, 1100)

    def test_roster_limit_and_unique_colors(self):
        with self.assertRaisesRegex(ValueError, "between two and six"):
            generate_world(
                Random(42),
                roster=(
                    *ROSTER,
                    PlayerSetup("Extra", "Green"),
                    PlayerSetup("Last", "Indigo"),
                ),
            )
        with self.assertRaisesRegex(ValueError, "different colors"):
            generate_world(Random(42), roster=(ROSTER[0], PlayerSetup("Ada", "Blue")))
