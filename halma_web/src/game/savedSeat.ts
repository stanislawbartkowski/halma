/**
 * A guest's seat in a game, kept in the browser so that reloading the page does not lose it. The
 * server remembers the seats of an account.
 */
export type SavedSeat = { seat: number; token: string };

const key = (gameId: string) => `halma:seat:${gameId}`;

export function saveSeat(gameId: string, saved: SavedSeat) {
  localStorage.setItem(key(gameId), JSON.stringify(saved));
}

export function savedSeat(gameId: string): SavedSeat | null {
  return JSON.parse(localStorage.getItem(key(gameId)) ?? "null");
}
