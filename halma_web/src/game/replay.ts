import type { components } from "../api/schema";
import type { Move, Player } from "../api/client";

export type Replay = components["schemas"]["ReplayOut"];

/** One picture of a replay: the position after a move or a resignation. */
export type Frame = {
  players: Player[];
  /** What led here. Null at the start, and the move is null after a resignation. */
  by: { seat: number; move: Move | null } | null;
  /** Moves so far. */
  moves: number;
};

/** Every position of a game, from the start. */
export function frames(replay: Replay): Frame[] {
  let players = replay.game.players.map((player) => ({
    ...player,
    pieces: player.home,
    active: true,
  }));
  let moves = 0;
  const all: Frame[] = [{ players, by: null, moves }];

  for (const { seat, path, cleared } of replay.steps) {
    const from = path?.[0];
    const to = path?.at(-1);
    players = players.map((player) => {
      if (cleared.includes(player.seat)) return { ...player, pieces: [], active: false };
      if (player.seat !== seat) return player;
      if (!from || !to) return { ...player, active: false };
      return {
        ...player,
        pieces: player.pieces.map((square) => (square === from ? to : square)),
      };
    });
    if (path) moves++;
    const move = path && from && to ? { turn: moves, seat, from, to, path } : null;
    all.push({ players, by: { seat, move }, moves });
  }

  // A corner that stays empty is given up before the first move, and that belongs to the start
  const firstMove = all.findIndex((frame) => frame.moves > 0);
  const start = firstMove === -1 ? all.length - 1 : firstMove - 1;
  return [{ ...all[start]!, by: null }, ...all.slice(start + 1)];
}
