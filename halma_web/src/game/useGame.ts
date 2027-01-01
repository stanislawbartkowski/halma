import { useEffect, useState } from "react";
import type { Game, Move } from "../api/client";
import { moveDuration } from "../board/motion";

export type LiveGame = {
  game: Game | null;
  /** The move to animate now; the position in `game` already includes it. */
  moving: Move | null;
  /** Moves since your own last one, to show where pieces came from. */
  recent: Move[];
  connection: "open" | "lost" | "gone";
};

const START: LiveGame = { game: null, moving: null, recent: [], connection: "open" };

/** Follows a game on the server, showing one move at a time even when several arrive at once. */
export function useGame(id: string, yourSeat: number | null): LiveGame {
  const [live, setLive] = useState(START);

  useEffect(() => {
    const waiting: Game[] = [];
    let shown: Game | null = null;
    let timer: number | undefined;

    function showNext() {
      timer = undefined;
      const game = waiting.shift();
      if (!game) return setLive((now) => ({ ...now, moving: null }));

      const move = game.last_move;
      const isNext = move !== null && shown !== null && game.turn === shown.turn + 1;
      // Catch up without animation after a long gap, such as a tab that was in the background
      const duration = isNext && waiting.length < 4 ? moveDuration(move) : 0;
      shown = game;
      setLive((now) => ({
        ...now,
        game,
        moving: duration ? move : null,
        recent: recentMoves(now.recent, move, yourSeat),
      }));
      timer = window.setTimeout(showNext, duration);
    }

    const source = new EventSource(`/api/games/${encodeURIComponent(id)}/events`);
    source.addEventListener("game", (event) => {
      const game: Game = JSON.parse(event.data);
      // The server closes the stream of a finished game, and the browser would keep reconnecting
      if (game.status === "finished") source.close();
      waiting.push(game);
      if (timer === undefined) showNext();
    });
    source.onopen = () => setLive((now) => ({ ...now, connection: "open" }));
    source.onerror = () => {
      const connection = source.readyState === EventSource.CLOSED ? "gone" : "lost";
      setLive((now) => ({ ...now, connection }));
    };

    return () => {
      source.close();
      window.clearTimeout(timer);
      setLive(START);
    };
  }, [id, yourSeat]);

  return live;
}

/** Adds a move. Your own move starts a new list. */
export function recentMoves(recent: Move[], move: Move | null, yourSeat: number | null): Move[] {
  if (!move || recent.at(-1)?.turn === move.turn) return recent;
  // Someone watching sees only the last move
  return move.seat === yourSeat || yourSeat === null ? [move] : [...recent, move];
}
