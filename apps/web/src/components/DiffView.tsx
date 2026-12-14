import type { DiffLine } from "../lib/types";

/**
 * Side-by-side diff. Removed lines carry "−" and a coral wash, added lines "+" and a green wash, so the
 * meaning never relies on colour alone. With `context`, unchanged runs collapse to that many lines around
 * each change.
 */
export function DiffView({ diff, context, labels = ["original", "proposed"] }: { diff: DiffLine[]; context?: number; labels?: [string, string] }) {
  const rows = pair(diff);
  if (rows.length === 0) return <p className="text-sm text-muted">Both versions are empty.</p>;
  const shown = context === undefined ? rows.map((r) => r as Row | null) : collapse(rows, context);
  return (
    <div className="cs-scroll overflow-x-auto rounded-md border border-line bg-raised" role="table" aria-label="Side-by-side diff">
      <div role="row" className="grid min-w-[36rem] grid-cols-2 border-b border-line bg-surface font-mono text-[11px] text-faint">
        <span role="columnheader" className="px-3 py-1.5">
          {labels[0]}
        </span>
        <span role="columnheader" className="border-l border-line px-3 py-1.5">
          {labels[1]}
        </span>
      </div>
      {shown.map((row, i) =>
        row === null ? (
          <div role="row" key={i} className="min-w-[36rem] border-y border-line bg-surface px-3 py-0.5 font-mono text-[11px] text-faint">
            ⋯
          </div>
        ) : (
          <div role="row" key={i} className="grid min-w-[36rem] grid-cols-2 font-mono text-xs leading-5">
            <Cell line={row[0]} side="original" />
            <Cell line={row[1]} side="proposed" />
          </div>
        ),
      )}
    </div>
  );
}

type Row = [DiffLine | null, DiffLine | null];

function collapse(rows: Row[], context: number): (Row | null)[] {
  const changed = rows.map(([l, r]) => (l?.kind ?? "equal") !== "equal" || (r?.kind ?? "equal") !== "equal" || !l || !r);
  const keep = rows.map((_, i) => changed.slice(Math.max(0, i - context), i + context + 1).some(Boolean));
  const out: (Row | null)[] = [];
  rows.forEach((row, i) => {
    if (keep[i]) out.push(row);
    else if (out.length === 0 || out[out.length - 1] !== null) out.push(null);
  });
  return out;
}

function Cell({ line, side }: { line: DiffLine | null; side: "original" | "proposed" }) {
  const border = side === "proposed" ? "border-l border-line" : "";
  if (!line) return <span role="cell" className={`${border} bg-surface/60`} />;
  const number = side === "original" ? line.original_line : line.proposed_line;
  const style = line.kind === "removed" ? "bg-slop-soft" : line.kind === "added" ? "bg-clean-soft" : "";
  const mark = line.kind === "added" ? "+" : line.kind === "removed" ? "−" : "";
  const tone = line.kind === "added" ? "text-clean" : line.kind === "removed" ? "text-slop" : "";
  return (
    <span role="cell" className={`${border} ${style} flex min-w-0 whitespace-pre`} data-kind={line.kind}>
      <span className="w-9 shrink-0 select-none pr-2 text-right text-faint">{number}</span>
      <span className={`w-4 shrink-0 select-none text-center ${tone}`}>{mark}</span>
      <span className="pr-3 text-soft">{line.text}</span>
    </span>
  );
}

/** Align a unified diff into rows: runs of removals and additions are paired line by line. */
export function pair(diff: DiffLine[]): Row[] {
  const rows: Row[] = [];
  let removed: DiffLine[] = [];
  let added: DiffLine[] = [];
  const flush = () => {
    for (let i = 0; i < Math.max(removed.length, added.length); i++) rows.push([removed[i] ?? null, added[i] ?? null]);
    removed = [];
    added = [];
  };
  for (const line of diff) {
    if (line.kind === "equal") {
      flush();
      rows.push([line, line]);
    } else if (line.kind === "removed") {
      if (added.length) flush();
      removed.push(line);
    } else {
      added.push(line);
    }
  }
  flush();
  return rows;
}
