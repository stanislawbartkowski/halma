"""The fastest way to the other corner, whatever the others do."""

from typing import NamedTuple

from halma import Halma
from strategies import Path, Strategy
from strategies.tools import ranked, tried


class Settings(NamedTuple):
    ahead: int = 1  # how many of its own moves it plans
    width: int = 1  # how many moves it considers at each step of a plan
    slips: float = 0  # how often it plays any move that comes to mind


class Race(Strategy):
    id = "race"
    title = "Race"
    description = "Takes the fastest way to its corner, whatever the others do."
    levels = {
        "easy": Settings(slips=0.35),
        "medium": Settings(),
        "hard": Settings(ahead=2, width=30),
    }

    def choose(self, game: Halma) -> Path:
        seat = game.to_move
        if self.rng.random() < self.settings.slips:
            return self.rng.choice(game.legal_paths(seat))
        moves = ranked(game, seat)
        if self.settings.ahead > 1:
            candidates = [
                ((self.plan(game, seat, path, left, self.settings.ahead - 1), left, behind), path)
                for left, behind, path in moves[: self.settings.width]
            ]
        else:
            candidates = [((left, behind), path) for left, behind, path in moves]
        best = min(score for score, _ in candidates)
        return self.rng.choice([path for score, path in candidates if score == best])

    def plan(self, game: Halma, seat: int, path: Path, left: int, more: int) -> int:
        """The least work left after this move and some more, if nobody else moved."""
        if more == 0 or left == 0:
            return left
        with tried(game, seat, path):
            following = ranked(game, seat)[: self.settings.width if more > 1 else 1]
            return min(
                (self.plan(game, seat, path, left, more - 1) for left, _, path in following),
                default=left,
            )
