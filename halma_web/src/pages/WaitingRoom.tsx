import { useRef, useState } from "react";
import { Link, useLocation } from "react-router";
import { useSession } from "../account";
import type { Game } from "../api/client";
import { PegIcon } from "../board/Peg";
import { SEAT_NAMES } from "../game/seats";
import { useGiveSeatBack, useTakeSeat, type You } from "../game/useYou";

/** Before the game starts: the link to invite people with or, for them, the seats to choose from. */
export function WaitingRoom({ game, you }: { game: Game; you: You | null }) {
  const { data: session } = useSession();
  const here = { from: useLocation().pathname };
  const take = useTakeSeat(game.id);
  const giveBack = useGiveSeatBack(game.id, you);
  const busy = take.isPending || giveBack.isPending;
  const error = take.error ?? giveBack.error;
  const automated = game.players.find((player) => player.automated);
  const openSeats = game.players.filter((player) => player.name === null);

  return (
    <div className="waiting">
      {you && <InvitationLink />}
      <div className="actions">
        {openSeats.map(({ seat }) => (
          <button
            key={seat}
            className={you ? undefined : "primary seat"}
            disabled={busy}
            onClick={() =>
              take.mutate(you ? { seat, automated: true, like: automated } : { seat, automated: false })
            }
          >
            {you ? (
              `Let the computer play ${SEAT_NAMES[seat - 1]}`
            ) : (
              <>
                <PegIcon seat={seat} />
                Play as {SEAT_NAMES[seat - 1]}
              </>
            )}
          </button>
        ))}
        {you && (
          <button disabled={busy} onClick={() => giveBack.mutate()}>
            Leave
          </button>
        )}
      </div>
      {!you && session && !session.name && (
        <p className="note">
          To play under your own name,{" "}
          <Link to="/login" state={here}>
            log in
          </Link>{" "}
          first.
          {!automated &&
            " If everyone does, the game counts for the scores."}
        </p>
      )}
      {error && <p role="alert">{error.message}</p>}
    </div>
  );
}

function InvitationLink() {
  const field = useRef<HTMLInputElement>(null);
  const [copied, setCopied] = useState(false);

  function copy() {
    field.current!.select();
    // navigator.clipboard is missing without HTTPS, as in a home network
    setCopied(document.execCommand("copy"));
  }

  return (
    <div className="invitation">
      <label>
        Link to this game
        <input
          ref={field}
          readOnly
          value={window.location.href}
          onFocus={(event) => event.currentTarget.select()}
        />
      </label>
      <button className="primary" onClick={copy}>
        Copy link
      </button>
      <p className="note" role="status">
        {copied && "Copied. Send it to the people you want to play with."}
      </p>
      <p className="note">
        <OnlyHere />
      </p>
    </div>
  );
}

/** A warning if nobody on another device could open a link to this page. */
export function OnlyHere() {
  const { hostname, host } = window.location;
  if (!["localhost", "127.0.0.1", "[::1]"].includes(hostname)) return null;
  return (
    <>
      Links to {host} work only on this computer. To play with someone on another device, start the
      server with <code>--host 0.0.0.0</code>, and open Halma at the address that this computer has
      in your network.
    </>
  );
}
