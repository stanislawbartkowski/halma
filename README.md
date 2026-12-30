# Halma

[![Tests](https://github.com/stanislawbartkowski/halma/actions/workflows/tests.yml/badge.svg)](https://github.com/stanislawbartkowski/halma/actions/workflows/tests.yml)

The board game [Halma](https://en.wikipedia.org/wiki/Halma) in Python. Play against automated players
in your terminal, or build your own client on the HTTP API.

```
   a b c d e f g h
 8 . . . . x x x : 8
 7 . . . . . x x * 7
 6 . . . . . x x x 6
 5 o . . . . x . x 5
 4 * . . . . . . . 4
 3 o o . . . . . . 3
 2 o o o . . . . . 2
 1 o o o o . . . . 1
   a b c d e f g h
```

Each player starts in one corner and races to fill the opposite one. A piece steps to a neighbouring
square, or jumps over other pieces, several in a row if they line up.

## Play

You need [uv](https://docs.astral.sh/uv/). Get the code and start the server:

```
git clone https://github.com/stanislawbartkowski/halma.git
cd halma/halma-api
uv run uvicorn api:app
```

Then, in a second terminal, start the game from the `halma` folder:

```
cd halma_text
uv run -m halma_text
```

Press Enter three times for a short game against one opponent. The
[terminal client's README](halma_text/README.md) explains the board, the commands and the rules.

## What is here

| Folder | What it is |
|---|---|
| [halma_text](halma_text/README.md) | The terminal client: you against one to three automated players |
| [halma-api](halma-api/README.md) | The server: rules, HTTP API, automated player, and a demo of two bots playing |

The terminal client uses code from `halma-api`, so keep the two folders side by side.

## Tests

Run `uv run pytest` in each folder. The tests do not need a running server.

GitHub runs them on every pull request and every push to `main`, on Python 3.10 to 3.15.

## License

[MIT](LICENSE)
