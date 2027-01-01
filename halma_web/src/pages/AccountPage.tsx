import type { FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { type Credentials, useLogin } from "../account";
import { TopBar } from "./TopBar";

/** The form to log in, or to create an account. */
export function AccountPage({ isNew }: { isNew: boolean }) {
  const state = useLocation().state as { from?: string } | null;
  const navigate = useNavigate();
  const login = useLogin(isNew);
  const title = isNew ? "Create account" : "Log in";

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget)) as Credentials;
    login.mutate(fields, { onSuccess: () => navigate(state?.from ?? "/", { replace: true }) });
  }

  return (
    <>
      <title>{`${title} · Halma`}</title>
      <TopBar />
      <main className="account-page">
        <h1>{title}</h1>
        <p className="lead">
          {isNew
            ? "With an account you play under your own name, and can go on with your games in " +
              "another browser."
            : "Go on with the games of your account in this browser."}
        </p>
        <form onSubmit={submit}>
          <label>
            Name
            <input
              name="name"
              autoComplete="username"
              autoCapitalize="none"
              required
              maxLength={40}
              autoFocus
            />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              autoComplete={isNew ? "new-password" : "current-password"}
              required
              minLength={isNew ? 8 : undefined}
              maxLength={200}
              aria-describedby={isNew ? "password-rule" : undefined}
            />
          </label>
          {isNew && (
            <p className="note" id="password-rule">
              At least 8 characters. Do not reuse an important password: this server has no encrypted
              connection.
            </p>
          )}
          {login.error && <p role="alert">{login.error.message}</p>}
          <button className="primary" disabled={login.isPending}>
            {title}
          </button>
        </form>
        <p>
          {isNew ? "Already have an account? " : "New here? "}
          <Link to={isNew ? "/login" : "/register"} state={state} replace>
            {isNew ? "Log in" : "Create account"}
          </Link>
        </p>
      </main>
    </>
  );
}
