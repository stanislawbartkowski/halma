import type { Game, Player } from "../api/client";

/** What a player chooses before a game. */
export type Settings = { opponents: 1 | 2 | 3; size: 8 | 10 | 16; seat: number };

export const SEAT_NAMES = ["Red", "Blue", "Yellow", "Black"];
export const EMPTY_CORNER = "Empty corner";

/** Seats go clockwise. Two players sit in opposite corners. */
export const cornersFor = (opponents: number) =>
  opponents === 1
    ? ["Bottom left", "Top right"]
    : ["Bottom left", "Top left", "Top right", "Bottom right"];

/**
 * Who sits where. The server has games for two or four. For three, the seat before yours stays
 * empty, as in the terminal game.
 */
export function seating({ opponents, seat }: Settings): ("you" | "automated" | "empty")[] {
  const empty = opponents === 2 ? ((seat + 2) % 4) + 1 : 0;
  return cornersFor(opponents).map((_, index) => {
    if (index + 1 === seat) return "you";
    return index + 1 === empty ? "empty" : "automated";
  });
}

export const nameOf = (player: Player, yourSeat: number | null) =>
  player.seat === yourSeat ? "You" : (player.name ?? "Open seat");

export const piecesInCamp = (player: Player) =>
  player.pieces.filter((square) => player.target.includes(square)).length;

/** The headline and the sentence under it. */
export function describe(game: Game, yourSeat: number | null): { title: string; detail: string } {
  const moves = `${game.turn - 1} ${game.turn === 2 ? "move" : "moves"}`;
  const you = game.players.find((player) => player.seat === yourSeat);

  if (game.result) {
    const winner = game.players.find((player) => player.seat === game.result?.winners[0]);
    if (!winner) return { title: "Nobody wins", detail: `No piece can move after ${moves}.` };
    if (winner === you) return { title: "You win", detail: `Your camp is full after ${moves}.` };
    const won = `${winner.name} wins after ${moves}.`;
    return you && game.result.reason === "resignation"
      ? { title: "You resigned", detail: won }
      : { title: `${winner.name} wins`, detail: `The camp is full after ${moves}.` };
  }
  if (game.status === "waiting") {
    return { title: "Waiting for players", detail: "The game starts when every seat is taken." };
  }
  if (you && !you.active) return { title: "You resigned", detail: `You left after ${moves}.` };
  const mover = game.players.find((player) => player.seat === game.to_move)!;
  if (mover === you) return { title: "Your move", detail: "Choose one of your pieces." };
  return {
    title: `${mover.name} to move`,
    detail: you ? "Wait for your turn." : "You are watching this game.",
  };
}
