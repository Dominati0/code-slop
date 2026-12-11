// Talks to the in-browser engine worker (static build only). Same answers as the HTTP API.
import type { EngineRequest, EngineResponse } from "./worker";

export class EngineCallError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
  }
}

let worker: Worker | null = null;
let nextId = 1;
const pending = new Map<number, { resolve: (v: unknown) => void; reject: (e: Error) => void }>();

function getWorker(): Worker {
  if (!worker) {
    worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    worker.onmessage = (event: MessageEvent<EngineResponse>) => {
      const reply = event.data;
      const waiter = pending.get(reply.id);
      if (!waiter) return;
      pending.delete(reply.id);
      if (reply.ok) waiter.resolve(reply.body);
      else waiter.reject(new EngineCallError(reply.detail, reply.status));
    };
    worker.onerror = (event) => {
      const error = new EngineCallError(`The in-browser engine could not start: ${event.message || "unknown error"}`);
      for (const waiter of pending.values()) waiter.reject(error);
      pending.clear();
      worker = null;
    };
  }
  return worker;
}

export function callEngine<T>(method: EngineRequest["method"], ...args: (string | null)[]): Promise<T> {
  const id = nextId++;
  return new Promise<T>((resolve, reject) => {
    pending.set(id, { resolve: resolve as (v: unknown) => void, reject });
    getWorker().postMessage({ id, method, args } satisfies EngineRequest);
  });
}
