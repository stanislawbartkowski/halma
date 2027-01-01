import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { http, send } from "./api/client";

const SESSION = ["session"];

/** Who you are logged in as. The name is null for a guest. */
export const useSession = () =>
  useQuery({
    queryKey: SESSION,
    queryFn: () => send(http.GET("/api/session")),
    staleTime: 60_000,
  });

export type Credentials = { name: string; password: string };

/** Log in, after creating the account if it is new. */
export function useLogin(isNew: boolean) {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: (body: Credentials) =>
      send(isNew ? http.POST("/api/accounts", { body }) : http.POST("/api/session", { body })),
    onSuccess: (session) => queries.setQueryData(SESSION, session),
  });
}

export function useLogout() {
  const queries = useQueryClient();
  return useMutation({
    mutationFn: () => send(http.DELETE("/api/session")),
    onSuccess: () => queries.setQueryData(SESSION, { name: null }),
  });
}
