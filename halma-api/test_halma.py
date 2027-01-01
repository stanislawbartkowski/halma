import asyncio

import pytest
from fastapi.testclient import TestClient

import api
from api import app
from halma import Halma, IllegalMove, label, parse


def sq(*names):
    return {parse(name) for name in names}


def place(game, **seats):
    """Replace the position: place(game, s1="a1 b2", s2="h8")."""
    for key, squares in seats.items():
        game.pieces[int(key[1:])] = sq(*squares.split())


def reach(game, seat, origin):
    return {label(s) for s in game.paths_from(seat, parse(origin))}


# Rules


@pytest.mark.parametrize("size,players,count", [(8, 2, 10), (10, 2, 15), (16, 2, 19), (16, 4, 13)])
def test_camps(size, players, count):
    game = Halma(size, players)
    assert [len(p) for p in game.pieces.values()] == [count] * players
    assert len(set().union(*game.pieces.values())) == count * players
    for seat in game.seats:
        assert game.target[game.opposite(seat)] == game.home[seat]


def test_unsupported_settings():
    with pytest.raises(ValueError):
        Halma(8, 4)
    with pytest.raises(ValueError):
        Halma(16, 2, teams=True)


def test_step_goes_one_square_in_any_direction():
    game = Halma(8, first=1)
    place(game, s1="d5", s2="h1")
    assert reach(game, 1, "d5") == {"c4", "c5", "c6", "d4", "d6", "e4", "e5", "e6"}


def test_jumps_chain_over_any_colour_and_capture_nothing():
    game = Halma(8, first=1)
    place(game, s1="a1 a2", s2="b4 d4")
    # a1 over a2 to a3, over b4 to c5, over d4 to e3
    assert game.paths_from(1, parse("a1"))[parse("e3")] == [parse(s) for s in ("a1", "a3", "c5", "e3")]
    game.move(parse("a1"), parse("e3"))
    assert game.pieces == {1: sq("e3", "a2"), 2: sq("b4", "d4")}


def test_no_jump_over_two_pieces_or_after_a_step():
    game = Halma(8, first=1)
    place(game, s1="a1 a2 a3", s2="c1")
    assert "a4" not in reach(game, 1, "a1") and "a5" not in reach(game, 1, "a1")
    assert reach(game, 1, "a1") == {"b1", "b2"}  # b1 is a step, so no jump over c1 from there


def test_piece_cannot_leave_the_target_camp():
    game = Halma(8, first=1)
    place(game, s1="h5 a1", s2="g5 a8")  # h5 is the edge of seat 1's target camp
    assert reach(game, 1, "h5") == {"g6", "h6"}


def test_filling_the_target_camp_wins():
    game = Halma(8, first=1)
    game.pieces[1] = (game.target[1] - sq("h5")) | sq("h4")
    game.pieces[2] = sq("a8")
    game.move(parse("h4"), parse("h5"))
    assert (game.result.winners, game.result.reason) == ([1], "camp_filled")
    with pytest.raises(IllegalMove):
        game.move(parse("a8"), parse("b8"))


def test_target_camp_with_a_rival_piece_is_not_a_win():
    game = Halma(8, first=1)
    game.pieces[1] = (game.target[1] - sq("h8", "h5")) | sq("h4", "a1")
    game.pieces[2] = sq("h8", "a8")
    game.move(parse("h4"), parse("h5"))
    assert game.result is None


def test_team_wins_only_when_both_camps_are_full_and_finished_seat_is_skipped():
    game = Halma(16, 4, teams=True, first=1)
    edge = max(game.target[1], key=lambda s: -s[1])
    below = (edge[0], edge[1] - 1)
    game.pieces[1] = (game.target[1] - {edge}) | {below}
    game.pieces[3] = (game.target[3] - {(3, 0)}) | {(5, 0)}
    game.pieces[2], game.pieces[4] = sq("h8"), sq("j8")

    game.move(below, edge)
    assert game.result is None
    game.move(parse("h8"), parse("h9"))
    game.move(parse("f1"), parse("e1"))
    game.move(parse("j8"), parse("j9"))
    assert game.to_move == 2  # seat 1 is done and has no legal move
    game.move(parse("h9"), parse("h8"))
    game.move(parse("e1"), parse("d1"))
    assert (game.result.winners, game.result.reason) == ([1, 3], "camp_filled")


def test_home_deadline():
    game = Halma(8, home_deadline=1, first=1)
    game.move(parse("a4"), parse("a5"))
    assert (game.result.winners, game.result.reason) == ([2], "home_deadline")


def test_resigning_in_a_four_player_game():
    game = Halma(16, 4, first=1)
    game.resign(1)
    assert game.pieces[1] == set() and game.to_move == 2 and game.result is None
    game.resign(3)
    game.resign(2)
    assert (game.result.winners, game.result.reason) == ([4], "resignation")


