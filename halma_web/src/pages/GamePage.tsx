import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";
import { as, type Game, http, type LegalMove, send } from "../api/client";
import { Board } from "../board/Board";
import { describe, nameOf, settingsOf } from "../game/seats";
import { useGame } from "../game/useGame";
import { useYou, type You } from "../game/useYou";
import { Gone, Opening } from "./messages";
import { Players } from "./Players";
import { RatingChange } from "./ScoresPage";
import { TopBar } from "./TopBar";
import { WaitingRoom } from "./WaitingRoom";

const NO_MOVES: LegalMove[] = [];

export function GamePage() {
  const id = useParams().id!;
  const { you, isPending } = useYou(id);
  if (isPending) return <Opening />;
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
      <main className="game" data-status={game.status}>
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
          {game.status === "waiting" && <WaitingRoom game={game} you={you} />}
          <Players players={game.players} yourSeat={yourSeat} current={game.to_move} />
          <LastMove game={game} yourSeat={yourSeat} />
          {game.status === "finished" && you && !you.token && (
            <RatingChange game={game} yourSeat={you.seat} />
          )}
          {error && <p role="alert">{error.message}</p>}
          {connection !== "open" && game.status !== "finished" && (
            <p role="alert">
              {connection === "lost"
                ? "The connection was lost. Trying again…"
                : "The server no longer has this game."}
            </p>
          )}
          {game.status !== "waiting" && <Actions game={game} you={you} />}
        </section>
      </main>
    </>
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
        <Link to="/" state={settingsOf(game, you?.seat ?? null)} className="primary">
          New game
        </Link>
        {game.turn > 1 && (
          <Link to={`/games/${game.id}/replay`} className="button">
            Replay
          </Link>
        )}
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
