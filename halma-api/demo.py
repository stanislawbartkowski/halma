"""Two bots play a game over HTTP, with each move animated in the terminal.

Start the server first (uv run uvicorn api:app), then: uv run demo.py [size] [base URL] [--delay S]
To choose how they play: uv run demo.py --bots rival:hard race:medium
"""

import argparse
import sys
import time

import httpx

from automated_player import AutomatedPlayer

COLOURS = {1: "o", 2: "x"}
TRAIL = "*"

# By board size: a bot with a piece still at home after this many of its own moves loses. Bots are
# nearly always out well before that, so this only ends the rare game where one is boxed in.
HOME_DEADLINE = {8: 30, 10: 60, 16: 100}

# Terminal codes. The animation has a screen of its own, so it leaves nothing in the scrollback.
OPEN_SCREEN, CLOSE_SCREEN = "\033[?1049h", "\033[?1049l"
CLEAR = "\033[H\033[J"
HIGHLIGHT, PLAIN = "\033[7m", "\033[0m"


def symbols(game: dict) -> dict[str, str]:
    """What to draw on each occupied square."""
    return {square: COLOURS[p["seat"]] for p in game["players"] for square in p["pieces"]}


def draw(size: int, cells: dict[str, str]) -> str:
    columns = [chr(ord("a") + c) for c in range(size)]
    rows = [
        f"{row:>2} " + " ".join(cells.get(f"{column}{row}", ".") for column in columns)
        for row in range(size, 0, -1)
    ]
    return "\n".join(rows + ["   " + " ".join(columns)])


def move_frames(game: dict) -> list[str]:
    """The last move as one picture per square of its path, with a trail behind the piece."""
    move, path = game["last_move"], game["last_move"]["path"]
    name = game["players"][move["seat"] - 1]["name"]
    piece = COLOURS[move["seat"]]
    others = symbols(game)
    del others[path[-1]]  # the game already has the piece at the end of its path

    frames = []
    for i, square in enumerate(path):
        cells = others | dict.fromkeys(path[:i], TRAIL) | {square: f"{HIGHLIGHT}{piece}{PLAIN}"}
        caption = f"{move['turn']}. {name} ({piece}): {' > '.join(path[: i + 1])}"
        frames.append(f"{draw(game['size'], cells)}\n\n{caption}")
    return frames


def animate(game: dict, delay: float) -> None:
    for frame in move_frames(game):
        print(CLEAR + frame, flush=True)
        time.sleep(delay)


def play(
    client: httpx.Client,
    size: int,
    delay: float = 0,
    max_turns: int = 2000,
    strategies: tuple[str, str] = ("race:medium", "race:medium"),
) -> dict:
    """Play a whole game. With a delay, show every move as it is made."""
    settings = {"size": size, "home_deadline": HOME_DEADLINE.get(size)}
    game = client.post("/api/games", json=settings).raise_for_status().json()
    url = f"/api/games/{game['id']}"
    bots, tokens = {}, {}
    for name, strategy in zip(("Ann", "Bob"), strategies):
        joined = client.post(f"{url}/players", json={"name": name}).raise_for_status().json()
        bots[joined["seat"]] = AutomatedPlayer(*strategy.split(":"))
        tokens[joined["seat"]] = joined["token"]
        game = joined["game"]

    while game["status"] == "playing" and game["turn"] <= max_turns:
        seat = game["to_move"]
        move = bots[seat].choose(game)
        game = client.post(
            f"{url}/moves",
            json={"turn": game["turn"], "from": move["from"], "to": move["to"]},
            headers={"Authorization": f"Bearer {tokens[seat]}"},
        ).raise_for_status().json()
        if delay:
            animate(game, delay)
    return game


def main() -> None:
    parser = argparse.ArgumentParser(description="Watch two bots play a game over HTTP.")
    parser.add_argument("size", nargs="?", type=int, default=8, help="8, 10 or 16")
    parser.add_argument("base_url", nargs="?", default="http://127.0.0.1:8000")
    parser.add_argument(
        "--delay", type=float, default=0.2, help="seconds per square; 0 shows only the final board"
    )
    parser.add_argument(
        "--bots",
        nargs=2,
        default=("race:medium", "race:medium"),
        metavar="STRATEGY:LEVEL",
        help="how the two play, such as rival:hard",
    )
    args = parser.parse_args()
    delay = max(args.delay, 0) if sys.stdout.isatty() else 0

    if delay:
        print(OPEN_SCREEN, end="")
    try:
        with httpx.Client(base_url=args.base_url) as client:
            final = play(client, args.size, delay, strategies=args.bots)
    finally:
        if delay:
            print(CLOSE_SCREEN, end="", flush=True)
    print(draw(args.size, symbols(final)))
    print(f"\n{final['turn'] - 1} moves, result: {final['result']}")


if __name__ == "__main__":
    main()
