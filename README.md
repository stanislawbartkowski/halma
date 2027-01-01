# Halma

[![Tests](https://github.com/stanislawbartkowski/halma/actions/workflows/tests.yml/badge.svg)](https://github.com/stanislawbartkowski/halma/actions/workflows/tests.yml)

The board game [Halma](https://en.wikipedia.org/wiki/Halma). Play against automated players in your
browser or your terminal, invite friends to a game in the browser, or build your own client on the HTTP API.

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

## Play in the browser

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 26 or newer. Get the code,
build the pages once, and start the server:

```
git clone https://github.com/stanislawbartkowski/halma.git
cd halma/halma_web
npm ci
npm run build
cd ../halma-api
uv run uvicorn api:app
```

Open http://127.0.0.1:8000 and press **Start game**. To play with friends, see the
[halma_web README](halma_web/README.md#with-friends).

## Play in the terminal

This needs only uv. Start the server in the `halma-api` folder as above, without building the pages.
Then, in a second terminal, start the game from the `halma` folder:

```
cd halma_text
uv run -m halma_text
```

Press Enter five times for a short game against one opponent. The
[terminal client's README](halma_text/README.md) explains the board, the commands and the rules.

## What is here

| Folder | What it is |
|---|---|
| [halma_web](halma_web/README.md) | The browser client, written in TypeScript with React |
| [halma_text](halma_text/README.md) | The terminal client |
| [halma-api](halma-api/README.md) | The server: rules, HTTP API, strategies of the automated players, and a demo of two bots playing |

The clients use code from `halma-api`, so keep the folders side by side.

## Tests

Run `uv run pytest` in `halma-api` and `halma_text`, and see the [halma_web README](halma_web/README.md#tests)
for the browser client. The tests do not need a running server.

GitHub runs them all on every pull request and every push to `main`, the Python ones on Python 3.11 to
3.15.

## License

[MIT](LICENSE)
