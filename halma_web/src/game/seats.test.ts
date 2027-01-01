import { describe as group, expect, test } from "vitest";
import type { Game } from "../api/client";
import { describe, EMPTY_CORNER, seating, settingsOf } from "./seats";

const player = (seat: number, name: string, more = {}) => ({
  seat,
  name,
  automated: seat !== 1,
  strategy: seat === 1 ? null : "rival",
  level: seat === 1 ? null : "hard",
  active: true,
  home: [],
  target: [],
  pieces: [],
  ...more,
});

const game = (more: Partial<Game>): Game => ({
  id: "x",
  status: "playing",
  size: 8,
  teams: false,
  home_deadline: null,
  turn: 13,
  to_move: 1,
  players: [player(1, "Red"), player(2, "Blue")],
  last_move: null,
  result: null,
  ...more,
});

const resigned = (seat: number) =>
  [player(1, "Red"), player(2, "Blue")].map((p) => ({ ...p, active: p.seat !== seat }));

const finished = (winners: number[], reason: "camp_filled" | "resignation" | "no_moves") =>
  game({ status: "finished", to_move: null, result: { winners, reason } });

test("with two opponents, the seat before yours is empty", () => {
  const seats = (seat: number) => seating({ opponents: 2, invited: 0, size: 16, seat }).indexOf("empty") + 1;
  expect([1, 2, 3, 4].map(seats)).toEqual([4, 1, 2, 3]);
});

test("one or three opponents leave no seat empty", () => {
  expect(seating({ opponents: 1, invited: 0, size: 8, seat: 2 })).toEqual(["automated", "you"]);
  expect(seating({ opponents: 3, invited: 0, size: 16, seat: 3 })).toEqual([
    "automated",
    "automated",
    "you",
    "automated",
  ]);
});

test("the people you invite sit next to you, clockwise", () => {
  expect(seating({ opponents: 3, invited: 2, size: 16, seat: 3 })).toEqual([
    "invited",
    "automated",
    "you",
    "invited",
  ]);
  expect(seating({ opponents: 2, invited: 2, size: 16, seat: 4 })).toEqual([
    "invited",
    "invited",
    "empty",
    "you",
  ]);
  expect(seating({ opponents: 1, invited: 1, size: 8, seat: 2 })).toEqual(["invited", "you"]);
});

test("the next game can have the same settings", () => {
  const players = [
    player(1, EMPTY_CORNER, { active: false }),
    player(2, "Ann", { automated: false }),
    player(3, "Bob", { automated: false }),
    player(4, "Black"),
  ];
  const computer = { strategy: "rival", level: "hard" };
  const settings = { opponents: 2, invited: 1, size: 16, seat: 2, ...computer };
  expect(settingsOf(game({ size: 16, players }), 2)).toEqual(settings);
  expect(settingsOf(game({ size: 16, players }), null)).toBeNull();
});

group("headline", () => {
  test.each([
    ["your turn", game({}), 1, "Your move"],
    ["their turn", game({ to_move: 2 }), 1, "Blue to move"],
    ["watching", game({}), null, "Red to move"],
    ["open seats", game({ status: "waiting", to_move: null }), 1, "Waiting for players"],
    ["invited", game({ status: "waiting", to_move: null }), null, "Join the game"],
    ["you win", finished([1], "camp_filled"), 1, "You win"],
    ["you lose", finished([2], "camp_filled"), 1, "Blue wins"],
    ["you resign", { ...finished([2], "resignation"), players: resigned(1) }, 1, "You resigned"],
    ["they resign", { ...finished([1], "resignation"), players: resigned(2) }, 1, "You win"],
    ["nobody can move", finished([], "no_moves"), 1, "Nobody wins"],
    [
      "you left a game that goes on",
      game({ to_move: 2, players: [player(1, "Red", { active: false }), player(2, "Blue")] }),
      1,
      "You resigned",
    ],
  ])("%s", (_, state, seat, title) => {
    expect(describe(state, seat).title).toBe(title);
  });

  test("counts moves", () => {
    expect(describe(finished([2], "camp_filled"), 1).detail).toBe("The camp is full after 12 moves.");
    const left = { ...finished([1], "resignation"), players: resigned(2) };
    expect(describe(left, 1).detail).toBe("Nobody else is left after 12 moves.");
  });
});
