from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api import app

PASSWORD = "correct horse"


def register(client, name):
    assert client.post("/api/accounts", json={"name": name, "password": PASSWORD}).status_code == 201


def new_game(client, **settings):
    settings = {"size": 8, **settings}
    return f"/api/games/{client.post('/api/games', json=settings).json()['id']}"


def join(client, url, **player):
    """Take a seat. Returns the headers for playing it."""
    token = client.post(f"{url}/players", json={"name": "Guest", **player}).json()["token"]
    return {"Authorization": f"Bearer {token}"} if token else {}


def play(client, url, seats, moves=1):
    """Make the last legal move of whoever is to move."""
    for _ in range(moves):
        state = client.get(url).json()
        move = client.get(f"{url}/legal-moves").json()[-1]
        body = {"turn": state["turn"], "from": move["from"], "to": move["to"]}
        played = client.post(f"{url}/moves", json=body, headers=seats[state["to_move"] - 1])
        assert played.status_code == 201, played.json()


def ids(listed):
    return [f"/api/games/{entry['game']['id']}" for entry in listed["games"]]


def positions(replay):
    """Where the pieces of every seat are at the start and after every step."""
    pieces = {player["seat"]: set(player["home"]) for player in replay["game"]["players"]}
    yield pieces
    for step in replay["steps"]:
        if step["path"]:
            pieces = {**pieces, step["seat"]: pieces[step["seat"]] - {step["path"][0]} | {step["path"][-1]}}
        pieces = {seat: set() if seat in step["cleared"] else where for seat, where in pieces.items()}
        yield pieces


def test_your_games_are_the_ones_of_your_account_last_played_first(client):
    refused = client.get("/api/games")
    assert (refused.status_code, refused.json()["code"]) == (401, "login_needed")

    someone = TestClient(app)
    register(someone, "Bob")
    join(someone, new_game(someone))

    register(client, "Ann")
    assert client.get("/api/games").json() == {"games": [], "more": False}
    first, second = new_game(client), new_game(client, size=10)
    guest = join(TestClient(app), first)
    join(client, first)
    join(client, second)
    assert ids(client.get("/api/games").json()) == [second, first]

    play(client, first, [guest, {}])
    listed = client.get("/api/games").json()
    assert ids(listed) == [first, second]
    assert [entry["seat"] for entry in listed["games"]] == [2, 1]
    assert listed["games"][0]["game"] == client.get(first).json()
    played_at = datetime.fromisoformat(listed["games"][0]["played_at"])
    assert timedelta(0) <= datetime.now(timezone.utc) - played_at < timedelta(minutes=1)


def test_the_list_comes_in_pages(client, monkeypatch):
    monkeypatch.setattr("api.GAMES_PER_PAGE", 2)
    register(client, "Ann")
    games = [new_game(client) for _ in range(5)]
    for url in games:
        join(client, url)
    pages = [client.get("/api/games", params={"offset": offset}).json() for offset in (0, 2, 4)]
    assert [ids(page) for page in pages] == [games[:2:-1], games[2:0:-1], games[:1]]
    assert [page["more"] for page in pages] == [True, True, False]


def test_the_list_after_a_restart():
    with TestClient(app) as client:
        register(client, "Ann")
        url = new_game(client)
        seats = [join(client, url), join(TestClient(app), url)]
        play(client, url, seats, moves=4)
        before, cookies = client.get("/api/games").json(), client.cookies
    with TestClient(app, cookies=cookies) as client:
        assert client.get("/api/games").json() == before


@pytest.mark.parametrize(
    "settings,resign",
    [
        ({"size": 8}, {}),
        ({"size": 16, "players": 4}, {0: 3, 6: 1}),  # an empty corner, and someone who leaves later
        ({"size": 8, "home_deadline": 2}, {}),
    ],
)
def test_a_replay_shows_every_position_of_the_game(client, settings, resign):
    url = new_game(client, **settings)
    seats = [join(client, url) for _ in range(settings.get("players", 2))]
    seen = []

    def look():
        seen.append({p["seat"]: set(p["pieces"]) for p in client.get(url).json()["players"]})

    look()
    for turn in range(12):
        if turn in resign:
            client.post(f"{url}/resign", headers=seats[resign[turn] - 1])
            look()
        if client.get(url).json()["status"] == "finished":
            break
        play(client, url, seats)
        look()

    replay = client.get(f"{url}/replay").json()
    assert list(positions(replay)) == seen
    assert replay["game"] == client.get(url).json()
    made = [(m["seat"], m["path"]) for m in client.get(f"{url}/moves").json()]
    assert [(s["seat"], s["path"]) for s in replay["steps"] if s["path"]] == made
    assert [s["cleared"] for s in replay["steps"] if not s["path"]] == [[s] for s in resign.values()]


def test_a_game_without_moves_has_an_empty_replay(client):
    url = new_game(client)
    assert client.get(f"{url}/replay").json()["steps"] == []
    assert client.get("/api/games/missing/replay").json()["code"] == "game_not_found"
