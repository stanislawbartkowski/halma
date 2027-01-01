import { as, http, send } from "../api/client";
import { saveSeat } from "./savedSeat";
import { EMPTY_CORNER, SEAT_NAMES, seating, type Settings } from "./seats";

/** Create a game, fill every seat and return the id of the game. */
export async function startGame(settings: Settings): Promise<string> {
  const seats = seating(settings);
  const players = seats.length === 2 ? 2 : 4;
  const { id } = await send(
    http.POST("/api/games", {
      body: { size: settings.size, players, teams: false },
    }),
  );
  const path = { game_id: id };

  let emptySeat: string | null = null;
  for (const [index, sitter] of seats.entries()) {
    const name = sitter === "empty" ? EMPTY_CORNER : SEAT_NAMES[index]!;
    const body = { name, automated: sitter === "automated" };
    const joined = await send(
      http.POST("/api/games/{game_id}/players", {
        params: { path },
        body,
        // The empty seat must not take the place of your account in this game
        credentials: sitter === "empty" ? "omit" : "same-origin",
      }),
    );
    if (sitter === "you" && joined.token) saveSeat(id, { seat: joined.seat, token: joined.token });
    if (sitter === "empty") emptySeat = joined.token;
  }
  // Resigning takes the pieces of the empty seat off the board
  if (emptySeat) {
    await send(http.POST("/api/games/{game_id}/resign", { params: { path }, ...as(emptySeat) }));
  }
  return id;
}
