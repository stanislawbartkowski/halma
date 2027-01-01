import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { useSession } from "../account";
import { http, send } from "../api/client";
import { savedSeat } from "./savedSeat";

/** Your seat. Only a guest has a token for it. */
export type You = { seat: number; token: string | null };

/** Your seat in a game, as a guest or through your account. Null if you are not playing in it. */
export function useYou(id: string): { you: You | null; isPending: boolean } {
  const guest = useMemo(() => savedSeat(id), [id]);
  const session = useSession();
  const name = session.data?.name;
  const account = useQuery({
    queryKey: ["seat", id, name],
    queryFn: () =>
      send(http.GET("/api/games/{game_id}/seat", { params: { path: { game_id: id } } })),
    enabled: !guest && !!name,
    retry: false, // the game may not exist, which the page finds out by itself
  });

  if (guest) return { you: guest, isPending: false };
  const seat = name ? account.data?.seat : null;
  return {
    you: seat ? { seat, token: null } : null,
    isPending: session.isPending || account.isLoading,
  };
}