def test_resigning_ends_the_game_for_a_team():
    game = Halma(16, 4, teams=True, first=1)
    game.resign(2)
    assert game.result.winners == [1, 3]


# HTTP


@pytest.fixture
def client():
    return TestClient(app)


def start(client, **settings):
    game = client.post("/api/games", json={"size": 8, **settings}).json()
    url = f"/api/games/{game['id']}"
    auth = {}
    for name in ("Ann", "Bob"):
        joined = client.post(f"{url}/players", json={"name": name}).json()
        auth[joined["seat"]] = {"Authorization": f"Bearer {joined['token']}"}
    return url, auth, client.get(url).json()


def test_lobby(client):
    game = client.post("/api/games", json={}).json()
    assert (game["size"], game["status"], game["to_move"]) == (16, "waiting", None)
    url = f"/api/games/{game['id']}"
    joined = client.post(f"{url}/players", json={"name": "Ann"}).json()
    early = client.post(f"{url}/resign", headers={"Authorization": f"Bearer {joined['token']}"})
    assert (early.status_code, early.json()["code"]) == (409, "game_not_started")
    assert client.post(f"{url}/players", json={"name": "Bob"}).json()["game"]["status"] == "playing"
    full = client.post(f"{url}/players", json={"name": "Cid"})
    assert (full.status_code, full.json()["code"]) == (409, "game_full")


def test_moving(client):
    url, auth, game = start(client)
    mover, other = game["to_move"], 3 - game["to_move"]
    move = client.get(f"{url}/legal-moves").json()[0]
    body = {"turn": 1, "from": move["from"], "to": move["to"]}

    def post(payload, headers):
        response = client.post(f"{url}/moves", json=payload, headers=headers)
        return response.status_code, response.json().get("code")

    assert post(body, {}) == (401, "invalid_token")
    assert post(body, {"Authorization": "Bearer nope"}) == (401, "invalid_token")
    assert post(body, auth[other]) == (409, "not_your_turn")
    assert post({**body, "to": body["from"]}, auth[mover]) == (422, "illegal_move")
    assert post({**body, "to": "z9"}, auth[mover]) == (422, "invalid_request")
    assert client.get(f"{url}/moves").json() == []

    assert post(body, auth[mover]) == (201, None)
    assert post(body, auth[mover]) == (409, "stale_turn")  # a retry is not played twice
    assert client.get(url).json()["to_move"] == other
    assert client.get(f"{url}/moves").json() == [{"turn": 1, "seat": mover, **move}]


def test_legal_moves_for_one_piece(client):
    url, _, game = start(client)
    piece = client.get(f"{url}/legal-moves").json()[0]["from"]
    moves = client.get(f"{url}/legal-moves", params={"from": piece}).json()
    assert moves and {m["from"] for m in moves} == {piece}


def test_resign_and_event_stream(client):
    url, auth, _ = start(client)
    assert client.post(f"{url}/resign", headers=auth[1]).json()["result"] == {
        "winners": [2],
        "reason": "resignation",
    }
    assert client.post(f"{url}/resign", headers=auth[2]).json()["code"] == "game_over"
    stream = client.get(f"{url}/events")  # a finished game sends its state and closes
    assert stream.headers["content-type"].startswith("text/event-stream")
    assert stream.text.count("event: game") == 1 and '"status":"finished"' in stream.text


def test_event_stream_during_a_game(client, monkeypatch):
    """Reads the stream from the endpoint, because the test client waits for a response to end."""
    url, _, game = start(client)
    room = api.find_room(game["id"])
    move = client.get(f"{url}/legal-moves").json()[0]
    body = api.NewMove(**{"turn": 1, "from": move["from"], "to": move["to"]})

    async def watch():
        events = (await api.stream_events(room)).body_iterator
        now = await anext(events)
        assert now.startswith("id: ") and '"status":"playing"' in now and '"turn":1' in now

        monkeypatch.setattr(api, "KEEPALIVE_SECONDS", 0.01)
        assert await anext(events) == ": keepalive\n\n"

        monkeypatch.setattr(api, "KEEPALIVE_SECONDS", 60)
        following = asyncio.ensure_future(anext(events))
        await asyncio.sleep(0.01)
        assert not following.done()  # nothing to send until something changes
        await api.play_move(room, game["to_move"], body)
        after = await asyncio.wait_for(following, 5)
        assert '"status":"playing"' in after and '"turn":2' in after
        await events.aclose()

    asyncio.run(watch())


def test_other_errors(client):
    assert client.get("/api/games/missing").json()["code"] == "game_not_found"
    bad = client.post("/api/games", json={"size": 8, "players": 4})
    assert (bad.status_code, bad.json()["code"]) == (422, "invalid_settings")
