import type { LegalMove } from "../api/client";
import { centre } from "./geometry";

const LEG_MS = 280;

const reducedMotion = () =>
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

/** How long to show a move, in milliseconds. 0 means without animation. */
export const moveDuration = (move: LegalMove) =>
  document.hidden || reducedMotion() ? 0 : LEG_MS * (move.path.length - 1);

/** The way of a piece over the board, relative to where it ends. It rises while it jumps. */
export function keyframes(path: string[], size: number): Keyframe[] {
  const points = path.map((square) => centre(square, size));
  const end = points.at(-1)!;
  const legs = points.length - 1;
  const at = (x: number, y: number, scale: number) =>
    `translate(${x - end.x}px, ${y - end.y}px) scale(${scale})`;

  const frames: Keyframe[] = [];
  points.forEach((point, leg) => {
    frames.push({ transform: at(point.x, point.y, 1), offset: leg / legs, easing: "ease-out" });
    const next = points[leg + 1];
    if (!next) return;
    const jumps = Math.max(Math.abs(next.x - point.x), Math.abs(next.y - point.y)) > 1;
    frames.push({
      transform: at((point.x + next.x) / 2, (point.y + next.y) / 2, jumps ? 1.4 : 1.1),
      offset: (leg + 0.5) / legs,
      easing: "ease-in",
    });
  });
  return frames;
}
