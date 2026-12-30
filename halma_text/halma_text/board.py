"""Draws the board as text."""

SYMBOLS = {1: "o", 2: "x", 3: "+", 4: "#"}
EMPTY, TARGET, TRAIL = ".", ":", "*"


def draw(state: dict, seat: int, trail: set[str]) -> str:
    """The board as seen from one seat: its empty target squares and the trail are marked."""
    columns = [chr(ord("a") + c) for c in range(state["size"])]
    cells = dict.fromkeys(state["players"][seat - 1]["target"], TARGET)
    cells |= dict.fromkeys(trail, TRAIL)
    for player in state["players"]:
        cells |= dict.fromkeys(player["pieces"], SYMBOLS[player["seat"]])

    letters = "   " + " ".join(columns)
    lines = [letters]
    for row in range(state["size"], 0, -1):
        squares = " ".join(cells.get(f"{column}{row}", EMPTY) for column in columns)
        lines.append(f"{row:>2} {squares} {row}")
    return "\n".join([*lines, letters])


def corner(camp: list[str], size: int) -> str:
    """Where a camp is, such as "top right"."""
    side = "left" if any(square[0] == "a" for square in camp) else "right"
    level = "bottom" if any(square[1:] == "1" for square in camp) else "top"
    return f"{level} {side}"
