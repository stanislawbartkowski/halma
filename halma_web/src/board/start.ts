import type { Player } from "../api/client";
import { seating, type Settings } from "../game/seats";
import { COLUMNS } from "./geometry";

/** Row lengths of a camp, from the board edge, as in CAMPS in halma-api/halma.py. */
const CAMPS = {
  two: { 8: [4, 3, 2, 1], 10: [5, 4, 3, 2, 1], 16: [5, 5, 4, 3, 2] },
  four: [4, 4, 3, 2],
};

/** The starting position, to show a game before the server creates it. */
export function startingPosition(
  settings: Settings,
): Pick<Player, "seat" | "home" | "target" | "pieces">[] {
  const { opponents, size } = settings;
  const last = size - 1;
  const rows = opponents === 1 ? CAMPS.two[size] : CAMPS.four;
  const camp = rows.flatMap((length, row) => Array.from({ length }, (_, column) => [column, row]));
  const corners = [
    camp,
    camp.map(([c, r]) => [c!, last - r!]),
    camp.map(([c, r]) => [last - c!, last - r!]),
    camp.map(([c, r]) => [last - c!, r!]),
  ].map((squares) => squares.map(([c, r]) => `${COLUMNS[c!]}${r! + 1}`));

  const homes = opponents === 1 ? [corners[0]!, corners[2]!] : corners;
  return seating(settings).map((sitter, index) => ({
    seat: index + 1,
    home: homes[index]!,
    target: homes[(index + homes.length / 2) % homes.length]!,
    pieces: sitter === "empty" ? [] : homes[index]!,
  }));
}
