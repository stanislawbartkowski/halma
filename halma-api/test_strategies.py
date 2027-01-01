import random
import time

import pytest
from alembic import command
from fastapi.testclient import TestClient

import storage
from api import app
from compare import play
from halma import Halma, parse
from strategies import DEFAULT, STRATEGIES, Strategy, create
from strategies.tools import ranked, work_left

ALL = [(strategy.id, level) for strategy in STRATEGIES.values() for level in strategy.levels]


@pytest.fixture(autouse=True)
def no_pause(monkeypatch):
    monkeypatch.setattr("api.BOT_PAUSE_SECONDS", 0)


@pytest.fixture
def add_strategy():
    """Adds strategies for one test, as a file in the folder would do it for good."""
    before = dict(STRATEGIES)

    def add(choose, id="mine"):
        names = {"id": id, "title": "Mine", "description": "A test.", "levels": {"medium": None}}
        return type("Mine", (Strategy,), {**names, "choose": choose})

    yield add
    STRATEGIES.clear()
    STRATEGIES.update(before)


def position(size=8, to_move=1, **pieces):
    game = Halma(size, first=to_move)
    for seat, squares in pieces.items():
        game.pieces[int(seat[-1])] = {parse(square) for square in squares.split()}
    return game


def middle_of_a_game(size, players, moves=40):
    """A position after some random moves."""
    rng = random.Random(size + players)
    game = Halma(size, players, first=1)
    for _ in range(moves):
        path = rng.choice(game.legal_paths(game.to_move))
        game.move(path[0], path[-1])
    return game


def new_game(client, **settings):
    return f"/api/games/{client.post('/api/games', json={'size': 8, **settings}).json()['id']}"


def join(client, url, **player):
    return client.post(f"{url}/players", json={"name": "Someone", **player})


def how_they_play(client, url):
    return [(p["strategy"], p["level"]) for p in client.get(url).json()["players"]]


# The strategies


@pytest.mark.parametrize("name,level", ALL)
@pytest.mark.parametrize("size,players", [(8, 2), (10, 2), (16, 4)])
def test_every_level_finds_a_legal_move_and_repeats_it_with_the_same_seed(name, level, size, players):
    game = middle_of_a_game(size, players)
    before = {seat: set(squares) for seat, squares in game.pieces.items()}
    path = create(name, level, random.Random(1)).choose(game)
    assert path in game.legal_paths(game.to_move)
    assert game.pieces == before
    assert path == create(name, level, random.Random(1)).choose(game)


@pytest.mark.parametrize("name,level", [each for each in ALL if each[1] != "easy"])
def test_wins_when_it_can(name, level):
    game = position(seat1="d8 f8 g8 h8 f7 g7 h7 g6 h6 h5", seat2="a1 a2 a3 a4 b1 b2 b3 c1 c2 e1")
    path = create(name, level).choose(game)
    assert path == [parse("d8"), parse("e8")]


def test_race_takes_the_move_that_gets_closest_with_the_piece_furthest_behind():
    game = middle_of_a_game(8, 2)
    moves = ranked(game, game.to_move)
    left, behind, _ = moves[0]
    assert left < work_left(game, game.to_move)
    assert all((left, behind) <= (other, distance) for other, distance, _ in moves)
    best = [path for *score, path in moves if score == [left, behind]]
    assert create("race", "medium").choose(game) in best


def test_rival_leaves_home_even_if_that_loses():
    """Otherwise it could prevent the loss for good by staying, and the game would never end."""
    others = "e8 f8 g8 h8 f7 g7 h7 g6 h6 g4"  # all in, except for the piece that waits for h5
    game = position(to_move=2, seat1=others, seat2="h5 a1 a2 a3 a4 b1 b2 b3 c1 c2")
    for level in ("medium", "hard"):
        assert create("rival", level).choose(game)[0] == parse("h5")


@pytest.mark.parametrize(
    "better,worse",
    [
        ("race:medium", "race:easy"),
        ("rival:medium", "rival:easy"),
        ("rival:medium", "race:medium"),
    ],
)
def test_better_players_win_more(better, worse):
    winners = [play([better, worse], 8, number, 1000)[0] for number in range(10)]
    assert winners.count(better) >= 7, winners


