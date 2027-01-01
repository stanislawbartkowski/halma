# Halma API

An HTTP API for playing [Halma](https://en.wikipedia.org/wiki/Halma) with 2 or 4 players.

## Run it

With [uv](https://docs.astral.sh/uv/) installed:

```
uv run uvicorn api:app
```

The first run creates `.venv` and installs the dependencies.

Interactive docs are at http://127.0.0.1:8000/docs. To run the tests: `uv run pytest`.

To watch two bots play a game over HTTP, run `uv run demo.py 8` (or 10, or 16) in a second terminal.
Add `--bots rival:hard race:medium` to choose [how they play](#strategies). Each piece moves along its path one
square at a time. Change the speed with `--delay 0.5` (seconds
per square), or use `--delay 0` to see only the final board.

## Play without writing requests

Use the browser client, [halma_web](../halma_web/README.md), or the terminal client,
[halma_text](../halma_text/README.md). Once you have built the browser client, this server also serves
its pages, at http://127.0.0.1:8000. If a page is open when you stop the server, press Ctrl+C twice.

## Endpoints

All addresses start with `/api`, for example `/api/games`.

| Method and path | Token | What it does |
|---|---|---|
| `POST /games` | | Create a game: `size`, `players`, `teams`, `home_deadline`, `empty_seat` |
| `POST /games/{id}/players` | | Take an open seat, the first one unless you send a `seat`; returns its secret token. With `"automated": true`, the server plays the seat, with a `strategy` and a `level` if you send them |
| `GET /games?offset=0` | login | The games of your account, the last played first, 20 at a time |
| `GET /games/{id}` | | Full position |
| `GET /games/{id}/seat` | optional | Which seat is yours |
| `DELETE /games/{id}/seat` | yes | Give your seat back, before the game starts |
| `GET /games/{id}/legal-moves?from=c3` | | Moves open to the seat whose turn it is; `from` is optional |
| `POST /games/{id}/moves` | yes | Play `{"turn": 1, "from": "a4", "to": "a5"}` |
| `GET /games/{id}/moves` | | Move history |
| `GET /games/{id}/replay` | | Every move and resignation, with what it changed on the board |
| `POST /games/{id}/resign` | yes | Leave the game |
| `GET /games/{id}/events` | | Server-Sent Events: the position now and after every change |
| `GET /games/{id}/ratings` | | How the game changed the ratings of its players; empty if it does not count |
| `GET /scores` | | The rating, wins and losses of every account that finished a game that counts |
| `GET /strategies` | | How automated players can play, and the levels of each strategy |
| `POST /accounts` | | Create an account from a `name` and a `password`, and log in |
| `POST /session` | | Log in |
| `GET /session` | | Who you are logged in as |
| `DELETE /session` | | Log out |

Send the token as `Authorization: Bearer <token>`. Where the table says "login", you have to be logged in to an
account.

## Accounts

An account needs a name and a password of at least 8 characters. A login is a cookie, which lasts 90 days.
If you are logged in when you take a seat, it belongs to your account: you get no token, and your login
takes its place. An account can have one seat in a game. Guests can do everything else, with their tokens.

To set a new password for someone who forgot theirs, run this in this folder. It also logs them out
everywhere:

```
uv run reset_password.py NAME
```

Accounts are meant for your own computer or a network you trust. There is no limit on attempts to log in,
and the server does not encrypt the connection.

## Open seats

A game waits until every seat is taken. Anyone who has its address can take an open seat, or watch, so the
address is the invitation. For three players, create a game for 4 with an `empty_seat`: nobody can take it, and its
pieces are not on the board.

## Scores

A game counts when it is over, someone won, and every player has an account: no guests and no automated
players. Ratings are [Elo ratings](https://en.wikipedia.org/wiki/Elo_rating_system) that start at 1000. With equal
ratings, the winner takes 16 points from each loser. At most, it is 32 from a much stronger one. Only who won is
saved, and the ratings are worked out from that, so you can change the numbers in `scores.py` at any time.

## Automated players

The server moves for an automated seat 0.6 seconds after its turn starts, so that people can follow the
game. Set the environment variable `HALMA_BOT_PAUSE` to change the number of seconds. At least one seat
has to be for a person, and the automated players stop when every person has left the game.

### Strategies

| Strategy | How it plays | Easy | Medium | Hard |
|---|---|---|---|---|
| `race` | Takes the fastest way to its corner, whatever the others do | Plays every third move at random | Looks one move ahead | Plans two of its own moves |
| `rival` | Also looks at how the others will reply, and gets in their way | Plays every fourth move at random | Considers its best 6 moves | Considers 12, and thinks two rounds ahead |

`race` with the level `medium` is the default. Each level beats the one below it, and `rival` is stronger than
`race` at medium and hard.

Every strategy is a file in [strategies](strategies). To add one, put a file there and restart the server: the
browser client and the terminal client offer it without other changes.
[strategies/\_\_init\_\_.py](strategies/__init__.py) shows how to write one. If a strategy fails or makes an illegal move,
the server logs the error and plays the default instead. If you remove one, games that use it go on with the default.

To see how good a strategy is, let it play against others. This needs no server:

```
uv run compare.py rival:hard race:hard --games 40
```

## Play with curl

```
curl localhost:8000/api/games -H 'Content-Type: application/json' -d '{"size": 8}'
curl localhost:8000/api/games/GAME_ID/players -H 'Content-Type: application/json' -d '{"name": "Ann"}'
curl localhost:8000/api/games/GAME_ID/players -H 'Content-Type: application/json' -d '{"name": "Bob"}'
curl localhost:8000/api/games/GAME_ID/legal-moves
curl localhost:8000/api/games/GAME_ID/moves -H 'Authorization: Bearer TOKEN' \
  -H 'Content-Type: application/json' -d '{"turn": 1, "from": "a4", "to": "a5"}'
```

## Board

Squares run from `a1` (bottom left) to `p16` (top right). Seats go clockwise. With 2 players, seat 1
starts at the bottom left and seat 2 at the top right. With 4, the order is bottom left, top left,
top right, bottom right.

| Board | Players | Pieces each | Camp rows, from the edge |
|---|---|---|---|
| 8 | 2 | 10 | 4, 3, 2, 1 |
| 10 | 2 | 15 | 5, 4, 3, 2, 1 |
| 16 | 2 | 19 | 5, 5, 4, 3, 2 |
| 16 | 4 | 13 | 4, 4, 3, 2 |

## Errors

Every error is `{"code": "...", "detail": "..."}`. Match on `code`.

| Status | Codes |
|---|---|
| 401 | `invalid_token`, `wrong_login`, `login_needed` |
| 403 | `wrong_origin` |
| 404 | `game_not_found` |
| 409 | `game_full`, `person_needed`, `game_not_started`, `game_over`, `not_your_turn`, `stale_turn`, `already_out`, `already_joined`, `seat_taken`, `game_started`, `name_taken` |
| 422 | `illegal_move`, `invalid_settings`, `invalid_request` |

## Rules the source leaves open

- **Blocking.** You win by filling the whole opposing camp, so an opponent who never leaves home can
  prevent it. Set `home_deadline` to make that a loss: a player who has a piece at home after that
  many of their own moves is out. Suggested values are 30 on the 8 board and 60 on the 10 board. It
  is off by default.
- **Teams.** Partners sit in opposite corners (1 and 3 against 2 and 4). If one resigns, the team loses.
- **Leaving a four-player game.** The player's pieces are removed, so they cannot block a camp for good.
- **No legal move.** That seat is skipped.

## Saved games

Every move is saved, so games go on after a restart. Games and accounts are in `halma.db`, a SQLite
database that the server creates in this folder. To remove them all, stop the server and delete the files whose names start
with `halma.db`. To keep them somewhere else, set `HALMA_DATABASE_URL`, for example to
`sqlite:////home/ann/halma.db`.

Run only one server process per database, because the games in use are also kept in memory.

When you change a table in `storage.py`, add a migration. The server applies it the next time it starts:

```
uv run alembic revision --autogenerate --rev-id 0005 -m "What changed"
```

Alembic compares the code with your database, so start the server once before you change the code, and
read the new file in `migrations/versions` before you use it.
