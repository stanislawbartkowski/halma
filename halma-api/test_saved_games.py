import time

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

import api
from accounts import hash_token
import storage
from storage import Base, Storage


def server():
    """A server on the database of this test. Opening a second one is like a restart."""
    return TestClient(api.app)


def new_game(client, people=2, **settings):
    """A game with this many people in it: its address and their tokens."""
    url = f"/api/games/{client.post('/api/games', json=settings).json()['id']}"
    return url, [join(client, url, name=f"Player {n + 1}") for n in range(people)]


def join(client, url, **player):
    token = client.post(f"{url}/players", json=player).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def play(client, url, tokens, moves=1):
    """Make the last legal move of whoever is to move."""
    for _ in range(moves):
        state = client.get(url).json()
        move = client.get(f"{url}/legal-moves").json()[-1]
        body = {"turn": state["turn"], "from": move["from"], "to": move["to"]}
        played = client.post(f"{url}/moves", json=body, headers=tokens[state["to_move"] - 1])
        assert played.status_code == 201, played.json()


def snapshot(client, url):
    return client.get(url).json(), client.get(f"{url}/moves").json()


@pytest.mark.parametrize(
    "settings",
    [
        {"size": 8},
        {"size": 10, "home_deadline": 50},
        {"size": 16, "players": 4, "teams": True},
    ],
)
def test_a_game_goes_on_after_a_restart(settings):
    with server() as client:
        url, tokens = new_game(client, people=settings.get("players", 2), **settings)
        play(client, url, tokens, moves=9)
        before = snapshot(client, url)
    with server() as client:
        assert snapshot(client, url) == before
        play(client, url, tokens, moves=3)  # with the tokens from before
        before = snapshot(client, url)
    with server() as client:
        assert snapshot(client, url) == before


def test_resignations_are_played_again_in_their_place():
    with server() as client:
        url, tokens = new_game(client, people=4, size=16, players=4)
        play(client, url, tokens, moves=5)
        client.post(f"{url}/resign", headers=tokens[1])
        play(client, url, tokens, moves=5)
        before = snapshot(client, url)
    with server() as client:
        assert snapshot(client, url) == before
        client.post(f"{url}/resign", headers=tokens[0])
        ended = client.post(f"{url}/resign", headers=tokens[2]).json()
        assert ended["result"] == {"winners": [4], "reason": "resignation"}
    with server() as client:
        assert client.get(url).json() == ended


def test_a_game_that_missed_its_home_deadline_stays_finished():
    with server() as client:
        url, tokens = new_game(client, size=8, home_deadline=1)
        play(client, url, tokens)
        before = snapshot(client, url)
        assert before[0]["result"]["reason"] == "home_deadline"
    with server() as client:
        assert snapshot(client, url) == before


def test_people_can_join_after_a_restart():
    with server() as client:
        url, tokens = new_game(client, people=1, size=8)
    with server() as client:
        assert client.get(url).json()["status"] == "waiting"
        tokens.append(join(client, url, name="Late"))
        play(client, url, tokens, moves=2)
        assert [p["name"] for p in client.get(url).json()["players"]] == ["Player 1", "Late"]


def test_automated_players_take_up_their_turn_after_a_restart(monkeypatch):
    monkeypatch.setattr(api, "BOT_PAUSE_SECONDS", 60)  # the server stops while they wait
    with server() as client:
        url, tokens = new_game(client, people=1, size=8)
        join(client, url, name="Bot", automated=True)
        if client.get(url).json()["to_move"] == 1:
            play(client, url, tokens)
        turn = client.get(url).json()["turn"]

    monkeypatch.setattr(api, "BOT_PAUSE_SECONDS", 0)
    with server() as client:
        deadline = time.monotonic() + 5
        while (state := client.get(url).json())["to_move"] != 1:
            assert time.monotonic() < deadline
            time.sleep(0.002)
        assert state["turn"] == turn + 1
        assert state["players"][1]["automated"]


def test_a_move_that_cannot_be_saved_is_not_made(client, monkeypatch):
    url, tokens = new_game(client, size=8)
    before = snapshot(client, url)

    def disk_full(*_):
        raise OperationalError("insert", {}, Exception("database or disk is full"))

    with monkeypatch.context() as broken:
        broken.setattr(api.app.state.storage, "add_action", disk_full)
        with pytest.raises(OperationalError):
            play(client, url, tokens)
    assert snapshot(client, url) == before
    play(client, url, tokens)


def test_tokens_are_not_in_the_database(client, tmp_path):
    _, tokens = new_game(client, size=8)
    files = b"".join(file.read_bytes() for file in tmp_path.glob("halma.db*"))
    assert b"Player 1" in files
    for token in tokens:
        assert token["Authorization"].removeprefix("Bearer ").encode() not in files


def test_the_migrations_create_the_tables_that_the_code_uses():
    database = Storage()
    with database.engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    database.close()


def test_games_from_before_accounts_are_kept():
    database = storage.connect(storage.DATABASE_URL)
    with database.begin() as connection:
        command.upgrade(storage.migrations(connection), "0001")
        connection.execute(
            text("INSERT INTO games VALUES ('old', 8, 2, 0, NULL, 1, '2027-01-01 12:00:00')")
        )
        for seat, name, token in ((1, "Ann", "secret"), (2, "Bob", "other")):
            connection.execute(
                text("INSERT INTO seats VALUES ('old', :seat, :name, 0, :hash)"),
                {"seat": seat, "name": name, "hash": hash_token(token)},
            )
        connection.execute(
            text("INSERT INTO actions VALUES ('old', 1, 1, 'a4', 'a5', '2027-01-01 12:01:00')")
        )
    database.dispose()
    with server() as client:
        state = client.get("/api/games/old").json()
        assert (state["turn"], state["to_move"]) == (2, 2)
        token = {"Authorization": "Bearer secret"}
        assert client.get("/api/games/old/seat", headers=token).json() == {"seat": 1}
