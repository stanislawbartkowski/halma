import sys
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import accounts
import reset_password
from api import app

ANN = {"name": "Ann", "password": "correct horse"}


@pytest.fixture
def browser(client):
    """Opens another browser, with its own cookies, on the same server."""
    return lambda: TestClient(app)


def name_in(client):
    return client.get("/api/session").json()["name"]


def new_game(client):
    return f"/api/games/{client.post('/api/games', json={'size': 8}).json()['id']}"


def join(client, url, **player):
    return client.post(f"{url}/players", json={"name": "Guest", **player})


def test_register_log_out_and_log_in(client):
    assert name_in(client) is None
    registered = client.post("/api/accounts", json=ANN)
    assert (registered.status_code, registered.json()) == (201, {"name": "Ann"})
    assert name_in(client) == "Ann"

    assert client.delete("/api/session").status_code == 204
    assert name_in(client) is None

    wrong = client.post("/api/session", json={**ANN, "password": "wrong horse"})
    unknown = client.post("/api/session", json={**ANN, "name": "Bob"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert name_in(client) is None

    assert client.post("/api/session", json={**ANN, "name": " ann "}).json() == {"name": "Ann"}
    assert name_in(client) == "Ann"


def test_logging_out_ends_the_session_on_the_server(client, browser):
    client.post("/api/accounts", json=ANN)
    copy = browser()
    copy.cookies.update(client.cookies)
    assert name_in(copy) == "Ann"
    client.delete("/api/session")
    assert name_in(copy) is None


def test_sessions_expire(client, monkeypatch):
    monkeypatch.setattr(accounts, "SESSION_LENGTH", timedelta(seconds=-1))
    cookie = client.post("/api/accounts", json=ANN).headers["set-cookie"].split(";")[0]
    assert client.get("/api/session", headers={"Cookie": cookie}).json() == {"name": None}


def test_the_cookie_is_out_of_reach_of_scripts_and_other_sites(client):
    cookie = client.post("/api/accounts", json=ANN).headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie


@pytest.mark.parametrize("name", ["Ann", "ANN", " ann ", "Ａnn"])
def test_names_that_look_alike_cannot_both_be_taken(client, name):
    client.post("/api/accounts", json=ANN)
    taken = client.post("/api/accounts", json={**ANN, "name": name})
    assert (taken.status_code, taken.json()["code"]) == (409, "name_taken")


@pytest.mark.parametrize("change", [{"password": "short"}, {"name": "  "}, {"name": "x" * 41}])
def test_unusable_accounts(client, change):
    refused = client.post("/api/accounts", json={**ANN, **change})
    assert (refused.status_code, refused.json()["code"]) == (422, "invalid_request")


def test_a_seat_belongs_to_the_account_in_every_browser(client, browser):
    client.post("/api/accounts", json=ANN)
    url = new_game(client)
    joined = join(client, url).json()
    assert joined["token"] is None
    assert joined["game"]["players"][0]["name"] == "Ann"
    guest = browser()
    token = {"Authorization": f"Bearer {join(guest, url).json()['token']}"}

    elsewhere = browser()
    assert elsewhere.get(f"{url}/seat").json() == {"seat": None}
    assert elsewhere.post(f"{url}/resign").json()["code"] == "invalid_token"
    elsewhere.post("/api/session", json=ANN)
    assert elsewhere.get(f"{url}/seat").json() == {"seat": 1}
    assert guest.get(f"{url}/seat", headers=token).json() == {"seat": 2}
    # A token says which seat is meant, also in a browser with an account
    assert elsewhere.get(f"{url}/seat", headers=token).json() == {"seat": 2}
    assert elsewhere.post(f"{url}/resign").json()["result"]["winners"] == [2]


def test_an_account_has_one_seat_in_a_game(client):
    client.post("/api/accounts", json=ANN)
    url = new_game(client)
    join(client, url)
    again = join(client, url)
    assert (again.status_code, again.json()["code"]) == (409, "already_joined")
    assert join(client, url, automated=True, name="Blue").json()["token"] is None
    players = client.get(url).json()["players"]
    assert [(p["name"], p["automated"]) for p in players] == [("Ann", False), ("Blue", True)]


def test_accounts_and_their_seats_survive_a_restart():
    with TestClient(app) as client:
        client.post("/api/accounts", json=ANN)
        url = new_game(client)
        join(client, url)
        cookies = client.cookies
    with TestClient(app, cookies=cookies) as client:
        assert name_in(client) == "Ann"
        assert client.get(f"{url}/seat").json() == {"seat": 1}


def test_changes_from_the_pages_of_other_sites_are_refused(client):
    client.post("/api/accounts", json=ANN)
    for origin in ("http://evil.example", "http://testserver:5000", "null"):
        refused = client.delete("/api/session", headers={"Origin": origin})
        assert (refused.status_code, refused.json()["code"]) == (403, "wrong_origin")
    assert name_in(client) == "Ann"
    assert client.delete("/api/session", headers={"Origin": "http://testserver"}).status_code == 204


def test_secrets_are_not_in_the_database(client, tmp_path):
    client.post("/api/accounts", json=ANN)
    files = b"".join(file.read_bytes() for file in tmp_path.glob("halma.db*"))
    assert b"Ann" in files
    assert ANN["password"].encode() not in files
    assert client.cookies[accounts.COOKIE].encode() not in files


def test_resetting_a_password(client, monkeypatch, capsys):
    client.post("/api/accounts", json=ANN)

    def reset(name, *typed):
        answers = iter(typed)
        monkeypatch.setattr(sys, "argv", ["reset_password.py", name])
        monkeypatch.setattr("getpass.getpass", lambda prompt: next(answers))
        reset_password.main()

    for name, *typed in (["Bob"], ["Ann", "short"], ["Ann", "battery staple", "battery stable"]):
        with pytest.raises(SystemExit):
            reset(name, *typed)
    assert name_in(client) == "Ann"

    reset("ann", "battery staple", "battery staple")
    assert name_in(client) is None  # logged out everywhere
    assert client.post("/api/session", json=ANN).status_code == 401
    assert client.post("/api/session", json={**ANN, "password": "battery staple"}).status_code == 201
