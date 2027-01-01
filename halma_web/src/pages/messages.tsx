import { Link } from "react-router";

export const Opening = () => <main className="message">Opening the game…</main>;

export function Gone() {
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
