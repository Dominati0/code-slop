// Reads the engine's Big-O notation (codeslop_engine.complexity.format_order): O(1), O(log n), O(n),
// O(n log n), O(n^2), O(n^2 log n), ... Anything else (including "unknown") is null.
export interface Order {
  degree: number;
  log: number;
}

export function parseOrder(notation: string | null | undefined): Order | null {
  if (!notation) return null;
  const m = /^O\((.*)\)$/.exec(notation.trim());
  if (!m) return null;
  const body = m[1].trim();
  if (body === "1") return { degree: 0, log: 0 };
  let degree = 0;
  let log = 0;
  const deg = /(?:^|\s)n(?:\^(\d+))?(?=\s|$)/.exec(body);
  if (deg) degree = deg[1] ? Number(deg[1]) : 1;
  const lg = /log(?:\^(\d+))?\s+n/.exec(body);
  if (lg) log = lg[1] ? Number(lg[1]) : 1;
  if (!deg && !lg) return null;
  return { degree, log };
}

/** The common growth classes, in order, for drawing a scale. */
export const GROWTH_SCALE = ["O(1)", "O(log n)", "O(n)", "O(n log n)", "O(n^2)", "O(n^3)"] as const;

/** Position on GROWTH_SCALE (fractional between steps, capped at the last step). */
export function scalePosition(order: Order): number {
  const steps: [number, Order][] = [
    [0, { degree: 0, log: 0 }],
    [1, { degree: 0, log: 1 }],
    [2, { degree: 1, log: 0 }],
    [3, { degree: 1, log: 1 }],
    [4, { degree: 2, log: 0 }],
    [5, { degree: 3, log: 0 }],
  ];
  const exact = steps.find(([, o]) => o.degree === order.degree && o.log === order.log);
  if (exact) return exact[0];
  if (order.degree >= 3) return 5;
  if (order.degree === 2) return 4.5; // n^2 log n
  return order.degree * 2 + 1.5; // log^k n, n log^k n

}

/** Quadratic and worse is where an input of 10,000 starts to hurt: drawn in the "issue" colour. */
export function isSuperlinear(order: Order): boolean {
  return order.degree >= 2;
}

export function growthName(order: Order): string {
  const { degree, log } = order;
  if (degree === 0 && log === 0) return "constant";
  if (degree === 0) return "logarithmic";
  if (degree === 1 && log === 0) return "linear";
  if (degree === 1) return "linearithmic";
  if (degree === 2 && log === 0) return "quadratic";
  if (degree === 3 && log === 0) return "cubic";
  return "polynomial";
}

/** Rough operation count for n, for "what this means at n = 10,000". */
export function operations(order: Order, n: number): number {
  return n ** order.degree * Math.max(1, Math.log2(n)) ** order.log;
}

export function formatNotation(notation: string): string {
  return notation.replace(/\^(\d+)/g, (_, d: string) => String.fromCharCode(...[...d].map((c) => "⁰¹²³⁴⁵⁶⁷⁸⁹".charCodeAt(Number(c)))));
}
