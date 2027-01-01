import { expect, test } from "vitest";
import { type Frame, frames, type Replay } from "./replay";

const player = (seat: number, home: string[]) => ({
  seat,
  name: `Player ${seat}`,
  automated: false,
  active: true,
  home,
  target: [],
  pieces: [],
});

const replay = (steps: Replay["steps"]) =>
  ({
    game: { players: [player(1, ["a1", "b1"]), player(2, ["h8"]), player(3, ["a8"])] },
    steps,
  }) as unknown as Replay;

const move = (seat: number, ...path: string[]) => ({ seat, path, cleared: [] });
const resign = (seat: number) => ({ seat, path: null, cleared: [seat] });
const pieces = (frame: Frame | undefined) => frame?.players.map((p) => p.pieces.join(" "));

test("moves and resignations lead from the start to the end", () => {
  const all = frames(replay([move(1, "a1", "c1", "c3"), resign(3), move(2, "h8", "h7")]));
  expect(all.map(pieces)).toEqual([
    ["a1 b1", "h8", "a8"],
    ["c3 b1", "h8", "a8"],
    ["c3 b1", "h8", ""],
    ["c3 b1", "h7", ""],
  ]);
  expect(all.map((frame) => frame.moves)).toEqual([0, 1, 1, 2]);
  expect(all.map((frame) => frame.by?.move?.to)).toEqual([undefined, "c3", undefined, "h7"]);
  expect(all[2]!.players.map((p) => p.active)).toEqual([true, true, false]);
});

test("a corner that is empty from the start is not a step", () => {
  const all = frames(replay([resign(3), move(1, "a1", "a2")]));
  expect(all.map(pieces)).toEqual([
    ["a1 b1", "h8", ""],
    ["a2 b1", "h8", ""],
  ]);
  expect(all[0]!.by).toBeNull();
});

test("a game without moves has one position", () => {
  expect(frames(replay([]))).toHaveLength(1);
  expect(pieces(frames(replay([resign(3)]))[0])).toEqual(["a1 b1", "h8", ""]);
});
