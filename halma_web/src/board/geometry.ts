/** Squares are named as in the API: "a1" is the bottom left corner. */

export type Point = { x: number; y: number };

export const COLUMNS = "abcdefghijklmnop";

/** The centre of a square, in squares from the top left corner of the board. */
export function centre(square: string, size: number): Point {
  return { x: COLUMNS.indexOf(square[0]!) + 0.5, y: size - Number(square.slice(1)) + 0.5 };
}

export function allSquares(size: number): string[] {
  const columns = [...COLUMNS.slice(0, size)];
  return columns.flatMap((column) => columns.map((_, row) => `${column}${row + 1}`));
}

/** An SVG path along the edge of a group of squares, such as a camp. */
export function outline(squares: string[], size: number): string {
  const cells = squares.map((square) => centre(square, size));
  const inside = new Set(cells.map(({ x, y }) => `${x},${y}`));
  const edges = [
    { dx: 0, dy: -1, line: "h1", from: [-0.5, -0.5] },
    { dx: 0, dy: 1, line: "h1", from: [-0.5, 0.5] },
    { dx: -1, dy: 0, line: "v1", from: [-0.5, -0.5] },
    { dx: 1, dy: 0, line: "v1", from: [0.5, -0.5] },
  ] as const;
  return cells
    .flatMap(({ x, y }) =>
      edges
        .filter(({ dx, dy }) => !inside.has(`${x + dx},${y + dy}`))
        .map(({ line, from }) => `M${x + from[0]} ${y + from[1]}${line}`),
    )
    .join("");
}
