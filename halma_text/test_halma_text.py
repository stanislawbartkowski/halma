import random

import pytest
from fastapi.testclient import TestClient

from api import app, rooms
from automated_player import AutomatedPlayer
from halma_text import cli
from halma_text.board import draw


@pytest.fixture
def http(monkeypatch, tmp_path):
    monkeypatch.setattr("storage.DATABASE_URL", f"sqlite:///{tmp_path / 'halma.db'}")
    with TestClient(app) as client:
        yield client


@pytest.fixture
def type_in(monkeypatch):
    """Answer the questions with these lines, then with end of input."""

    def answers(*lines):
        left = iter(lines)

        def answer(prompt):
            try:
                return next(left)
            except StopIteration:
                raise EOFError

        monkeypatch.setattr("builtins.input", answer)

    return answers


@pytest.mark.parametrize(
    "lines,settings",
    [
        (["", "", ""], (1, 1, 8)),
        (["2", "1", "10"], (2, 1, 10)),
        (["1", "3"], (1, 3, 16)),  # no question about the size: only 16 is possible
        (["4", "1", "2"], (4, 2, 16)),  # seat 4 does not exist with one automated player
        (["9", "you", "1", "1", "12", "16"], (1, 1, 16)),
    ],
)
def test_settings(type_in, lines, settings):
    type_in(*lines)
    assert cli.ask_settings() == settings


@pytest.mark.parametrize(
    "lines,chosen",
    [
        (["", ""], ("race", "medium")),
        (["rival", "hard"], ("rival", "hard")),
        (["chess", "Rival", "expert", "easy"], ("rival", "easy")),
    ],
)
def test_choosing_a_strategy(type_in, lines, chosen):
    type_in(*lines)
    assert cli.ask_strategy() == chosen


@pytest.mark.parametrize(
    "seat,bots", [(1, 1), (2, 1)] + [(seat, bots) for seat in (1, 2, 3, 4) for bots in (2, 3)]
)
def test_every_seat_is_filled(http, seat, bots):
    state = cli.start_game(http, seat, bots, 16).state
    playing = [p for p in state["players"] if p["active"]]
    assert state["status"] == "playing"
    assert len(playing) == bots + 1
    assert [p["seat"] for p in playing if p["name"] == "You"] == [seat]
    assert all(p["pieces"] == [] for p in state["players"] if not p["active"])


def test_board():
    players = [
        {"seat": 1, "pieces": ["a1", "c3"], "target": ["c3", "b3"]},
        {"seat": 2, "pieces": ["c1"], "target": ["a1"]},
    ]
    assert draw({"size": 3, "players": players}, 1, {"a2", "c3"}).splitlines() == [
        "   a b c",
        " 3 . : o 3",
        " 2 * . . 2",
        " 1 o . x 1",
        "   a b c",
    ]


@pytest.mark.parametrize("text", ["a4 -> a5", "a4->a5", "A4 a5", "  a4 > a5 ", "a4-a5"])
def test_ways_to_write_a_move(http, type_in, text):
    game = cli.start_game(http, 1, 1, 8)
    if game.state["to_move"] == 2:
        game.move("h5", "h4")
    type_in(text)
    assert cli.your_move(game)["path"] == ["a4", "a5"]


def test_mistakes_and_commands_do_not_use_up_your_turn(http, type_in, capsys):
    mistakes = ["a4 -> h8", "a4 -> z9", "a4 -> a17", "hello"]
    type_in("1", "1", "8", "", "", *mistakes, "moves a4", "moves", "quit")
    with pytest.raises(cli.Quit):
        cli.run(http)
    output = capsys.readouterr().out
    assert "Not possible: a4 cannot reach h8" in output
    assert "a4 -> a5, b4, b5" in output

    halma = list(rooms.values())[-1].halma
    assert 1 not in [move.seat for move in halma.history]
    assert (halma.result.winners, halma.result.reason) == ([2], "resignation")


def test_losing_the_game_on_the_server_is_not_reported_as_a_bad_move(http, type_in):
    game = cli.start_game(http, 1, 1, 8)
    game.url = "/api/games/missing"
    type_in("a4 -> a5")
    with pytest.raises(cli.ApiError, match="No game"):
        cli.your_move(game)


@pytest.mark.parametrize(
    "seat,bots,size,strategy", [(2, 1, 8, "race"), (1, 1, 8, "rival"), (3, 2, 16, "race")]
)
def test_a_whole_game(http, monkeypatch, capsys, seat, bots, size, strategy):
    game = cli.start_game(http, seat, bots, size)
    you = AutomatedPlayer(rng=random.Random(seat))

    def answer(prompt):
        assert game.state["turn"] <= 1000, "the game does not end"
        move = you.choose(game.state)
        return f"{move['from']} -> {move['to']}"

    monkeypatch.setattr("builtins.input", answer)
    cli.play(game, seat, AutomatedPlayer(strategy, rng=random.Random(1)))
    assert game.state["result"]["reason"] == "camp_filled"
    assert "after" in cli.describe_result(game.state, seat)
    assert f"{cli.SYMBOLS[seat]} You: " in capsys.readouterr().out
