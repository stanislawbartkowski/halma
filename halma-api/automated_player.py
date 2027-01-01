"""A simple computer player for Halma.

It works on the JSON the API returns and does no networking itself:

    player = AutomatedPlayer(seat=1)
    move = player.choose(game, legal_moves)  # one of legal_moves, ready to post

`game` is the state from GET /api/games/{id} and `legal_moves` the list from
GET /api/games/{id}/legal-moves.
"""

import random


class AutomatedPlayer:
    """Plays one seat by always taking the move that leaves its pieces the least distance to go.

    Among equally good moves it takes the piece that is furthest behind. A piece left in its home
    corner can be boxed in by opponents who need that square, and then the game never ends. The
    tie-break makes this rare, not impossible: set a home_deadline if every game has to end.

    It looks one move ahead and ignores what the opponents might do.
    """

    def __init__(self, seat: int, rng: random.Random | None = None):
        self.seat = seat
        self.rng = rng or random.Random()  # pass a seeded one for repeatable games

    def choose(self, game: dict, legal_moves: list[dict]) -> dict:
        """Pick the best of the legal moves, breaking any remaining ties at random."""
        me = game["players"][self.seat - 1]
        pieces, target = set(me["pieces"]), set(me["target"])
        corner = _target_corner(target, game["size"])

        def score(move: dict) -> tuple[int, int, float]:
            after = pieces - {move["from"]} | {move["to"]}
            behind = _distance(move["from"], corner)
            return _work_left(after, target, corner), -behind, self.rng.random()

        return min(legal_moves, key=score)


def _distance(a: str, b: str) -> int:
    """Steps between two squares on an empty board."""
    return max(abs(ord(a[0]) - ord(b[0])), abs(int(a[1:]) - int(b[1:])))


def _target_corner(target: set[str], size: int) -> str:
    """The corner of the board that the target camp fills."""
    last = chr(ord("a") + size - 1)
    return next(c for c in ("a1", f"a{size}", f"{last}{size}", f"{last}1") if c in target)


def _work_left(pieces: set[str], target: set[str], corner: str) -> int:
    """Steps needed to bring every outside piece to an empty target square, corner first."""
    outside = pieces - target
    total = 0
    for hole in sorted(target - pieces, key=lambda s: (_distance(s, corner), s)):
        nearest = min(outside, key=lambda s: (_distance(s, hole), s))
        outside.remove(nearest)
        total += _distance(nearest, hole)
    return total
