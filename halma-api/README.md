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
Each piece moves along its path one square at a time. Change the speed with `--delay 0.5` (seconds
per square), or use `--delay 0` to see only the final board.

## Play in the terminal

To play against automated players without writing any requests, use [halma_text](../halma_text/README.md).

## Endpoints

| Method and path | Token | What it does |
|---|---|---|
| `POST /games` | | Create a game: `size`, `players`, `teams`, `home_deadline` |
| `POST /games/{id}/players` | | Take the next open seat; returns that seat's secret token |
| `GET /games/{id}` | | Full position |
| `GET /games/{id}/legal-moves?from=c3` | | Moves open to the seat whose turn it is; `from` is optional |
| `POST /games/{id}/moves` | yes | Play `{"turn": 1, "from": "a4", "to": "a5"}` |
| `GET /games/{id}/moves` | | Move history |
| `POST /games/{id}/resign` | yes | Leave the game |
| `GET /games/{id}/events` | | Server-Sent Events: the position now and after every change |

Send the token as `Authorization: Bearer <token>`.

## Play with curl

```
curl localhost:8000/games -H 'Content-Type: application/json' -d '{"size": 8}'
curl localhost:8000/games/GAME_ID/players -H 'Content-Type: application/json' -d '{"name": "Ann"}'
curl localhost:8000/games/GAME_ID/players -H 'Content-Type: application/json' -d '{"name": "Bob"}'
curl localhost:8000/games/GAME_ID/legal-moves
curl localhost:8000/games/GAME_ID/moves -H 'Authorization: Bearer TOKEN' \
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
| 401 | `invalid_token` |
| 404 | `game_not_found` |
| 409 | `game_full`, `game_not_started`, `game_over`, `not_your_turn`, `stale_turn`, `already_out` |
| 422 | `illegal_move`, `invalid_settings`, `invalid_request` |

## Rules the source leaves open

- **Blocking.** You win by filling the whole opposing camp, so an opponent who never leaves home can
  prevent it. Set `home_deadline` to make that a loss: a player who has a piece at home after that
  many of their own moves is out. Suggested values are 30 on the 8 board and 60 on the 10 board. It
  is off by default.
- **Teams.** Partners sit in opposite corners (1 and 3 against 2 and 4). If one resigns, the team loses.
- **Leaving a four-player game.** The player's pieces are removed, so they cannot block a camp for good.
- **No legal move.** That seat is skipped.

## Limits

Games are kept in memory. Run one server process, and expect a restart to clear all games.
