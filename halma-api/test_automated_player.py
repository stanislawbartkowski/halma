import random

import pytest

from automated_player import AutomatedPlayer, position


@pytest.mark.parametrize(
    "settings,names",
    [
        ({"size": 8}, ["race:medium", "rival:medium"]),
        ({"size": 16, "players": 4, "empty_seat": 2}, ["race:easy", "race:medium", "race:hard"]),
    ],
)
def test_plays_a_whole_game(client, settings, names):
    game = client.post("/api/games", json=settings).json()
    url = f"/api/games/{game['id']}"
    players, auth = {}, {}
    for name in names:
        joined = client.post(f"{url}/players", json={"name": name}).json()
        seat, game = joined["seat"], joined["game"]
        players[seat] = AutomatedPlayer(*name.split(":"), random.Random(seat))
        auth[seat] = {"Authorization": f"Bearer {joined['token']}"}

    while game["status"] == "playing" and game["turn"] <= 1000:
        seat = game["to_move"]
        body = {"turn": game["turn"], **players[seat].choose(game)}
        played = client.post(f"{url}/moves", json=body, headers=auth[seat])
        assert played.status_code == 201, played.json()
        game = played.json()
    assert game["result"]["reason"] == "camp_filled"


def test_the_position_in_the_json_is_the_one_on_the_server(client):
    settings = {"size": 16, "players": 4, "empty_seat": 2}
    url = f"/api/games/{client.post('/api/games', json=settings).json()['id']}"
    for _ in range(3):
        client.post(f"{url}/players", json={"name": "Someone"})
    halma = position(client.get(url).json())
    assert halma.active == {1, 3, 4} and halma.pieces[2] == set()
    moves = client.get(f"{url}/legal-moves").json()
    assert len(halma.legal_paths(halma.to_move)) == len(moves) > 0
