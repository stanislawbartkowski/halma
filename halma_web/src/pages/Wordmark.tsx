import { Peg } from "../board/Peg";

/** The name, with a piece that leaps over its letters. Halma is Greek for "leap". */
export function Wordmark() {
  return (
    <svg className="wordmark" viewBox="0 0 560 230" role="img" aria-label="Halma">
      <text x="36" y="200">
        halma
      </text>
      <path className="leap" d="M16 176C40 -40 150 -20 190 84C214 -30 290 -30 322 84C360 -20 500 -10 540 176" />
      <g className="leaper">
        <g transform="scale(46)">
          <Peg seat={1} />
        </g>
      </g>
    </svg>
  );
}
