"""Run reproducible, headless AI matches using the normal game rules."""

import argparse
import json
from collections import Counter
from pathlib import Path
from random import Random
from statistics import mean
from time import perf_counter

from .ai.controller import play_computer_turn
from .maps.generation import generate_world
from .maps.hexes import MAP_SIZES
from .maps.player_setup import (
    MAX_PLAYERS,
    MIN_PLAYERS,
    PERSONALITIES,
    PLAYER_COLORS,
    PlayerSetup,
)
from .maps.terrain import MAP_TYPES
from .rules.game_mode import GameMode, VictorySettings
from .rules.turns import resolve_round, turn_order

SIZES = dict(zip(("small", "medium", "large", "huge"), MAP_SIZES))


def simulate(
    map_type,
    size,
    seed,
    rotation,
    rounds,
    *,
    personalities=PERSONALITIES,
    settings=VictorySettings(),
):
    """Rotate personalities over fixed starting positions and seed combat separately."""
    if rounds < 1 or not MIN_PLAYERS <= len(personalities) <= MAX_PLAYERS:
        raise ValueError("Choose positive rounds and two to six players.")
    rotation %= len(personalities)
    styles = personalities[rotation:] + personalities[:rotation]
    roster = tuple(
        PlayerSetup(f"{style} {seat}", color, "computer", style)
        for seat, (style, color) in enumerate(zip(styles, PLAYER_COLORS), 1)
    )
    world = generate_world(
        Random(seed),
        roster=roster,
        map_type=map_type,
        size=SIZES[size],
        victory_settings=settings,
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
            territory_history={},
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
        if number in (10, 25, 50, 100):
            for key, row in metrics.items():
                row["territory_history"][number] = territory[key]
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
    winner = None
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
        winner_seat=winner,
        mode=settings.mode.label,
        territory_percent=settings.territory_percent,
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
    parser.add_argument(
        "--players",
        type=int,
        choices=range(MIN_PLAYERS, MAX_PLAYERS + 1),
        help="Default 4 or the supplied personality count",
    )
    parser.add_argument(
        "--personalities",
        nargs="+",
        choices=PERSONALITIES,
        help="One personality per seat, repeated names allowed",
    )
    parser.add_argument(
        "--rotations",
        type=int,
        help="Starting seat rotations per seed (default one per player)",
    )
    modes = {mode.label: mode for mode in GameMode}
    parser.add_argument(
        "--mode", choices=modes, default=GameMode.CAPITAL_CONQUEST.label
    )
    parser.add_argument(
        "--territory-percent",
        type=int,
        default=70,
        help="World Domination threshold (51-100)",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if min(args.rounds, args.seeds) < 1:
        parser.error("rounds and seeds must be positive")
    styles = tuple(args.personalities or PERSONALITIES)
    count = args.players or len(styles)
    if not MIN_PLAYERS <= count <= MAX_PLAYERS or (
        args.personalities and len(styles) != count
    ):
        parser.error("Choose two to six seats with one personality per seat")
    styles = tuple(styles[i % len(styles)] for i in range(count))
    rotations = args.rotations if args.rotations is not None else count
    if not 1 <= rotations <= count:
        parser.error("Rotations must be between one and the number of seats")
    try:
        settings = VictorySettings(modes[args.mode], args.territory_percent)
    except ValueError as error:
        parser.error(str(error))
    if args.output:
        try:
            args.output.touch(exist_ok=False)
        except OSError as error:
            parser.error(str(error))
    for name in args.maps:
        for size in args.sizes:
            outcomes = Counter()
            seat_wins = Counter()
            built = Counter()
            losses = Counter()
            landings = 0
            territory = Counter()
            observations = Counter()
            durations = []
            seconds = 0
            for seed in range(args.seed, args.seed + args.seeds):
                for rotation in range(rotations):
                    start = perf_counter()
                    result = simulate(
                        name,
                        size,
                        seed,
                        rotation,
                        args.rounds,
                        personalities=styles,
                        settings=settings,
                    )
                    seconds += perf_counter() - start
                    if args.output:
                        with args.output.open("a", encoding="utf-8") as file:
                            print(json.dumps(result), file=file)
                    outcomes[result["outcome"]] += 1
                    if result["winner_seat"]:
                        seat_wins[result["winner_seat"]] += 1
                    durations.append(result["rounds"])
                    for row in result["players"].values():
                        built.update(row["built"])
                        losses.update(row["combat_losses"])
                        landings += row["landings"]
                        for number, land in row["territory_history"].items():
                            key = (row["personality"], number)
                            territory[key] += land
                            observations[key] += 1
            games = len(durations)
            print(
                name,
                size,
                settings.label,
                games,
                "matches, mean rounds",
                round(mean(durations), 2),
                "mean seconds",
                round(seconds / games, 3),
                "outcomes",
                dict(outcomes),
                "timeout rate",
                f"{outcomes['timeout'] / games:.1%}",
            )
            print(
                "Seat win rates",
                {seat: f"{seat_wins[seat] / games:.1%}" for seat in result["players"]},
            )
            for style, seats in Counter(styles).items():
                averages = {
                    n: round(territory[style, n] / observations[style, n], 2)
                    for n in (10, 25, 50, 100)
                    if observations[style, n]
                }
                print(
                    style,
                    "wins per start",
                    f"{outcomes[style] / (games * seats):.1%}",
                    "mean territory",
                    averages,
                )
            # A landing converts a transport into a new infantry division.
            entries = built.copy()
            entries["infantry"] += landings
            print(
                "Built",
                dict(built),
                "combat losses",
                dict(losses),
                "landings",
                landings,
                "losses per unit entering service",
                {
                    kind: round(losses[kind] / total, 3)
                    for kind, total in entries.items()
                    if total
                },
                flush=True,
            )


if __name__ == "__main__":
    main()
