import { useQuery } from "@tanstack/react-query";
import { useEffect, useEffectEvent, useMemo, useState } from "react";
import { Link, useParams } from "react-router";
import { http, send } from "../api/client";
import { Board } from "../board/Board";
import { moveDuration } from "../board/motion";
import { type Frame, frames, type Replay } from "../game/replay";
import { describe, nameOf } from "../game/seats";
import { useYou } from "../game/useYou";
import { Gone, Opening } from "./messages";
import { Players } from "./Players";
import { TopBar } from "./TopBar";

/** Between two moves, in milliseconds. */
const PAUSE = 500;

export function ReplayPage() {
  const id = useParams().id!;
  const { you, isPending } = useYou(id);
  const replay = useQuery({
    queryKey: ["replay", id],
    queryFn: () =>
      send(http.GET("/api/games/{game_id}/replay", { params: { path: { game_id: id } } })),
    retry: false,
  });

  if (replay.isPending || isPending) return <Opening />;
  if (!replay.data) return <Gone />;
  return <ReplayView key={id} replay={replay.data} yourSeat={you?.seat ?? null} />;
}

function ReplayView({ replay, yourSeat }: { replay: Replay; yourSeat: number | null }) {
  const { game } = replay;
  const all = useMemo(() => frames(replay), [replay]);
  const last = all.length - 1;
  const [{ index, animated }, setPlace] = useState({ index: 0, animated: false });
  const [playing, setPlaying] = useState(false);
  const frame = all[index]!;
  const move = frame.by?.move ?? null;

  /** Only a step forward is animated. */
  const goTo = (next: number, animated = false) => {
    if (next >= 0 && next <= last) setPlace({ index: next, animated });
  };
  const jump = (next: number) => {
    setPlaying(false);
    goTo(next);
  };
  const step = (by: 1 | -1) => {
    setPlaying(false);
    goTo(index + by, by === 1);
  };

  useEffect(() => {
    if (!playing) return;
    if (index === last) return setPlaying(false);
    const wait = (animated && move ? moveDuration(move) : 0) + PAUSE;
    const timer = setTimeout(() => setPlace({ index: index + 1, animated: true }), wait);
    return () => clearTimeout(timer);
  }, [playing, index, last, animated, move]);

  const onKeyDown = useEffectEvent((event: KeyboardEvent) => {
    if (event.target instanceof HTMLInputElement) return; // the slider has its own keys
    if (event.key === "ArrowRight") step(1);
    if (event.key === "ArrowLeft") step(-1);
  });
  useEffect(() => {
    const listener = (event: KeyboardEvent) => onKeyDown(event);
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, []);

  function playOrPause() {
    if (!playing && index === last) goTo(0);
    setPlaying(!playing);
  }

  const { title, detail } = caption(frame, all[last]!.moves, yourSeat);
  const result = index === last && game.result ? describe(game, yourSeat) : null;

  return (
    <>
      <title>Replay · Halma</title>
      <TopBar />
      <main className="game replay">
        <section className="status" aria-live={playing ? "off" : "polite"}>
          <h1>{title}</h1>
          <p>
            {detail}
            {result && ` ${result.title}.`}
          </p>
        </section>
        <div className="board-frame">
          <Board
            size={game.size}
            players={frame.players}
            yourSeat={yourSeat}
            label="Board"
            moving={animated ? move : null}
            recent={move ? [move] : []}
          />
        </div>
        <section className="side">
          <div className="controls">
            <input
              type="range"
              aria-label="Place in the game"
              aria-valuetext={title}
              max={last}
              value={index}
              onChange={(event) => jump(event.target.valueAsNumber)}
            />
            <Control
              name="Start"
              icon="M6 5V19M18 5L11 12L18 19"
              disabled={index === 0}
              onClick={() => jump(0)}
            />
            <Control
              name="Back"
              icon="M15 5L8 12L15 19"
              disabled={index === 0}
              onClick={() => step(-1)}
            />
            <Control
              name={playing ? "Pause" : "Play"}
              icon={playing ? "M8 5V19M16 5V19" : "M7 4L19 12L7 20Z"}
              disabled={last === 0}
              onClick={playOrPause}
              main
            />
            <Control
              name="Forward"
              icon="M9 5L16 12L9 19"
              disabled={index === last}
              onClick={() => step(1)}
            />
            <Control
              name="End"
              icon="M18 5V19M6 5L13 12L6 19"
              disabled={index === last}
              onClick={() => jump(last)}
            />
          </div>
          <Players players={frame.players} yourSeat={yourSeat} current={frame.by?.seat ?? null} />
          <div className="actions">
            <Link to={`/games/${game.id}`} className="button">
              Back to the game
            </Link>
          </div>
        </section>
      </main>
    </>
  );
}

function caption({ players, by, moves }: Frame, total: number, yourSeat: number | null) {
  if (!by) return { title: "The start", detail: `${total} ${total === 1 ? "move" : "moves"} to come.` };
  const name = nameOf(players.find((player) => player.seat === by.seat)!, yourSeat);
  if (!by.move) return { title: `${name} resigned`, detail: `After move ${moves} of ${total}.` };
  return { title: `Move ${moves} of ${total}`, detail: `${name}: ${by.move.path.join(" → ")}.` };
}

function Control(props: {
  name: string;
  icon: string;
  disabled: boolean;
  onClick: () => void;
  main?: boolean;
}) {
  return (
    <button
      className={props.main ? "primary" : undefined}
      aria-label={props.name}
      title={props.name}
      disabled={props.disabled}
      onClick={props.onClick}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d={props.icon} />
      </svg>
    </button>
  );
}
