import { http, send } from "../api/client";
import { saveSeat } from "./savedSeat";
import { SEAT_NAMES, seating, type Settings } from "./seats";

/** Create a game, fill every seat except those of the people you invite, and return its id. */
export async function startGame(settings: Settings): Promise<string> {
  const seats = seating(settings);
  const { id } = await send(
    http.POST("/api/games", {
      body: {
        size: settings.size,
        players: seats.length === 2 ? 2 : 4,
        teams: false,
        empty_seat: seats.indexOf("empty") + 1 || null,
      },
    }),
  );
  for (const [index, sitter] of seats.entries()) {
    if (sitter === "empty" || sitter === "invited") continue;
    const automated = sitter === "automated";
    const { strategy, level } = automated ? settings : {};
    const { seat, token } = await send(
      http.POST("/api/games/{game_id}/players", {
        params: { path: { game_id: id } },
        body: { name: SEAT_NAMES[index]!, seat: index + 1, automated, strategy, level },
      }),
    );
    if (token) saveSeat(id, { seat, token });
  }
  return id;
}
