import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Game, Move } from "../api/client";
import { recentMoves, useGame } from "./useGame";

class FakeEventSource {
  static CLOSED = 2;
  static last: FakeEventSource;
  readyState = 1;
  onopen?: () => void;
  onerror?: () => void;
  listener?: (event: { data: string }) => void;
  constructor(public url: string) {
    FakeEventSource.last = this;
  }
  addEventListener(_: string, listener: (event: { data: string }) => void) {
    this.listener = listener;
  }
  close() {
    this.readyState = FakeEventSource.CLOSED;
  }
}

const move = (turn: number, seat: number): Move => ({
  turn,
  seat,
  from: "a1",
  to: "c3",
  path: ["a1", "c3"],
});
const position = (turn: number, seat = 2, more: Partial<Game> = {}) =>
  ({ id: "x", status: "playing", turn, last_move: turn > 1 ? move(turn - 1, seat) : null, ...more }) as Game;

const arrive = (...games: Game[]) =>
  act(() => games.forEach((game) => FakeEventSource.last.listener!({ data: JSON.stringify(game) })));
const wait = (ms: number) => act(() => vi.advanceTimersByTime(ms));

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("EventSource", FakeEventSource);
  vi.spyOn(document, "hidden", "get").mockReturnValue(false);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

test("moves that arrive together are shown one after the other", () => {
  const { result } = renderHook(() => useGame("x", 1));
  arrive(position(1));
  wait(0);
  arrive(position(2), position(3));
  expect([result.current.game?.turn, result.current.moving?.turn]).toEqual([2, 1]);
  wait(300);
  expect([result.current.game?.turn, result.current.moving?.turn]).toEqual([3, 2]);
  wait(300);
  expect(result.current.moving).toBeNull();
});

test("a position after missed moves is shown without animation", () => {
  const { result } = renderHook(() => useGame("x", 1));
  arrive(position(1), position(7));
  wait(0);
  expect([result.current.game?.turn, result.current.moving]).toEqual([7, null]);
});

test("a finished game closes the stream, which would reconnect for ever", () => {
  renderHook(() => useGame("x", 1));
  arrive(position(5, 2, { status: "finished" }));
  expect(FakeEventSource.last.readyState).toBe(FakeEventSource.CLOSED);
});

test("tells a lost connection from a game that is gone", () => {
  const { result } = renderHook(() => useGame("x", 1));
  FakeEventSource.last.readyState = 0;
  act(() => FakeEventSource.last.onerror!());
  expect(result.current.connection).toBe("lost");
  act(() => FakeEventSource.last.onopen!());
  expect(result.current.connection).toBe("open");
  FakeEventSource.last.readyState = FakeEventSource.CLOSED;
  act(() => FakeEventSource.last.onerror!());
  expect(result.current.connection).toBe("gone");
});

test("recent moves start again with your own move", () => {
  const all = [move(1, 1), move(2, 2), move(3, 3), move(4, 1), move(5, 2)];
  const after = (count: number) =>
    all.slice(0, count).reduce<Move[]>((recent, next) => recentMoves(recent, next, 1), []);
  expect(after(3).map((m) => m.turn)).toEqual([1, 2, 3]);
  expect(after(5).map((m) => m.turn)).toEqual([4, 5]);
});
