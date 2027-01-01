import time

import pytest
from fastapi.testclient import TestClient

import api
from automated_player import AutomatedPlayer


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api, "BOT_PAUSE_SECONDS", 0)
    with TestClient(api.app) as client:  # one event loop for the whole test, so that bots can play
        yield client


def join(client, url, **player):
    joined = client.post(f"{url}/players", json={"name": "Someone", **player}).json()
    return {"Authorization": f"Bearer {joined['token']}"}


def new_game(client, **settings):
    return f"/api/games/{client.post('/api/games', json=settings).json()['id']}"


def wait_for(client, url, condition):
    """The state of the game once the automated players have done their part."""
    deadline = time.monotonic() + 5
    while not condition(state := client.get(url).json()):
        assert time.monotonic() < deadline, state
        time.sleep(0.002)
    return state


def test_plays_a_whole_game_against_a_person(client):
    url = new_game(client, size=8, home_deadline=30)  # the deadline makes sure that the game ends
    join(client, url, automated=True)
    token = join(client, url)
    you = AutomatedPlayer(2)
    while True:
        state = wait_for(client, url, lambda s: s["to_move"] == 2 or s["status"] == "finished")
        if state["status"] == "finished":
            break
        move = you.choose(state, client.get(f"{url}/legal-moves").json())
        body = {"turn": state["turn"], "from": move["from"], "to": move["to"]}
        assert client.post(f"{url}/moves", json=body, headers=token).status_code == 201
    assert [p["automated"] for p in state["players"]] == [True, False]
    assert {m["seat"] for m in client.get(f"{url}/moves").json()} == {1, 2}


def test_nobody_else_can_play_an_automated_seat(client):
    url = new_game(client, size=8)
    joined = client.post(f"{url}/players", json={"name": "Bot", "automated": True}).json()
    assert joined["token"] is None
    join(client, url)
    for given in ("", "None", "null"):
        refused = client.post(f"{url}/resign", headers={"Authorization": f"Bearer {given}"})
        assert refused.json()["code"] == "invalid_token"


def test_a_game_needs_a_person(client):
    url = new_game(client, size=8)
    join(client, url, automated=True)
    refused = client.post(f"{url}/players", json={"name": "Bot", "automated": True})
    assert (refused.status_code, refused.json()["code"]) == (409, "person_needed")
    join(client, url)
    assert client.get(url).json()["status"] == "playing"


def test_automated_players_go_on_after_an_empty_seat_and_stop_without_people(client):
    url = new_game(client, size=16, players=4)
    you = join(client, url)
    join(client, url, automated=True)
    join(client, url, automated=True)
    empty = join(client, url)
    assert client.post(f"{url}/resign", headers=empty).status_code == 200

    for _ in range(3):
        state = wait_for(client, url, lambda s: s["to_move"] == 1)
        move = client.get(f"{url}/legal-moves").json()[0]
        body = {"turn": state["turn"], "from": move["from"], "to": move["to"]}
        assert client.post(f"{url}/moves", json=body, headers=you).status_code == 201
    wait_for(client, url, lambda s: s["to_move"] == 1)
    assert {m["seat"] for m in client.get(f"{url}/moves").json()} == {1, 2, 3}

    turn = client.post(f"{url}/resign", headers=you).json()["turn"]
    time.sleep(0.1)
    assert client.get(url).json()["turn"] == turn
