# Halma in the browser

Play [Halma](https://en.wikipedia.org/wiki/Halma) against one to three automated players.

## Start it

You need [Node.js](https://nodejs.org/) 26 or newer and [uv](https://docs.astral.sh/uv/). Keep this folder
next to [halma-api](../halma-api), which runs the games.

1. In this folder, build the pages. Do this again after you change or update the code:

   ```
   npm ci
   npm run build
   ```

2. In the `halma-api` folder, start the server:

   ```
   uv run uvicorn api:app
   ```

3. Open http://127.0.0.1:8000.

## Play

Choose the number of opponents, the board and your corner. With two opponents, one corner stays empty.

On your turn, click one of your pieces, then one of the marked squares. Point at a marked square to see
the way there. With the keyboard, use Tab, Enter, and Escape to put a piece back.

Your pieces have to fill the corner outlined in your colour. Faint lines show the moves since your last
one. The full rules are in the [terminal client's README](../halma_text/README.md#rules).

You can reload the page or come back to its address later: the browser remembers your seat, and the
server saves every move. If the server stops, the page waits, and the game goes on when it is back.

## Change it

Start the server as above, then run this here and open the address it prints:

```
npm run dev
```

The page updates as you edit. The code is TypeScript with React:

| Folder | What is in it |
|---|---|
| `src/pages` | The setup page and the game page |
| `src/board` | The board and its animation |
| `src/game` | Starting a game, and following it through the server's event stream |
| `src/api` | The API client. `schema.d.ts` is generated: run `npm run types` after changing the API |

TypeScript stays at version 5 for now, because the tool that generates the types needs it.

## Tests

```
npm test                          # parts of the code
npx playwright install chromium   # once, before the first browser test
npm run test:browser              # whole games in a real browser
```

The browser tests build the pages and start their own server, with its own database.
