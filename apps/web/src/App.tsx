import { useEffect, useState } from "react";
import { getHealth, type Health } from "./lib/api";

type State = { kind: "loading" } | { kind: "ok"; health: Health } | { kind: "error"; message: string };

// Phase 1 shell. The landing page, analyzer and reports arrive in Phase 4; until
// then this page shows only what is real: the live status of the API and engine.
export default function App() {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    getHealth()
      .then((health) => setState({ kind: "ok", health }))
      .catch((err: Error) => setState({ kind: "error", message: err.message }));
  }, []);

  return (
    <main className="mx-auto max-w-3xl px-6 py-24">
      <p className="font-mono text-xs uppercase tracking-widest text-neutral-500">Code Slop</p>
      <h1 className="mt-4 text-4xl font-semibold tracking-tight">Your code works. But is it good?</h1>
      <p className="mt-4 text-neutral-600">
        The web interface is under construction. The analysis engine is available today through Python.
      </p>
      <section className="mt-12 border border-neutral-200 p-4 font-mono text-sm" aria-live="polite">
        <h2 className="mb-2 text-neutral-500">API status</h2>
        {state.kind === "loading" && <p>Checking…</p>}
        {state.kind === "error" && <p role="alert">{state.message}</p>}
        {state.kind === "ok" && (
          <dl className="grid grid-cols-[max-content_1fr] gap-x-6 gap-y-1">
            <dt className="text-neutral-500">status</dt>
            <dd>{state.health.status}</dd>
            <dt className="text-neutral-500">engine</dt>
            <dd>{state.health.engine_version}</dd>
            <dt className="text-neutral-500">languages</dt>
            <dd>{state.health.supported_languages.join(", ")}</dd>
          </dl>
        )}
      </section>
    </main>
  );
}
