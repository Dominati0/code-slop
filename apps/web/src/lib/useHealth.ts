import { useEffect, useState } from "react";
import { getHealth } from "./api";
import type { Health } from "./types";

export type HealthState = { kind: "loading" } | { kind: "ok"; data: Health } | { kind: "error"; message: string };

let cache: Health | null = null;

/** Server status, including whether AI features are configured and where they send code. */
export function useHealth(): HealthState {
  const [state, setState] = useState<HealthState>(cache ? { kind: "ok", data: cache } : { kind: "loading" });
  useEffect(() => {
    if (cache) return;
    let cancelled = false;
    getHealth()
      .then((data) => {
        cache = data;
        if (!cancelled) setState({ kind: "ok", data });
      })
      .catch((err: Error) => !cancelled && setState({ kind: "error", message: err.message }));
    return () => {
      cancelled = true;
    };
  }, []);
  return state;
}

export function resetHealthCache(): void {
  cache = null;
}
