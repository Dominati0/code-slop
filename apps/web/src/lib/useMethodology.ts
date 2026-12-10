import { useEffect, useState } from "react";
import { getMethodology } from "./api";
import type { Methodology } from "./types";

export type MethodologyState =
  | { kind: "loading" }
  | { kind: "ok"; data: Methodology }
  | { kind: "error"; message: string };

let cache: Methodology | null = null;

/** The scoring methodology and rule catalogue, served by the engine through the API. */
export function useMethodology(): MethodologyState {
  const [state, setState] = useState<MethodologyState>(cache ? { kind: "ok", data: cache } : { kind: "loading" });
  useEffect(() => {
    if (cache) return;
    let cancelled = false;
    getMethodology()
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

export function resetMethodologyCache(): void {
  cache = null;
}
