import type { Player } from "../api/client";
import { PegIcon } from "../board/Peg";
import { EMPTY_CORNER, nameOf, piecesInCamp } from "../game/seats";
import { useHowItPlays } from "../game/strategies";

/** Who plays, and how far they are. The current one is highlighted. */
export function Players(props: {
  players: Player[];
  yourSeat: number | null;
  current: number | null;
}) {
  const howItPlays = useHowItPlays();
  return (
    <ul className="players">
      {props.players.map((player) => {
        const total = player.target.length;
        const arrived = piecesInCamp(player);
        const empty = player.name === EMPTY_CORNER;
        return (
          <li
            key={player.seat}
            data-seat={player.seat}
            data-out={!player.active || undefined}
            aria-current={props.current === player.seat || undefined}
          >
            {!empty && <PegIcon seat={player.seat} />}
            <span className="who">
              {nameOf(player, props.yourSeat)}
              {player.automated && <small> {howItPlays(player)}</small>}
            </span>
            {!empty && player.name && (
              <span className="arrived">
                {player.active ? `${arrived} of ${total} in camp` : "resigned"}
              </span>
            )}
            {player.active && player.name && (
              <progress value={arrived} max={total} aria-hidden="true" />
            )}
          </li>
        );
      })}
    </ul>
  );
}
