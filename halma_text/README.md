# Halma in the terminal

Play [Halma](https://en.wikipedia.org/wiki/Halma) against one to three automated players by typing
your moves.

## Start a game

You need [uv](https://docs.astral.sh/uv/) and two terminals. The game runs on the server in
[halma-api](../halma-api), so keep that folder next to this one.

1. In the `halma-api` folder, start the server and leave it running:

   ```
   uv run uvicorn api:app
   ```

2. In this folder, start the game:

   ```
   uv run -m halma_text
   ```

The first run of each command installs what it needs.

If the server runs somewhere else, add its address: `uv run -m halma_text http://127.0.0.1:9000`.

## Choose your settings

The game asks up to five questions. Press Enter to take the answer in square brackets.

| Question | Answers |
|---|---|
| Your seat | 1 to 4: the corner you start in |
| Automated players | 1 to 3 (2 or 3 if you chose seat 3 or 4) |
| Board size | 8, 10 or 16; with 2 or 3 automated players it is always 16 |
| Strategy | How the automated players play: `race` takes the fastest way to its corner, `rival` also gets in your way |
| Level | `easy`, `medium` or `hard` |

For a short first game, press Enter five times: seat 1, one opponent, 8 board, `race`, `medium`.

| Seat | Piece | Corner with 1 automated player | Corner with 2 or 3 |
|---|---|---|---|
| 1 | `o` | bottom left | bottom left |
| 2 | `x` | top right | top left |
| 3 | `+` | | top right |
| 4 | `#` | | bottom right |

With two automated players, one corner stays empty.

## Read the board

```
x Seat 2: h7 > f5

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

Turn 4, your move (from -> to):
```

You are `o` here. A square is its column letter and row number, so your front piece is on `a5`.

- `:` is an empty square in the camp you have to fill.
- `*` is a square a piece has just left or jumped through.
- `.` is any other empty square.

## Enter your moves

| Type | To |
|---|---|
| `a4 -> a5` | Move the piece on a4 to a5. `a4 a5` works too |
| `moves` | List all your moves |
| `moves a4` | List the moves of the piece on a4 |
| `help` | Show the commands |
| `quit` | Leave the game. This resigns it, so you cannot come back to it |

For a chain of jumps, give only the first and last squares. The game finds the route.

If a move is not possible, the game says why and asks again. You do not lose your turn.

## Rules

You win by being the first to fill the camp in the opposite corner with all your pieces. Who starts
is random. On your turn, move one piece in one of two ways:

- **Step** to an empty square next to it, in any direction, including diagonally.
- **Jump** over a piece next to it, yours or an opponent's, to the empty square straight behind. From
  there it can keep jumping in the same turn, in any direction.

You cannot combine a step and a jump in one turn. Jumped pieces stay on the board. Once a piece is
in the camp you have to fill, it can move around inside but not leave.

A line of pieces with gaps between them works as a ladder: one piece can jump along all of it in a
single turn. Bring your last pieces along too, because one left behind can get boxed in.

## If something goes wrong

- **"Cannot reach the Halma server"**: start the server (step 1), or check the address you gave.
- **The game never ends**: an opponent's piece stuck in its home corner keeps you from filling that
  camp. This is rare. Type `quit` and start again.

## Run the tests

```
uv run pytest
```

The tests do not need a running server.
