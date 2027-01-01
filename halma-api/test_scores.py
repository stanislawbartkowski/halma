import pytest
from alembic import command
from fastapi.testclient import TestClient

import storage
from api import app
from scores import points, score
from storage import SavedAction


@pytest.fixture
def people(client):
    """Ann, Bob, Cid and Dot, each logged in in a browser of their own."""
    browsers = [TestClient(app) for _ in range(4)]
    for browser, name in zip(browsers, ("Ann", "Bob", "Cid", "Dot")):
        register(browser, name)
    return browsers


def register(browser, name):
    body = {"name": name, "password": "correct horse"}
    assert browser.post("/api/accounts", json=body).status_code == 201


def new_game(browsers, **settings):
    """A game between these browsers, who sit down in this order."""
    game = browsers[0].post("/api/games", json={"size": 8, **settings}).json()
    url = f"/api/games/{game['id']}"
    for browser in browsers:
        assert browser.post(f"{url}/players", json={"name": "x"}).status_code == 201
    return url


def beat(winner, loser):
    url = new_game([winner, loser])
    assert loser.post(f"{url}/resign").status_code == 200
    return url


def table(client):
    rows = client.get("/api/scores").json()
    return [(row["place"], row["name"], row["rating"], row["won"], row["lost"]) for row in rows]


def changes(client, url):
    return [(r["seat"], r["before"], r["after"]) for r in client.get(f"{url}/ratings").json()]


def test_points_between_two_players():
    assert points({1: 1000, 2: 1000}, {1: True, 2: False}) == {1: 16, 2: -16}
    surprise = points({1: 1000, 2: 1400}, {1: True, 2: False})
    expected = points({1: 1000, 2: 1400}, {1: False, 2: True})
    assert surprise[1] == pytest.approx(32 * 10 / 11)
    assert expected[2] == pytest.approx(32 * 1 / 11)


def test_the_winner_takes_points_from_every_loser():
    ratings = {1: 1100, 2: 1000, 3: 900, 4: 1000}
    change = points(ratings, {1: False, 2: True, 3: False, 4: False})
    assert sum(change.values()) == pytest.approx(0)
    assert change[1] < change[4] < change[3] < 0 < change[2]
    assert points(dict.fromkeys(ratings, 1000), {1: True, 2: False, 3: True, 4: False}) == {
        1: 32,
        2: -32,
        3: 32,
        4: -32,
    }


def test_scores_add_up_over_games():
    scores = score([{1: True, 2: False}, {1: True, 2: False}, {3: True, 1: False}])
    assert (scores[1].won, scores[1].lost) == (2, 1)
    assert sum(each.rating for each in scores.values()) == pytest.approx(3000)
    assert scores[3].rating > 1016  # Ann was the stronger one by then
    assert score([]) == {}


def test_the_scores_of_games_between_accounts(client, people):
    ann, bob, cid, dot = people
    assert table(client) == []
    first = beat(ann, bob)
    assert table(client) == [(1, "Ann", 1016, 1, 0), (2, "Bob", 984, 0, 1)]
    second = beat(ann, bob)
    beat(cid, dot)
    assert table(client) == [
        (1, "Ann", 1031, 2, 0),
        (2, "Cid", 1016, 1, 0),
        (3, "Dot", 984, 0, 1),
        (4, "Bob", 969, 0, 2),
    ]
    # What a game changed stays the same when others follow
    assert changes(client, first) == [(1, 1000, 1016), (2, 1000, 984)]
    assert changes(client, second) == [(1, 1016, 1031), (2, 984, 969)]


def test_equal_ratings_share_a_place(client, people):
    ann, bob, cid, dot = people
    beat(dot, ann)
    beat(cid, bob)
    assert [(place, name) for place, name, *_ in table(client)] == [
        (1, "Cid"),
        (1, "Dot"),
        (3, "Ann"),
        (3, "Bob"),
    ]


def test_a_game_that_a_move_ends(client, people):
    url = new_game(people[:2], home_deadline=1)
    mover = client.get(url).json()["to_move"]
    move = client.get(f"{url}/legal-moves").json()[0]
    assert changes(client, url) == []
    body = {"turn": 1, "from": move["from"], "to": move["to"]}
    ended = people[mover - 1].post(f"{url}/moves", json=body).json()
    winner = ["Ann", "Bob"][ended["result"]["winners"][0] - 1]
    assert ended["status"] == "finished" and winner != ["Ann", "Bob"][mover - 1]
    assert table(client)[0] == (1, winner, 1016, 1, 0)


def test_a_game_of_three_counts_when_it_is_over(client, people):
    url = new_game(people[:3], size=16, players=4, empty_seat=2)
    people[0].post(f"{url}/resign")
    assert table(client) == changes(client, url) == []
    people[2].post(f"{url}/resign")
    assert table(client) == [(1, "Bob", 1032, 1, 0), (2, "Ann", 984, 0, 1), (2, "Cid", 984, 0, 1)]
    assert changes(client, url) == [(1, 1000, 984), (3, 1000, 1032), (4, 1000, 984)]


def test_games_with_guests_or_automated_players_do_not_count(client, people):
    ann, bob, *_ = people
    url = new_game([ann, client])  # the client is a guest
    ann.post(f"{url}/resign")
    assert client.get(url).json()["status"] == "finished"

    other = f"/api/games/{ann.post('/api/games', json={'size': 16, 'players': 4}).json()['id']}"
    for browser in (ann, bob):
        browser.post(f"{other}/players", json={"name": "x"})
    for _ in range(2):
        ann.post(f"{other}/players", json={"name": "x", "automated": True})
    assert client.get(other).json()["status"] == "playing"
    for browser in (ann, bob):
        browser.post(f"{other}/resign")

    assert table(client) == changes(client, url) == changes(client, other) == []
    assert client.get("/api/games/missing/ratings").json()["code"] == "game_not_found"


def test_a_game_that_nobody_won_does_not_count(client, people):
    url = new_game(people[:2])
    id = url.rsplit("/", 1)[1]
    app.state.storage.add_action(SavedAction(game_id=id, number=1, seat=1), winners=[])
    assert table(client) == changes(client, url) == []


def test_scores_after_a_restart_and_from_before_results_were_saved():
    with TestClient(app) as client:
        ann, bob = TestClient(app), TestClient(app)
        register(ann, "Ann")
        register(bob, "Bob")
        new_game([ann, bob])  # goes on
        new_game([ann, bob], size=16, home_deadline=1)
        urls = [beat(ann, bob), beat(bob, ann), beat(bob, ann)]
        before = table(client), [changes(client, url) for url in urls]
        assert before[0][0][1] == "Bob"
    with TestClient(app) as client:
        assert (table(client), [changes(client, url) for url in urls]) == before

    database = storage.connect(storage.DATABASE_URL)
    with database.begin() as connection:
        command.downgrade(storage.migrations(connection), "0002")
    database.dispose()
    with TestClient(app) as client:
        assert (table(client), [changes(client, url) for url in urls]) == before
