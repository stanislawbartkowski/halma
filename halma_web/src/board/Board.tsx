import { type KeyboardEvent, useLayoutEffect, useRef, useState } from "react";
import type { LegalMove, Move, Player } from "../api/client";
import { allSquares, centre, COLUMNS, outline } from "./geometry";
import { keyframes, moveDuration } from "./motion";
import { Peg } from "./Peg";

type Props = {
  size: number;
  players: Pick<Player, "seat" | "home" | "target" | "pieces">[];
  yourSeat: number | null;
  label: string;
  /** Your legal moves. Empty when it is not your turn. */
  moves?: LegalMove[];
  selected?: string | null;
  onSelect?: (square: string | null) => void;
  onMove?: (move: LegalMove) => void;
  moving?: Move | null;
  recent?: Move[];
};

/** Around the squares: room for the labels on the left and at the bottom. */
const LABELS = 0.75;
const EDGE = 0.25;

export function Board(props: Props) {
  const { size, players, yourSeat, label, moves = [], selected = null, moving, recent = [] } = props;
  const [aimedAt, setAimedAt] = useState<string | null>(null);

  const you = players.find((player) => player.seat === yourSeat);
  const movable = new Set(moves.map((move) => move.from));
  const destinations = new Map(
    moves.filter((move) => move.from === selected).map((move) => [move.to, move]),
  );
  const aimed = aimedAt ? destinations.get(aimedAt) : undefined;
  const pieces = players
    .flatMap(({ seat, pieces }) => pieces.map((square) => ({ seat, square })))
    // The moving piece goes last, so that it is drawn over the ones it jumps
    .sort((a, b) => Number(a.square === moving?.to) - Number(b.square === moving?.to));
  const occupied = new Set(pieces.map((piece) => piece.square));

  function choose(square: string) {
    const move = destinations.get(square);
    setAimedAt(null);
    if (move) props.onMove?.(move);
    else props.onSelect?.(movable.has(square) && square !== selected ? square : null);
  }

  function onKeyDown(event: KeyboardEvent, square: string) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      choose(square);
    } else if (event.key === "Escape") {
      props.onSelect?.(null);
    }
  }

  function action(square: string): string | undefined {
    if (destinations.has(square)) return `Move to ${square}`;
    if (movable.has(square)) return `Your piece on ${square}`;
  }

  return (
    <svg
      className="board"
      viewBox={`${-LABELS} ${-EDGE} ${size + LABELS + EDGE} ${size + LABELS + EDGE}`}
      role="group"
      aria-label={label}
    >
      <rect className="surface" width={size} height={size} />
      {allSquares(size).map((square) => {
        const { x, y } = centre(square, size);
        const dark = (x + y + size) % 2 === 0;
        return dark && <rect key={square} className="dark" x={x - 0.5} y={y - 0.5} width={1} height={1} />;
      })}
      {players.map(({ seat, home }) => (
        <g key={seat} className="camp" data-seat={seat}>
          {home.map((square) => {
            const { x, y } = centre(square, size);
            return <rect key={square} x={x - 0.5} y={y - 0.5} width={1} height={1} />;
          })}
        </g>
      ))}
      {you && (
        <g className="goal" data-seat={you.seat}>
          <path d={outline(you.target, size)} />
          {you.target
            .filter((square) => !occupied.has(square))
            .map((square) => {
              const { x, y } = centre(square, size);
              return <circle key={square} cx={x} cy={y} r={0.11} />;
            })}
        </g>
      )}
      <Labels size={size} />

      {recent.map((move) => (
        <Route key={move.turn} className="trail" seat={move.seat} path={move.path} size={size} />
      ))}
      {pieces.map(({ seat, square }) => (
        <Piece
          key={square}
          seat={seat}
          square={square}
          size={size}
          state={square === selected ? "selected" : movable.has(square) ? "movable" : undefined}
          moving={moving?.to === square ? moving : null}
        />
      ))}
      {aimed && <Route className="plan" seat={yourSeat!} path={aimed.path} size={size} />}
      {[...destinations.keys()].map((square) => {
        const { x, y } = centre(square, size);
        return (
          <circle
            key={square}
            className="destination"
            data-seat={yourSeat}
            data-aimed={square === aimedAt || undefined}
            cx={x}
            cy={y}
            r={0.2}
          />
        );
      })}

      {/* One element per square takes all input. It stays in place when pieces move, so that
          someone using the keyboard keeps their position. */}
      {allSquares(size).map((square) => {
        const { x, y } = centre(square, size);
        const name = action(square);
        return (
          <rect
            key={square}
            className="square"
            data-square={square}
            x={x - 0.5}
            y={y - 0.5}
            width={1}
            height={1}
            role={name && "button"}
            aria-label={name}
            aria-pressed={movable.has(square) ? square === selected : undefined}
            tabIndex={name ? 0 : -1}
            onClick={() => choose(square)}
            onKeyDown={(event) => onKeyDown(event, square)}
            onPointerEnter={() => setAimedAt(square)}
            onPointerLeave={() => setAimedAt(null)}
            onFocus={() => setAimedAt(square)}
          />
        );
      })}
    </svg>
  );
}

function Labels({ size }: { size: number }) {
  return (
    <g className="labels" aria-hidden="true">
      {Array.from({ length: size }, (_, index) => (
        <g key={index}>
          <text x={index + 0.5} y={size + 0.38}>
            {COLUMNS[index]}
          </text>
          <text x={-0.38} y={size - index - 0.5}>
            {index + 1}
          </text>
        </g>
      ))}
    </g>
  );
}

function Route(props: { className: string; seat: number; path: string[]; size: number }) {
  const points = props.path.map((square) => centre(square, props.size));
  const start = points[0]!;
  return (
    <g className={props.className} data-seat={props.seat}>
      <polyline points={points.map(({ x, y }) => `${x},${y}`).join(" ")} />
      <circle cx={start.x} cy={start.y} r={0.3} />
    </g>
  );
}

function Piece(props: {
  seat: number;
  square: string;
  size: number;
  state?: "selected" | "movable";
  moving: Move | null;
}) {
  const { seat, square, size, state, moving } = props;
  const element = useRef<SVGGElement>(null);

  useLayoutEffect(() => {
    if (!moving) return;
    const duration = moveDuration(moving);
    const animation = element.current?.animate?.(keyframes(moving.path, size), { duration });
    return () => animation?.cancel();
  }, [moving, size]);

  const { x, y } = centre(square, size);
  return (
    <g transform={`translate(${x} ${y})`}>
      <g ref={element}>
        <g className="piece" data-piece={`${seat}-${square}`} data-state={state}>
          <Peg seat={seat} />
        </g>
      </g>
    </g>
  );
}
