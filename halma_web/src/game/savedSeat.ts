import { useMemo, useSyncExternalStore } from "react";

/**
 * A guest's seat in a game, kept in the browser so that reloading the page does not lose it. The
 * server remembers the seats of an account.
 */
export type SavedSeat = { seat: number; token: string };

const key = (gameId: string) => `halma:seat:${gameId}`;
const CHANGED = "halma:seat-changed";

/** Null forgets the seat. */
export function saveSeat(gameId: string, saved: SavedSeat | null) {
  if (saved) localStorage.setItem(key(gameId), JSON.stringify(saved));
  else localStorage.removeItem(key(gameId));
  window.dispatchEvent(new Event(CHANGED));
}

export function useSavedSeat(gameId: string): SavedSeat | null {
  const saved = useSyncExternalStore(subscribe, () => localStorage.getItem(key(gameId)));
  return useMemo(() => JSON.parse(saved ?? "null"), [saved]);
}

function subscribe(listener: () => void) {
  const events = [CHANGED, "storage"]; // the browser sends "storage" for changes in other tabs
  for (const name of events) window.addEventListener(name, listener);
  return () => {
    for (const name of events) window.removeEventListener(name, listener);
  };
}
