import { expect, test } from "vitest";
import { allSquares, centre, outline } from "./geometry";
import { keyframes } from "./motion";

test("a1 is at the bottom left and the last square at the top right", () => {
  expect(centre("a1", 8)).toEqual({ x: 0.5, y: 7.5 });
  expect(centre("p16", 16)).toEqual({ x: 15.5, y: 0.5 });
  expect(new Set(allSquares(16)).size).toBe(256);
});

test("the outline of a group has no lines between its squares", () => {
  expect(outline(["a1"], 8).match(/M/g)).toHaveLength(4);
  expect(outline(["a1", "b1"], 8).match(/M/g)).toHaveLength(6);
});

test("a chain of jumps visits every landing square and ends in place", () => {
  const frames = keyframes(["a1", "c3", "c5"], 8);
  expect(frames.map((frame) => frame.offset)).toEqual([0, 0.25, 0.5, 0.75, 1]);
  expect(frames[0]!.transform).toBe("translate(-2px, 4px) scale(1)");
  expect(frames[2]!.transform).toBe("translate(0px, 2px) scale(1)");
  expect(frames.at(-1)!.transform).toBe("translate(0px, 0px) scale(1)");
});
