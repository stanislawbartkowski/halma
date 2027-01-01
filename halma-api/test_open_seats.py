import pytest
from fastapi.testclient import TestClient

from api import app


def new_game(client, **settings):
    return f"/api/games/{client.post('/api/games', json={'size': 8, **settings}).json()['id']}"


def three_players(client, empty_seat=3):
    return new_game(client, size=16, players=4, empty_seat=empty_seat)


def join(client, url, **player):
    return client.post(f"{url}/players", json={"name": "Guest", **player})


def auth(joined):
    return {"Authorization": f"Bearer {joined.json()['token']}"}


def names(client, url):
    return [player["name"] for player in client.get(url).json()["players"]]


def refusal(answer):
    return answer.status_code, answer.json()["code"]


def test_choosing_a_seat(client):
    url = new_game(client, size=16, players=4)
    assert join(client, url, name="Cid", seat=3).json()["seat"] == 3
    assert refusal(join(client, url, seat=3)) == (409, "seat_taken")
    assert join(client, url, name="Ann").json()["seat"] == 1
    assert join(client, url, name="Dot", seat=4).json()["seat"] == 4
    assert names(client, url) == ["Ann", None, "Cid", "Dot"]
    assert client.get(url).json()["status"] == "waiting"

    last = join(client, url, name="Bob")
    assert last.json()["seat"] == 2
    assert last.json()["game"]["status"] == "playing"
    assert client.get(f"{url}/seat", headers=auth(last)).json() == {"seat": 2}
    assert refusal(join(client, url, seat=1)) == (409, "game_full")


def test_a_seat_that_the_game_does_not_have(client):
    url = new_game(client)
    for seat in (0, 3, 5):
        assert refusal(join(client, url, seat=seat)) == (422, "invalid_request")


def test_giving_a_seat_back(client):
    url = new_game(client)
    ann, bob = join(client, url, name="Ann", seat=2), join(client, url, name="Bob")
    assert refusal(client.delete(f"{url}/seat", headers=auth(ann))) == (409, "game_started")

    url = new_game(client)
    ann = join(client, url, name="Ann", seat=2)
    assert refusal(client.delete(f"{url}/seat")) == (401, "invalid_token")
    left = client.delete(f"{url}/seat", headers=auth(ann))
    assert left.status_code == 200
    assert left.json() == client.get(url).json()
    assert names(client, url) == [None, None]
    assert client.get(f"{url}/seat", headers=auth(ann)).json() == {"seat": None}
    assert refusal(client.delete(f"{url}/seat", headers=auth(ann))) == (401, "invalid_token")
    assert join(client, url, seat=2).status_code == 201


def test_a_seat_of_an_account_that_was_given_back(client):
    client.post("/api/accounts", json={"name": "Ann", "password": "correct horse"})
    url = new_game(client)
    join(client, url)
    assert len(client.get("/api/games").json()["games"]) == 1
    client.delete(f"{url}/seat")
    assert client.get("/api/games").json()["games"] == []
    assert join(client, url, seat=2).json()["seat"] == 2  # so the account is free to take another


@pytest.mark.parametrize("empty", [1, 2, 3, 4])
def test_a_game_of_three(client, empty):
    url = three_players(client, empty)
    others = [seat for seat in (1, 2, 3, 4) if seat != empty]
    for seat in others:
        assert client.get(url).json()["status"] == "waiting"
        assert join(client, url).json()["seat"] == seat

    game = client.get(url).json()
    assert (game["status"], game["turn"]) == ("playing", 1)
    assert game["to_move"] in others
    corner = game["players"][empty - 1]
    assert (corner["name"], corner["active"], corner["pieces"]) == ("Empty corner", False, [])
    assert all(len(game["players"][seat - 1]["pieces"]) == 13 for seat in others)
    assert client.get(f"{url}/replay").json()["steps"] == [
        {"seat": empty, "path": None, "cleared": [empty]}
    ]


def test_who_moves_first_in_a_game_of_three_is_fair(client):
    first = [client.get(three_players(client)).json() for _ in range(3)]
    assert all(game["to_move"] is None for game in first)  # not before everyone is there
    movers = []
    for _ in range(60):
        url = three_players(client)
        for _ in range(3):
            join(client, url)
        movers.append(client.get(url).json()["to_move"])
    assert set(movers) == {1, 2, 4}
    assert max(map(movers.count, movers)) < 40


@pytest.mark.parametrize(
    "settings", [{"empty_seat": 1}, {"size": 16, "players": 4, "teams": True, "empty_seat": 1}]
)
def test_no_empty_seat_with_two_players_or_teams(client, settings):
    answer = client.post("/api/games", json={"size": 8, **settings})
    assert refusal(answer) == (422, "invalid_settings")


def test_automated_players_around_an_open_seat(client):
    url = three_players(client)
    assert join(client, url, automated=True, seat=1).status_code == 201
    assert join(client, url, automated=True, seat=4).status_code == 201
    # The empty corner does not count as a person
    assert refusal(join(client, url, automated=True)) == (409, "person_needed")
    assert join(client, url).json()["seat"] == 2
    assert client.get(url).json()["status"] == "playing"


def test_open_seats_after_a_restart():
    with TestClient(app) as client:
        url = three_players(client)
        ann, bob = join(client, url, name="Ann", seat=4), join(client, url, name="Bob", seat=1)
        client.delete(f"{url}/seat", headers=auth(bob))
        before = client.get(url).json()
    with TestClient(app) as client:
        assert client.get(url).json() == before
        assert names(client, url) == [None, None, "Empty corner", "Ann"]
        assert client.get(f"{url}/seat", headers=auth(ann)).json() == {"seat": 4}
        join(client, url), join(client, url)
        assert client.get(url).json()["status"] == "playing"


def test_a_seat_that_cannot_be_saved_as_given_back_stays_taken(client, monkeypatch):
    url = new_game(client)
    ann = join(client, url, name="Ann")

    def fail(*_):
        raise OSError("disk full")

    monkeypatch.setattr(app.state.storage, "remove_seat", fail)
    with pytest.raises(OSError):
        client.delete(f"{url}/seat", headers=auth(ann))
    assert names(client, url) == ["Ann", None]
