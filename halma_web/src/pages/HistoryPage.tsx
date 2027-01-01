import { useInfiniteQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { useSession } from "../account";
import { http, send } from "../api/client";
import type { components } from "../api/schema";
import { MiniBoard } from "../board/MiniBoard";
import { describe, EMPTY_CORNER } from "../game/seats";
import { YourScore } from "./ScoresPage";
import { TopBar } from "./TopBar";

type YourGame = components["schemas"]["YourGame"];

/** While others are to join or move, look again after this many milliseconds. */
const LOOK_AGAIN = 3000;

const list = new Intl.ListFormat("en");
const date = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

/** The games of your account. */
export function HistoryPage() {
  const { data: session } = useSession();
  return (
    <>
      <title>Your games · Halma</title>
      <TopBar />
      <main className="history">
        <h1>Your games</h1>
        {session?.name && <YourScore name={session.name} />}
        {session?.name && <Games key={session.name} name={session.name} />}
        {session && !session.name && (
          <p>
            <Link to="/login" state={{ from: "/history" }}>
              Log in
            </Link>{" "}
            to see the games of your account. Games that you play as a guest are not listed.
          </p>
        )}
      </main>
    </>
  );
}

function Games({ name }: { name: string }) {
  const { data, error, hasNextPage, fetchNextPage, isFetchingNextPage } =
    useInfiniteQuery({
      queryKey: ["games", name],
      queryFn: ({ pageParam: offset }) =>
        send(http.GET("/api/games", { params: { query: { offset } } })),
      initialPageParam: 0,
      getNextPageParam: (last, pages) =>
        last.more ? pages.reduce((count, page) => count + page.games.length, 0) : undefined,
      refetchInterval: ({ state }) =>
        state.data?.pages.some((page) => page.games.some(waitsForOthers)) ? LOOK_AGAIN : false,
    });

  const problem = error && <p role="alert">{error.message}</p>;
  if (!data) return problem ?? <p>Opening your games…</p>;
  const games = data.pages.flatMap((page) => page.games);
  if (games.length === 0) {
    return (
      <>
        <p>You have not played with this account yet.</p>
        <Link to="/" className="primary">
          New game
        </Link>
      </>
    );
  }
  return (
    <>
      <ul className="games">
        {games.map((entry) => (
          <li key={entry.game.id}>
            <Card {...entry} />
          </li>
        ))}
      </ul>
      {problem}
      {hasNextPage && (
        <button onClick={() => fetchNextPage()} disabled={isFetchingNextPage}>
          Show more
        </button>
      )}
    </>
  );
}

/** You are still in the game, and someone else has to join or move. */
const waitsForOthers = ({ game, seat }: YourGame) =>
  game.status !== "finished" && game.to_move !== seat && game.players[seat - 1]!.active;

function Card({ game, seat, played_at }: YourGame) {
  const opponents = game.players
    .filter((player) => player.seat !== seat && player.name && player.name !== EMPTY_CORNER)
    .map((player) => player.name!);
  const moves = game.turn - 1;

  return (
    <Link
      to={`/games/${game.id}`}
      className="card"
      data-seat={seat}
      data-your-turn={game.to_move === seat || undefined}
    >
      <MiniBoard game={game} />
      <strong>{describe(game, seat).title}</strong>
      <span>{opponents.length ? `against ${list.format(opponents)}` : "Nobody has joined yet"}</span>
      <span>
        {game.size} × {game.size}, {moves} {moves === 1 ? "move" : "moves"}
      </span>
      <time dateTime={played_at}>{date.format(new Date(played_at))}</time>
    </Link>
  );
}