def test_unknown_strategies_and_levels():
    assert (create().id, create().level) == (DEFAULT, "medium")
    assert create("rival").level == "medium"
    with pytest.raises(ValueError, match="No strategy chess. There are: race, rival"):
        create("chess")
    with pytest.raises(ValueError, match="Race has no level expert. There are: easy, medium, hard"):
        create("race", "expert")


# In games on the server


def test_the_list_of_strategies(client, add_strategy):
    add_strategy(lambda *_: None, id="another")
    listed = client.get("/api/strategies").json()
    assert [each["id"] for each in listed] == ["race", "another", "rival"]  # the default first
    assert listed[0]["levels"] == ["easy", "medium", "hard"]
    assert listed[0]["default_level"] == "medium"
    assert all(each["title"] and each["description"] for each in listed)


def test_choosing_a_strategy(client):
    url = new_game(client, size=16, players=4)
    join(client, url, automated=True, strategy="rival", level="hard")
    join(client, url, automated=True, strategy="rival")
    join(client, url, automated=True)
    join(client, url)
    assert how_they_play(client, url) == [
        ("rival", "hard"),
        ("rival", "medium"),
        ("race", "medium"),
        (None, None),
    ]


@pytest.mark.parametrize(
    "player",
    [
        {"automated": True, "strategy": "chess"},
        {"automated": True, "level": "expert"},
        {"strategy": "race"},  # a person
        {"level": "easy"},
    ],
)
def test_strategies_that_cannot_be_chosen(client, player):
    url = new_game(client)
    refused = join(client, url, **player)
    assert (refused.status_code, refused.json()["code"]) == (422, "invalid_settings")
    assert client.get(url).json()["players"][0]["name"] is None


def test_a_strategy_after_a_restart_and_from_before_it_could_be_chosen(add_strategy):
    add_strategy(lambda self, game: game.legal_paths(game.to_move)[0])
    with TestClient(app) as client:
        url = new_game(client, size=16, players=4)
        join(client, url, automated=True, strategy="rival", level="easy")
        join(client, url, automated=True, strategy="mine")
        join(client, url)
    with TestClient(app) as client:
        assert how_they_play(client, url)[:2] == [("rival", "easy"), ("mine", "medium")]
    del STRATEGIES["mine"]  # the file is gone: the game goes on with the default
    with TestClient(app) as client:
        assert how_they_play(client, url)[:2] == [("rival", "easy"), ("race", "medium")]

    database = storage.connect(storage.DATABASE_URL)
    with database.begin() as connection:
        command.downgrade(storage.migrations(connection), "0003")
    database.dispose()
    with TestClient(app) as client:
        assert how_they_play(client, url)[:2] == [("race", "medium"), ("race", "medium")]


def wait_for_your_turn(client, url):
    deadline = time.monotonic() + 5
    while (state := client.get(url).json())["to_move"] != 1:
        assert time.monotonic() < deadline, state
        time.sleep(0.002)
    return state


def broken(self, game):
    raise RuntimeError("no idea")


def cheating(self, game):
    return [parse("a1"), parse("h8")]


@pytest.mark.parametrize("choose", [broken, cheating])
def test_a_strategy_that_fails_does_not_stop_the_game(client, add_strategy, caplog, choose):
    add_strategy(choose)
    url = new_game(client)
    token = join(client, url).json()["token"]
    join(client, url, automated=True, strategy="mine")
    for _ in range(2):
        state = wait_for_your_turn(client, url)
        move = client.get(f"{url}/legal-moves").json()[0]
        body = {"turn": state["turn"], "from": move["from"], "to": move["to"]}
        headers = {"Authorization": f"Bearer {token}"}
        assert client.post(f"{url}/moves", json=body, headers=headers).status_code == 201
    wait_for_your_turn(client, url)
    assert "The strategy mine (medium) failed in game" in caplog.text


def test_resigning_while_a_strategy_thinks(client, add_strategy):
    def slow(self, game):
        time.sleep(0.2)
        return game.legal_paths(game.to_move)[0]

    add_strategy(slow)
    url = new_game(client, size=16, players=4)
    token = join(client, url).json()["token"]
    for _ in range(3):
        join(client, url, automated=True, strategy="mine")
    before = time.monotonic()
    ended = client.post(f"{url}/resign", headers={"Authorization": f"Bearer {token}"}).json()
    assert time.monotonic() - before < 0.15  # the server did not wait for the strategy
    time.sleep(0.3)
    assert client.get(url).json()["turn"] == ended["turn"]
