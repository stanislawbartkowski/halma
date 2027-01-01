# Halma in the browser

Play [Halma](https://en.wikipedia.org/wiki/Halma) against one to three opponents: automated players, friends, or
both.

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

You can also choose how the computer plays, and at which level. **Race** takes the fastest way to its corner.
**Rival** also looks at how you will reply, and gets in your way, so it is the harder one to beat.

On your turn, click one of your pieces, then one of the marked squares. Point at a marked square to see
the way there. With the keyboard, use Tab, Enter, and Escape to put a piece back.

Your pieces have to fill the corner outlined in your colour. Faint lines show the moves since your last
one. The full rules are in the [terminal client's README](../halma_text/README.md#rules).

You can reload the page or come back to its address later: the browser remembers your seat, and the
server saves every move. If the server stops, the page waits, and the game goes on when it is back.

### With friends

Under **Friends to invite**, choose how many of your opponents are people. You then get a link to send them.
Whoever opens it can take a free seat, and the game starts when every seat is taken. Until then you can leave
again, or let the computer play for a friend who does not come. Once all seats are taken, others can use the
link to watch.

The link only works on devices that can reach the server. For a phone or another computer, first [open your
network](#from-another-device), and create the game at the address you use there, not at 127.0.0.1. To try it
alone, open the link in a private window, because the browser you started the game in already has your seat.

### Replay

When a game is over, or you have left it, **Replay** shows it again move by move. Let it play, drag the
slider, or step with the left and right arrow keys.

### Accounts

You can play as a guest or create an account, which needs only a name and a password. With an account you
play under your own name, and **Your games** lists all your games, the last played first. Log in on another
device to go on with them there. Games that you started as a guest are not in the list, and stay with the
browser you started them in.

If you forget your password, someone with access to the server can [set a new
one](../halma-api/README.md#accounts).

### Scores

A game counts for the scores when it is over and everyone in it plays with an account, without automated
players. Resigning counts as losing. **Scores** lists the players by their rating, which works as in chess:
everyone starts at 1000, and beating a stronger player brings more points than beating a weaker one.

### From another device

To play from a phone or another computer in your network, start the server with `--host 0.0.0.0`:

```
uv run uvicorn api:app --host 0.0.0.0
```

Then open port 8000 at the address of this computer, such as http://192.168.1.20:8000. Everyone in the
network can do that, and nothing is encrypted, passwords included. Only do it in a network you trust.

## Change it

Start the server as above, then run this here and open the address it prints:

```
npm run dev
```

The page updates as you edit. To open it from another device, run `npm run dev -- --host`. The code is TypeScript with React:

| Folder | What is in it |
|---|---|
| `src/pages` | The pages: setup, game and its waiting room, replay, your games, scores and login |
| `src/board` | The board and its animation, and the small boards in the list of games |
| `src/game` | Starting a game, how the computer plays, your seat, following it through the server's event stream, and replaying it |
| `src/api` | The API client. `schema.d.ts` is generated: run `npm run types` after changing the API |

TypeScript stays at version 5 for now, because the tool that generates the types needs it.

## Tests

```
npm test                          # parts of the code
npx playwright install chromium   # once, before the first browser test
npm run test:browser              # whole games in a real browser
```

The browser tests build the pages and start their own server, with its own database.
