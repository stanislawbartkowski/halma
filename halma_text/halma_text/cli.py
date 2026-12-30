"""The conversation with the player: the opening questions, then one move at a time."""

import argparse
import contextlib
import re

import httpx

from automated_player import AutomatedPlayer
from halma_text.board import SYMBOLS, TARGET, TRAIL, corner, draw
from halma_text.client import ApiError, GameClient

MOVE = re.compile(r"([a-p]\d{1,2})(?:\s*(?:->|-|>)\s*|\s+)([a-p]\d{1,2})")
HELP = """\
  a4 -> a5    move a piece (a4 a5 works too); for a chain of jumps, give only the last square
  moves       list all your moves
  moves a4    list the moves of one piece
  help        show this list
  quit        leave the game"""


class Quit(Exception):
    """The player wants to stop."""


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="halma_text", description="Play Halma against automated players in a terminal."
    )
    parser.add_argument("base_url", nargs="?", default="http://127.0.0.1:8000")
    base_url = parser.parse_args().base_url
    try:
        with httpx.Client(base_url=base_url) as http:
            run(http)
    except (Quit, KeyboardInterrupt, EOFError):
        print("\nBye!")
    except ApiError as error:
        raise SystemExit(f"\nThe game cannot go on: {error}")
    except httpx.TransportError as error:
        raise SystemExit(
            f"\nCannot reach the Halma server at {base_url} ({error}).\n"
            "Start it in the halma-api folder with: uv run uvicorn api:app"
        )


def run(http: httpx.Client) -> None:
    seat, bots, size = ask_settings()
    game = start_game(http, seat, bots, size)
    introduce(game, seat)
    try:
        play(game, seat)
    except (Quit, KeyboardInterrupt, EOFError):
        with contextlib.suppress(ApiError):  # the game may already be over
            game.resign(seat)
        raise
    print(f"\n{draw(game.state, seat, set())}\n\n{describe_result(game.state, seat)}")


# Setting up


def ask_settings() -> tuple[int, int, int]:
    """Your seat, how many automated players, and the board size."""
    seat = ask_number("Your seat", [1, 2, 3, 4])
    if seat <= 2:
        bots = ask_number("Automated players", [1, 2, 3])
    else:
        print(f"Seat {seat} needs at least 2 automated players.")
        bots = ask_number("Automated players", [2, 3])
    if bots > 1:
        print("Board size: 16, the only one for more than two players.")
        return seat, bots, 16
    return seat, bots, ask_number("Board size", [8, 10, 16])


def ask_number(question: str, options: list[int]) -> int:
    """Ask until the answer is one of the options. Just Enter takes the first."""
    choices = ", ".join(map(str, options))
    while True:
        answer = input(f"{question} ({choices}) [{options[0]}]: ").strip()
        if not answer:
            return options[0]
        if answer in map(str, options):
            return int(answer)
        print(f"Please enter one of: {choices}")


def start_game(http: httpx.Client, seat: int, bots: int, size: int) -> GameClient:
    """Create a game and fill every seat.

    The server has games for two or four. For three, the seat before yours resigns at once, which
    takes its pieces off the board.
    """
    seats = 2 if bots == 1 else 4
    game = GameClient(http, size, seats)
    for number in range(1, seats + 1):
        game.join("You" if number == seat else f"Seat {number}")
    if bots == 2:
        game.resign((seat - 2) % 4 + 1)
    return game


def introduce(game: GameClient, seat: int) -> None:
    size = game.state["size"]
    print()
    for player in game.state["players"]:
        if player["active"]:
            route = f"{corner(player['home'], size)} to {corner(player['target'], size)}"
            print(f"  {SYMBOLS[player['seat']]}  {player['name']}: {route}")
    print(f"\n{TARGET} marks the camp you have to fill, {TRAIL} where pieces have just been.")
    print(HELP)


# Playing


def play(game: GameClient, seat: int) -> None:
    bots = {number: AutomatedPlayer(number) for number in game.tokens if number != seat}
    trail: set[str] = set()  # squares passed since your last move
    print()
    while game.state["status"] == "playing":
        mover = game.state["to_move"]
        if mover == seat:
            print(f"\n{draw(game.state, seat, trail)}\n")
            move = your_move(game)
            trail = set()
        else:
            choice = bots[mover].choose(game.state, game.legal_moves())
            move = game.move(choice["from"], choice["to"])
        trail |= set(move["path"][:-1])
        name = game.state["players"][mover - 1]["name"]
        print(f"{SYMBOLS[mover]} {name}: {' > '.join(move['path'])}")


def your_move(game: GameClient) -> dict:
    """Ask until you make a legal move. Answers the other commands along the way."""
    while True:
        answer = input(f"Turn {game.state['turn']}, your move (from -> to): ").strip().lower()
        words = answer.split()
        if answer in ("quit", "exit", "q"):
            raise Quit
        if move := MOVE.fullmatch(answer):
            try:
                return game.move(*move.groups())
            except ApiError as error:
                if error.code not in ("illegal_move", "invalid_request"):
                    raise
                print(f"Not possible: {error}")
        elif words and words[0] == "moves" and len(words) <= 2:
            print(list_moves(game.legal_moves(), *words[1:]))
        else:
            print(HELP)


def list_moves(moves: list[dict], start: str | None = None) -> str:
    """One line per piece: the squares it can reach."""
    reach: dict[str, list[str]] = {}
    for move in moves:
        if start in (None, move["from"]):
            reach.setdefault(move["from"], []).append(move["to"])
    lines = [f"  {square} -> {', '.join(ends)}" for square, ends in reach.items()]
    return "\n".join(lines) or f"  No moves from {start}"


def describe_result(state: dict, seat: int) -> str:
    winners, moves = state["result"]["winners"], state["turn"] - 1
    if not winners:
        return f"Nobody can move, so nobody wins ({moves} moves)."
    if seat in winners:
        return f"You win after {moves} moves!"
    winner = state["players"][winners[0] - 1]
    return f"{winner['name']} ({SYMBOLS[winner['seat']]}) wins after {moves} moves."
