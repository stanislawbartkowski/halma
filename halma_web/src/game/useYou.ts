import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSession } from "../account";
import { as, http, type Player, send } from "../api/client";
import { saveSeat, useSavedSeat } from "./savedSeat";
import { SEAT_NAMES } from "./seats";

/** Your seat. Only a guest has a token for it. */
export type You = { seat: number; token: string | null };

const seatKey = (id: string, name: string | null | undefined) => ["seat", id, name];

/** Your seat in a game, as a guest or through your account. Null if you are not playing in it. */
export function useYou(id: string): { you: You | null; isPending: boolean } {
  const guest = useSavedSeat(id);
  const session = useSession();
  const name = session.data?.name;
  const account = useQuery({
    queryKey: seatKey(id, name),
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

/** Take an open seat for yourself, or for an automated player that plays like the given one. */
export function useTakeSeat(id: string) {
  const queries = useQueryClient();
  const name = useSession().data?.name;
  return useMutation({
    mutationFn: ({ seat, automated, like }: { seat: number; automated: boolean; like?: Player }) =>
      send(
        http.POST("/api/games/{game_id}/players", {
          params: { path: { game_id: id } },
          body: {
            name: SEAT_NAMES[seat - 1]!,
            automated,
            seat,
            strategy: like?.strategy,
            level: like?.level,
          },
        }),
      ),
    onSuccess: ({ seat, token }, { automated }) => {
      if (automated) return;
      if (token) saveSeat(id, { seat, token });
      else queries.setQueryData(seatKey(id, name), { seat });
    },
  });
}

/** Give your seat back before the game starts. */
export function useGiveSeatBack(id: string, you: You | null) {
  const queries = useQueryClient();
  const name = useSession().data?.name;
  return useMutation({
    mutationFn: () =>
      send(
        http.DELETE("/api/games/{game_id}/seat", {
          params: { path: { game_id: id } },
          ...as(you!.token),
        }),
      ),
    onSuccess: () => {
      if (you!.token) saveSeat(id, null);
      else queries.setQueryData(seatKey(id, name), { seat: null });
    },
  });
}
