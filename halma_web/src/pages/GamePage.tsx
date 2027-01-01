import { useMutation, useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, useParams } from "react-router";
import { as, type Game, http, type LegalMove, send } from "../api/client";
import { Board } from "../board/Board";
import { PegIcon } from "../board/Peg";
import { useSession } from "../account";
import { savedSeat } from "../game/savedSeat";
import { describe, EMPTY_CORNER, nameOf, piecesInCamp, type Settings } from "../game/seats";
import { useGame } from "../game/useGame";
import { TopBar } from "./TopBar";

const NO_MOVES: LegalMove[] = [];

/** Your seat. Only a guest has a token for it. */
type You = { seat: number; token: string | null };

export function GamePage() {
  const id = useParams().id!;
  const guest = useMemo(() => savedSeat(id), [id]);
  const { data: session, isPending } = useSession();
  const account = useQuery({
    queryKey: ["seat", id, session?.name],
    queryFn: () =>
      send(http.GET("/api/games/{game_id}/seat", { params: { path: { game_id: id } } })),
    enabled: !guest && !!session?.name,
    retry: false, // the game may not exist, which the page finds out by itself
  });

  if (!guest && (isPending || account.isLoading)) return <Opening />;
  const seat = account.data?.seat;
  const you = guest ?? (session?.name && seat ? { seat, token: null } : null);
  // A new key starts again with a new game, and when you log in or out
  return <GameView key={`${id} ${you?.seat}`} id={id} you={you} />;
}

function GameView({ id, you }: { id: string; you: You | null }) {
  const yourSeat = you?.seat ?? null;
  const { game, moving, recent, connection } = useGame(id, yourSeat);
  const [selected, setSelected] = useState<string | null>(null);

  const yourTurn = game !== null && you !== null && game.to_move === yourSeat;
  const params = { path: { game_id: id } };
  const legalMoves = useQuery({
    queryKey: ["legal-moves", id, game?.turn],
    queryFn: () => send(http.GET("/api/games/{game_id}/legal-moves", { params })),
    enabled: yourTurn,
    staleTime: Infinity,
  });
  const play = useMutation({
    mutationFn: ({ from, to }: LegalMove) =>
      send(
        http.POST("/api/games/{game_id}/moves", {
          params,
          body: { turn: game!.turn, from, to },
          ...as(you!.token),
        }),
      ),
  });

  if (!game) {
    return connection === "gone" ? <Gone /> : <Opening />;
  }

  const { title, detail } = describe(game, yourSeat);
  const moves = yourTurn && !play.isPending ? (legalMoves.data ?? NO_MOVES) : NO_MOVES;
  const hint = yourTurn && selected ? "Choose a marked square, or another piece." : detail;
  const error = play.error ?? legalMoves.error;

  return (
    <>
      <title>{`${title} · Halma`}</title>
      <TopBar />
      <main className="game">
        <section className="status" aria-live="polite">
          <h1>{title}</h1>
          <p>{hint}</p>
        </section>
        <div className="board-frame">
          <Board
            size={game.size}
            players={game.players}
            yourSeat={yourSeat}
            label="Board"
            moves={moves}
            selected={selected}
            onSelect={setSelected}
            onMove={(move) => {
              setSelected(null);
              play.mutate(move);
            }}
            moving={moving}
            recent={recent}
          />
        </div>
        <section className="side">
          <Players game={game} yourSeat={yourSeat} />
          <LastMove game={game} yourSeat={yourSeat} />
          {error && <p role="alert">{error.message}</p>}
          {connection !== "open" && game.status !== "finished" && (
            <p role="alert">
              {connection === "lost"
                ? "The connection was lost. Trying again…"
                : "The server no longer has this game."}
            </p>
          )}
          <Actions game={game} you={you} />
        </section>
      </main>
    </>
  );
}

function Players({ game, yourSeat }: { game: Game; yourSeat: number | null }) {
  return (
    <ul className="players">
      {game.players.map((player) => {
        const total = player.target.length;
        const arrived = piecesInCamp(player);
        const empty = player.name === EMPTY_CORNER;
        return (
          <li
            key={player.seat}
            data-seat={player.seat}
            data-out={!player.active || undefined}
            aria-current={game.to_move === player.seat || undefined}
          >
            {!empty && <PegIcon seat={player.seat} />}
            <span className="who">{nameOf(player, yourSeat)}</span>
            {!empty && (
              <span className="arrived">
                {player.active ? `${arrived} of ${total} in camp` : "resigned"}
              </span>
            )}
            {player.active && <progress value={arrived} max={total} aria-hidden="true" />}
          </li>
        );
      })}
    </ul>
  );
}

function LastMove({ game, yourSeat }: { game: Game; yourSeat: number | null }) {
  const move = game.last_move;
  if (!move) return null;
  const mover = game.players.find((player) => player.seat === move.seat)!;
  return (
    <p className="last-move">
      Last move: {nameOf(mover, yourSeat)}, {move.path.join(" → ")}
    </p>
  );
}

function Actions({ game, you }: { game: Game; you: You | null }) {
  const [asking, setAsking] = useState(false);
  const resign = useMutation({
    mutationFn: () =>
      send(
        http.POST("/api/games/{game_id}/resign", {
          params: { path: { game_id: game.id } },
          ...as(you!.token),
        }),
      ),
  });

  const playing = game.status === "playing" && game.players[(you?.seat ?? 0) - 1]?.active;
  if (!playing) {
    return (
      <div className="actions">
        <Link to="/" state={settingsOf(game, you)} className="primary">
          New game
        </Link>
      </div>
    );
  }
  if (!asking) {
    return (
      <div className="actions">
        <button onClick={() => setAsking(true)}>Resign</button>
      </div>
    );
  }
  return (
    <div className="actions">
      <p>Resign this game? You cannot come back to it.</p>
      <button className="primary" autoFocus onClick={() => setAsking(false)}>
        Keep playing
      </button>
      <button onClick={() => resign.mutate()} disabled={resign.isPending}>
        Resign
      </button>
      {resign.error && <p role="alert">{resign.error.message}</p>}
    </div>
  );
}

/** The choices that led to this game, to offer them again for the next one. */
function settingsOf(game: Game, you: You | null): Settings | null {
  const opponents = game.players.filter((player) => player.automated).length;
  return you && opponents ? ({ opponents, size: game.size, seat: you.seat } as Settings) : null;
}

const Opening = () => <main className="message">Opening the game…</main>;

function Gone() {
  return (
    <main className="message">
      <title>Game not found · Halma</title>
      <h1>Game not found</h1>
      <p>The server has no game at this address.</p>
      <Link to="/" className="primary">
        New game
      </Link>
    </main>
  );
}
