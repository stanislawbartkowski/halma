import type { Game } from "../api/client";
import { centre } from "./geometry";

/** A small picture of a position. It is decoration: the text next to it says what matters. */
export function MiniBoard({ game: { size, players } }: { game: Game }) {
  return (
    <svg className="mini-board" viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
      <rect className="surface" width={size} height={size} />
      {players.map(({ seat, home }) => (
        <g key={seat} className="camp" data-seat={seat}>
          {home.map((square) => {
            const { x, y } = centre(square, size);
            return <rect key={square} x={x - 0.5} y={y - 0.5} width={1} height={1} />;
          })}
        </g>
      ))}
      {players.map(({ seat, pieces }) => (
        <g key={seat} data-seat={seat}>
          {pieces.map((square) => {
            const { x, y } = centre(square, size);
            return <circle key={square} className="peg-top" cx={x} cy={y} r={0.4} />;
          })}
        </g>
      ))}
    </svg>
  );
}
