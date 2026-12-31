"""Run reproducible, headless AI matches using the normal game rules."""

import argparse
import json
from collections import Counter
from pathlib import Path
from random import Random
from statistics import mean

from .ai.controller import play_computer_turn
from .maps.generation import generate_world
from .maps.hexes import MAP_SIZES
from .maps.player_setup import PERSONALITIES, PLAYER_COLORS, PlayerSetup
from .maps.terrain import MAP_TYPES
from .rules.turns import resolve_round, turn_order

SIZES = dict(zip(("small", "medium", "large", "huge"), MAP_SIZES))


def simulate(map_type, size, seed, rotation, rounds):
    """Rotate personalities over fixed starting positions and seed combat separately."""
    styles = PERSONALITIES[rotation:] + PERSONALITIES[:rotation]
    roster = tuple(
        PlayerSetup(style, color, "computer", style)
        for style, color in zip(styles, PLAYER_COLORS)
    )
    world = generate_world(
        Random(seed), roster=roster, map_type=map_type, size=SIZES[size]
    )
    rng = Random(seed)
    metrics = {
        p.player_id: dict(
            personality=p.personality,
            built=Counter(),
            first_built={},
            combat_losses=Counter(),
            landings=0,
            upgrades=0,
            largest_territory_deficit=0,
        )
        for p in world.players
    }

    def observe(snapshot, key, source, target, exchange):
        """Compare consecutive action snapshots to distinguish landings from deaths."""
        nonlocal previous
        if exchange:
            for index in (source, target):
                if snapshot.unit_at(snapshot.tiles[index]) is None:
                    lost = previous.unit_at(previous.tiles[index])
                    metrics[lost.controller]["combat_losses"][lost.kind] += 1
        elif (
            source is not None
            and snapshot.tiles[source].terrain == "Sea"
            and snapshot.tiles[target].terrain == "Land"
        ):
            metrics[key]["landings"] += 1
        previous = snapshot

    for number in range(1, rounds + 1):
        previous = world
        for seat in turn_order(world):
            key = world.players[seat].player_id
            world = play_computer_turn(world, key, rng.random, on_action=observe)
        updated = resolve_round(world)
        for before, after in zip(world.provinces, updated.provinces):
            if not before or not before.owner_id:
                continue
            row = metrics[before.owner_id]
            row["upgrades"] += len(before.increases)
            if not updated.result and after.owner_id == before.owner_id:
                for kind in before.production.pending:
                    row["built"][kind] += 1
                    row["first_built"].setdefault(kind, number)
        territory = Counter(p.owner_id for p in updated.provinces if p and p.owner_id)
        lead = max(territory.values(), default=0)
        for key, count in territory.items():
            row = metrics[key]
            row["largest_territory_deficit"] = max(
                row["largest_territory_deficit"], lead - count
            )
        world = updated
        if world.result:
            break

    for player, stats in zip(world.players, world.statistics):
        provinces = [p for p in world.provinces if p and p.owner_id == player.player_id]
        metrics[player.player_id].update(
            territory=len(provinces),
            factories=sum(p.resources.factories for p in provinces),
            **vars(stats),
        )
    outcome = "timeout"
    if world.result:
        winner = world.result.winner_id
        outcome = metrics[winner]["personality"] if winner else "draw"
    return dict(
        map=map_type,
        size=size,
        seed=seed,
        rotation=rotation,
        rounds=number,
        outcome=outcome,
        players=metrics,
    )


def main():
    """Report each configuration separately and optionally save per-match JSON lines."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maps", nargs="+", choices=MAP_TYPES, default=["Land"])
    parser.add_argument("--sizes", nargs="+", choices=SIZES, default=["small"])
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--seeds", type=int, default=1)
    parser.add_argument("--rounds", type=int, default=300)
    parser.add_argument("--rotations", type=int, choices=range(1, 5), default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if min(args.rounds, args.seeds) < 1:
        parser.error("rounds and seeds must be positive")
    if args.output:
        try:
            args.output.touch(exist_ok=False)
        except OSError as error:
            parser.error(str(error))
    for name in args.maps:
        for size in args.sizes:
            outcomes = Counter()
            durations = []
            for seed in range(args.seed, args.seed + args.seeds):
                for rotation in range(args.rotations):
                    result = simulate(name, size, seed, rotation, args.rounds)
                    if args.output:
                        with args.output.open("a", encoding="utf-8") as file:
                            print(json.dumps(result), file=file)
                    outcomes[result["outcome"]] += 1
                    durations.append(result["rounds"])
            print(
                name,
                size,
                len(durations),
                "matches, mean rounds",
                round(mean(durations), 2),
                "outcomes",
                dict(outcomes),
                "win rates",
                {
                    style: f"{outcomes[style] / len(durations):.1%}"
                    for style in PERSONALITIES
                },
                flush=True,
            )


if __name__ == "__main__":
    main()
