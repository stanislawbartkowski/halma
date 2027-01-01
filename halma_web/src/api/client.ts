import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type Game = components["schemas"]["GameOut"];
export type Player = components["schemas"]["PlayerOut"];
export type Move = components["schemas"]["MoveOut"];
export type LegalMove = components["schemas"]["PathOut"];

export const http = createClient<paths>({
  baseUrl: window.location.origin,
  // Looked up on every call, so that tests can replace it
  fetch: (request) => window.fetch(request),
});

/** The data of a response. A refusal or a lost connection becomes an Error that can be shown. */
export async function send<T>(
  request: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  let answer;
  try {
    answer = await request;
  } catch {
    throw new Error("Cannot reach the Halma server. Check that it is running, then try again.");
  }
  if (answer.response.ok) return answer.data as T; // there is none after logging out
  const { detail } = (answer.error ?? {}) as { detail?: unknown };
  throw new Error(
    typeof detail === "string" ? detail : `The server had a problem (${answer.response.status}).`,
  );
}

/** Options for a request in your seat. Without a token, the login cookie tells whose seat it is. */
export const as = (token: string | null) =>
  token ? { headers: { Authorization: `Bearer ${token}` } } : {};
