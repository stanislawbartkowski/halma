"""Play strategies against each other, to see how good they are. It needs no server.

uv run compare.py race:hard rival:medium --games 40 --size 10
"""

import argparse
import os
import random
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat

from halma import Halma
from strategies import create

OPENING = 6  # random moves at the start, because strategies alone would repeat the same few games


def play(players: list[str], size: int, number: int, max_turns: int) -> tuple[str, dict[str, list[float]]]:
    """One game. Returns who won, and the seconds that each player needed for its moves."""
    turned = players[number % len(players) :] + players[: number % len(players)]  # every seat in turn
    rng = random.Random(number)
    seats = {seat: create(*name.split(":"), rng=rng) for seat, name in enumerate(turned, 1)}
    game = Halma(size, len(players), first=rng.randint(1, len(players)))
    seconds = {name: [] for name in players}
    for _ in range(OPENING):
        path = rng.choice(game.legal_paths(game.to_move))
        game.move(path[0], path[-1])
    while not game.result and game.turn <= max_turns:
        seat = game.to_move
        start = time.perf_counter()
        path = seats[seat].choose(game.copy())
        seconds[turned[seat - 1]].append(time.perf_counter() - start)
        game.move(path[0], path[-1])
    winners = game.result.winners if game.result else []
    return (turned[winners[0] - 1] if winners else "nobody"), seconds


def main() -> None:
    parser = argparse.ArgumentParser(description="Play strategies against each other.")
    parser.add_argument("players", nargs="+", help="2 or 4, such as race:hard")
    parser.add_argument("--size", type=int, default=8, help="8, 10 or 16")
    parser.add_argument("--games", type=int, default=20)
    args = parser.parse_args()

    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        games = list(
            pool.map(play, repeat(args.players), repeat(args.size), range(args.games), repeat(1000))
        )
    wins = Counter(winner for winner, _ in games)
    for name in dict.fromkeys(args.players):
        times = sorted(second for _, seconds in games for second in seconds[name])
        print(
            f"{name:15} won {wins[name]:3} of {args.games}   "
            f"{1000 * sum(times) / len(times):5.0f} ms a move, {1000 * times[-1]:5.0f} at most"
        )
    if wins["nobody"]:
        print(f"{'unfinished':15}     {wins['nobody']:3}")


if __name__ == "__main__":
    main()
