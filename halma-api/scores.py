"""Ratings, as in chess (Elo): beating a stronger player is worth more than beating a weaker one.

Only the results of games are saved. The ratings are worked out from them every time.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

START = 1000
MOST_POINTS = 32  # that one player can take from another in a game

Result = dict[int, bool]  # the players of a game, and whether they won


@dataclass
class Score:
    rating: float = START
    won: int = 0
    lost: int = 0


def score(results: Iterable[Result]) -> dict[int, Score]:
    """The score of every player after these games, which are in the order in which they ended."""
    scores = defaultdict(Score)
    for result in results:
        changes = points({player: scores[player].rating for player in result}, result)
        for player, won in result.items():
            scores[player].rating += changes[player]
            scores[player].won += won
            scores[player].lost += not won
    return dict(scores)


def points(ratings: dict[int, float], result: Result) -> dict[int, float]:
    """What each player gains or loses. Every winner takes points from every loser."""
    changes = dict.fromkeys(result, 0.0)
    for winner in (player for player, won in result.items() if won):
        for loser in (player for player, won in result.items() if not won):
            expected = 1 / (1 + 10 ** ((ratings[loser] - ratings[winner]) / 400))
            changes[winner] += MOST_POINTS * (1 - expected)
            changes[loser] -= MOST_POINTS * (1 - expected)
    return changes
