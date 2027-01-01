import random

import pytest
from fastapi.testclient import TestClient

from api import app
from automated_player import AutomatedPlayer


def position(size, pieces, target):
    return {"size": size, "players": [{"seat": 1, "pieces": pieces, "target": target}]}


def test_takes_the_move_that_gets_closest():
    game = position(8, ["a1"], ["h8"])
    moves = [{"from": "a1", "to": to} for to in ("a2", "c3", "b2")]
    assert AutomatedPlayer(1).choose(game, moves) == moves[1]


def test_ties_go_to_the_piece_furthest_behind():
    game = position(8, ["a1", "d4"], ["g7", "h8"])
    moves = [{"from": "d4", "to": "e5"}, {"from": "a1", "to": "b2"}]  # both save one step
    player = AutomatedPlayer(1)
    assert all(player.choose(game, moves) == moves[1] for _ in range(20))


def test_breaks_other_ties_at_random_but_repeatably_with_a_seed():
    game = position(8, ["a1"], ["h8"])
    moves = [{"from": "a1", "to": to} for to in ("a2", "b1")]  # both still 7 steps away

    def picks(seed):
        player = AutomatedPlayer(1, random.Random(seed))
        return [player.choose(game, moves)["to"] for _ in range(20)]

    assert set(picks(1)) == {"a2", "b1"}
    assert picks(1) == picks(1)


@pytest.mark.parametrize("settings", [{"size": 8}, {"size": 16, "players": 4}])
def test_plays_a_whole_game(settings):
    client = TestClient(app)
    game = client.post("/api/games", json=settings).json()
    url = f"/api/games/{game['id']}"
    players, auth = {}, {}
    while game["status"] == "waiting":
        joined = client.post(f"{url}/players", json={"name": "Bot"}).json()
        seat, game = joined["seat"], joined["game"]
        players[seat] = AutomatedPlayer(seat, random.Random(seat))
        auth[seat] = {"Authorization": f"Bearer {joined['token']}"}

    while game["status"] == "playing" and game["turn"] <= 2000:
        seat = game["to_move"]
        move = players[seat].choose(game, client.get(f"{url}/legal-moves").json())
        body = {"turn": game["turn"], "from": move["from"], "to": move["to"]}
        game = client.post(f"{url}/moves", json=body, headers=auth[seat]).json()
    assert game["result"]["reason"] == "camp_filled"
