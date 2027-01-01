"""Keeps an eye on the others: a move is good if it helps more than what they can make of it."""

from typing import NamedTuple

from halma import Halma
from strategies import Path, Strategy
from strategies.tools import ranked, tried, work_left


class Settings(NamedTuple):
    width: int  # how many of its moves it considers
    rounds: int = 1  # how many times it thinks around the table
    follow: int = 6  # how many of its next moves it considers, if it thinks on after them
    slips: float = 0  # how often it plays any move that comes to mind


class Rival(Strategy):
    id = "rival"
    title = "Rival"
    description = "Also looks at how the others will reply, and gets in their way."
    levels = {
        "easy": Settings(width=4, slips=0.25),
        "medium": Settings(width=6),
        "hard": Settings(width=12, rounds=2),
    }

    def choose(self, game: Halma) -> Path:
        seat = game.to_move
        if self.rng.random() < self.settings.slips:
            return self.rng.choice(game.legal_paths(seat))
        moves = ranked(game, seat)
        # It never waits when it can get closer. Staying at home would prevent a loss for good, and
        # two rivals could wait for each other, so that the game never ends.
        now = work_left(game, seat)
        moves = [move for move in moves if move[0] < now] or moves
        candidates = [
            ((-self.outlook(game, seat, path, self.settings.rounds), left, behind), path)
            for left, behind, path in moves[: self.settings.width]
        ]
        best = min(score for score, _ in candidates)
        return self.rng.choice([path for score, path in candidates if score == best])

    def outlook(self, game: Halma, seat: int, path: Path, rounds: int) -> float:
        """How far ahead it is after this move, the replies, and its own next move."""
        with tried(game, seat, path):
            if work_left(game, seat) == 0:
                return 1000 * rounds  # a win, and the sooner the better
            others = [s for s in self.after(game, seat) if s not in game.side(seat)]
            return self.reply(game, seat, others, rounds)

    def reply(self, game: Halma, seat: int, others: list[int], rounds: int) -> float:
        if others:
            moves = ranked(game, others[0])
            if not moves:
                return self.reply(game, seat, others[1:], rounds)
            left, _, path = moves[0]
            if left == 0:
                return -1000 * rounds
            with tried(game, others[0], path):
                return self.reply(game, seat, others[1:], rounds)
        rivals = [work_left(game, s) for s in game.active if s not in game.side(seat)]
        following = ranked(game, seat)[: self.settings.follow]
        if not following:
            return min(rivals) - work_left(game, seat)
        if rounds > 1:
            return max(self.outlook(game, seat, path, rounds - 1) for _, _, path in following)
        return min(rivals) - following[0][0]

    @staticmethod
    def after(game: Halma, seat: int) -> list[int]:
        """The others, in the order in which they move next."""
        start = game.seats.index(seat) + 1
        return [s for s in game.seats[start:] + game.seats[:start] if s in game.active and s != seat]
