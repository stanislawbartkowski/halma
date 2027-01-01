"""What the strategies share: how far a player still has to go, and trying out moves."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from halma import Halma, Square
from strategies import Path


# The camps and the distances never change, so they are worked out only once


@lru_cache(maxsize=None)
def distance(a: Square, b: Square) -> int:
    """Steps between two squares on an empty board."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


@lru_cache(maxsize=None)
def target_squares(size: int, players: int, seat: int) -> list[Square]:
    """The camp that a seat has to fill, in the order to fill it: from the corner of the board."""
    camp, last = Halma(size, players).target[seat], size - 1
    corner = next(c for c in ((0, 0), (0, last), (last, last), (last, 0)) if c in camp)
    return sorted(camp, key=lambda square: (distance(square, corner), square))


def work_left(game: Halma, seat: int) -> int:
    """Steps needed to bring every outside piece to an empty target square, corner first."""
    return _work_left(frozenset(game.pieces[seat]), game.size, len(game.seats), seat)


@lru_cache(maxsize=100_000)
def _work_left(pieces: frozenset[Square], size: int, players: int, seat: int) -> int:
    target = target_squares(size, players, seat)
    outside = sorted(pieces.difference(target))
    total = 0
    for hole in target:
        if hole not in pieces:
            steps = [distance(square, hole) for square in outside]
            nearest = min(steps)
            total += nearest
            del outside[steps.index(nearest)]
    return total


@contextmanager
def tried(game: Halma, seat: int, path: Path) -> Iterator[None]:
    """The game as if this move had been made. It is taken back at the end."""
    pieces = game.pieces[seat]
    pieces.remove(path[0])
    pieces.add(path[-1])
    try:
        yield
    finally:
        pieces.remove(path[-1])
        pieces.add(path[0])


def ranked(game: Halma, seat: int) -> list[tuple[int, int, Path]]:
    """The moves of a seat, best first: the work left after each, how far behind its piece is, and it.

    Among equally good moves, the piece that is furthest behind comes first. A piece left in its home
    corner can be boxed in by opponents who need that square, and then the game never ends. This
    makes that rare, not impossible: set a home_deadline if every game has to end.
    """
    corner = target_squares(game.size, len(game.seats), seat)[0]
    moves = []
    for path in game.legal_paths(seat):
        with tried(game, seat, path):
            moves.append((work_left(game, seat), -distance(path[0], corner), path))
    return sorted(moves, key=lambda move: move[:2])
