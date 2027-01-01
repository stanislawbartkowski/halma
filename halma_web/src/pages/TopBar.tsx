import { Link, useLocation } from "react-router";
import { useLogout, useSession } from "../account";

/** The link to the first page and your account. The first page already shows the name large. */
export function TopBar({ withName = true }: { withName?: boolean }) {
  const { data: session } = useSession();
  const logout = useLogout();
  const here = { from: useLocation().pathname };

  return (
    <header className="top">
      {withName && (
        <Link to="/" className="name">
          halma
        </Link>
      )}
      {session && (
        <nav className="account" aria-label="Account">
          {session.name ? (
            <>
              <Link to="/history">Your games</Link>
              <Link to="/scores" className="scores-link">
                Scores
              </Link>
              <span className="user">{session.name}</span>
              <button onClick={() => logout.mutate()} disabled={logout.isPending}>
                Log out
              </button>
            </>
          ) : (
            <>
              <Link to="/login" state={here}>
                Log in
              </Link>
              <Link to="/register" state={here}>
                Create account
              </Link>
            </>
          )}
        </nav>
      )}
    </header>
  );
}
