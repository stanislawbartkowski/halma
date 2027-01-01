import { useQuery } from "@tanstack/react-query";
import { http, type Player, send } from "../api/client";

/** How automated players can play. The server finds these, so a new one needs no change here. */
export const useStrategies = () =>
  useQuery({
    queryKey: ["strategies"],
    queryFn: () => send(http.GET("/api/strategies")),
    staleTime: Infinity,
  }).data ?? [];

export const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** Such as "Rival, hard". Null for a person. */
export function useHowItPlays(): (player: Player) => string | null {
  const strategies = useStrategies();
  return ({ strategy, level }) => {
    const title = strategies.find(({ id }) => id === strategy)?.title;
    return title ? `${title}, ${level}` : null;
  };
}
