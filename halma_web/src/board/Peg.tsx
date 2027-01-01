/** The same marks as in the terminal game (o x + #), so that colour is never the only difference. */
const MARKS: Record<number, string> = {
  1: "M-.13 0a.13 .13 0 1 0 .26 0a.13 .13 0 1 0 -.26 0",
  2: "M-.11 -.11L.11 .11M.11 -.11L-.11 .11",
  3: "M0 -.15V.15M-.15 0H.15",
  4: "M-.06 -.15V.15M.06 -.15V.15M-.15 -.06H.15M-.15 .06H.15",
};

/** A piece seen from above, drawn around 0,0 in a square of 1 by 1. */
export function Peg({ seat }: { seat: number }) {
  return (
    <g className="peg" data-seat={seat}>
      <circle className="peg-shadow" cx={0.03} cy={0.07} r={0.4} />
      <circle className="peg-base" r={0.4} />
      <circle className="peg-top" r={0.33} />
      <path className="peg-mark" d={MARKS[seat]} />
    </g>
  );
}

export function PegIcon({ seat }: { seat: number }) {
  return (
    <svg className="peg-icon" viewBox="-.5 -.5 1 1" aria-hidden="true">
      <Peg seat={seat} />
    </svg>
  );
}
