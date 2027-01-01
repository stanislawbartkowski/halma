"""Plays through the HTTP API with one of the strategies, for clients that move for a seat themselves.

It works on the JSON the API returns and does no networking itself:

    player = AutomatedPlayer("rival", "hard")
    move = player.choose(game)  # a from and a to, ready to post

`game` is the state from GET /api/games/{id}. The move is for the seat whose turn it is.
"""

import random

from halma import Halma, label, parse
from strategies import create


class AutomatedPlayer:
    def __init__(
        self,
        strategy: str | None = None,
        level: str | None = None,
        rng: random.Random | None = None,
    ):
        self.strategy = create(strategy, level, rng)

    def choose(self, game: dict) -> dict:
        path = self.strategy.choose(position(game))
        return {"from": label(path[0]), "to": label(path[-1])}


def position(game: dict) -> Halma:
    """The position in the JSON of a game, without the moves that led to it."""
    players = game["players"]
    halma = Halma(game["size"], len(players), game["teams"], first=game["to_move"])
    halma.turn = game["turn"]
    halma.pieces = {player["seat"]: set(map(parse, player["pieces"])) for player in players}
    halma.active = {player["seat"] for player in players if player["active"]}
    return halma
