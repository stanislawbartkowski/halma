import type { Game, Player } from "../api/client";

/** What a player chooses before a game. Opponents who are not invited are automated. */
export type Settings = {
  opponents: 1 | 2 | 3;
  invited: 0 | 1 | 2 | 3;
  size: 8 | 10 | 16;
  seat: number;
  /** How the automated players play. The server has a default for both. */
  strategy?: string | null;
  level?: string | null;
};

export const SEAT_NAMES = ["Red", "Blue", "Yellow", "Black"];
export const EMPTY_CORNER = "Empty corner";

/** Seats go clockwise. Two players sit in opposite corners. */
export const cornersFor = (opponents: number) =>
  opponents === 1
    ? ["Bottom left", "Top right"]
    : ["Bottom left", "Top left", "Top right", "Bottom right"];

/**
 * Who sits where. Clockwise from you come the people you invite, then the automated players. The
 * server has games for two or four. For three, the seat before yours stays empty, as in the
 * terminal game.
 */
export function seating({
  opponents,
  invited,
  seat,
}: Settings): ("you" | "invited" | "automated" | "empty")[] {
  const corners = cornersFor(opponents);
  return corners.map((_, index) => {
    const after = (index + 1 - seat + corners.length) % corners.length; // seats from yours
    if (after === 0) return "you";
    if (after <= invited) return "invited";
    return after <= opponents ? "automated" : "empty";
  });
}

/** The choices that led to a game, to offer them again for the next one. */
export function settingsOf(game: Game, yourSeat: number | null): Settings | null {
  const opponents = game.players.filter(
    (player) => player.seat !== yourSeat && player.name !== EMPTY_CORNER,
  );
  if (!yourSeat || opponents.length === 0) return null;
  const automated = opponents.find((player) => player.automated);
  return {
    opponents: opponents.length,
    invited: opponents.filter((player) => !player.automated).length,
    size: game.size,
    seat: yourSeat,
    strategy: automated?.strategy,
    level: automated?.level,
  } as Settings;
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
    if (you && !you.active) {
      return { title: "You resigned", detail: `${winner.name} wins after ${moves}.` };
    }
    const camp = winner === you ? "Your camp is full" : "The camp is full";
    const reason = game.result.reason === "camp_filled" ? camp : "Nobody else is left";
    return {
      title: winner === you ? "You win" : `${winner.name} wins`,
      detail: `${reason} after ${moves}.`,
    };
  }
  if (game.status === "waiting") {
    const detail = "The game starts when every seat is taken.";
    return you
      ? { title: "Waiting for players", detail }
      : { title: "Join the game", detail: `Choose your colour. ${detail}` };
  }
  if (you && !you.active) return { title: "You resigned", detail: `You left after ${moves}.` };
  const mover = game.players.find((player) => player.seat === game.to_move)!;
  if (mover === you) return { title: "Your move", detail: "Choose one of your pieces." };
  return {
    title: `${mover.name} to move`,
    detail: you ? "Wait for your turn." : "You are watching this game.",
  };
}
