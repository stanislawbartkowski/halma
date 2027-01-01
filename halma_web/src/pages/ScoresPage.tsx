import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { useSession } from "../account";
import type { Game } from "../api/client";
import { http, send } from "../api/client";
import { TopBar } from "./TopBar";

const useScores = () =>
  useQuery({ queryKey: ["scores"], queryFn: () => send(http.GET("/api/scores")) });

/** Everyone who has a rating, the best first. */
export function ScoresPage() {
  const { data: session } = useSession();
  const { data: scores, error } = useScores();
  return (
    <>
      <title>Scores · Halma</title>
      <TopBar />
      <main className="scores">
        <h1>Scores</h1>
        {error && <p role="alert">{error.message}</p>}
        {scores?.length === 0 && <p>No game has counted for the scores yet.</p>}
        {scores && scores.length > 0 && (
          <table>
            <thead>
              <tr>
                <th scope="col">
                  <span className="only-read-out">Place</span>
                </th>
                <th scope="col">Name</th>
                <th scope="col">Rating</th>
                <th scope="col">Won</th>
                <th scope="col">Lost</th>
              </tr>
            </thead>
            <tbody>
              {scores.map(({ place, name, rating, won, lost }) => (
                <tr key={name} aria-current={name === session?.name || undefined}>
                  <td>{place}</td>
                  <th scope="row">{name}</th>
                  <td>{rating}</td>
                  <td>{won}</td>
                  <td>{lost}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="note">
          A game counts when it is over and everyone in it plays with an account, without automated
          players. Everyone starts at 1000. The winner takes points from each of the others, more of
          them from a stronger player.
        </p>
        <Link to="/" className="button">
          New game
        </Link>
      </main>
    </>
  );
}

/** Your own score in one line, with a link to all of them. */
export function YourScore({ name }: { name: string }) {
  const yours = useScores().data?.find((score) => score.name === name);
  return (
    <p>
      {yours && `Your rating is ${yours.rating}, with ${yours.won} won and ${yours.lost} lost. `}
      <Link to="/scores">{yours ? "All scores" : "Scores"}</Link>
    </p>
  );
}

/** What a game that is over did to your rating. Nothing if it does not count for the scores. */
export function RatingChange({ game, yourSeat }: { game: Game; yourSeat: number }) {
  const { data } = useQuery({
    queryKey: ["ratings", game.id],
    queryFn: () =>
      send(http.GET("/api/games/{game_id}/ratings", { params: { path: { game_id: game.id } } })),
    staleTime: Infinity, // later games do not change it
  });
  const yours = data?.find(({ seat }) => seat === yourSeat);
  if (!yours) return null;
  return (
    <p role="status">
      Your rating went from {yours.before} to <strong>{yours.after}</strong>.{" "}
      <Link to="/scores">Scores</Link>
    </p>
  );
}
