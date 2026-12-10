import type { DiffLine } from "../lib/types";

/** Side-by-side diff. Removed lines are struck through and added lines bold, so meaning never relies on colour. */
export function DiffView({ diff }: { diff: DiffLine[] }) {
  const rows = pair(diff);
  if (rows.length === 0) return <p className="text-sm text-neutral-600">Both versions are empty.</p>;
  return (
    <div className="overflow-x-auto border border-neutral-200" role="table" aria-label="Side-by-side diff">
      <div role="row" className="grid grid-cols-2 border-b border-neutral-200 bg-neutral-50 font-mono text-xs text-neutral-500">
        <span role="columnheader" className="px-3 py-1">original</span>
        <span role="columnheader" className="border-l border-neutral-200 px-3 py-1">proposed</span>
      </div>
      {rows.map(([left, right], i) => (
        <div role="row" key={i} className="grid grid-cols-2 font-mono text-xs leading-5">
          <Cell line={left} side="original" />
          <Cell line={right} side="proposed" />
        </div>
      ))}
    </div>
  );
}

function Cell({ line, side }: { line: DiffLine | null; side: "original" | "proposed" }) {
  const border = side === "proposed" ? "border-l border-neutral-200" : "";
  if (!line) return <span role="cell" className={`${border} bg-neutral-50`} />;
  const number = side === "original" ? line.original_line : line.proposed_line;
  const changed = line.kind !== "equal";
  const style =
    line.kind === "removed" ? "bg-neutral-100 line-through decoration-neutral-400" : line.kind === "added" ? "bg-neutral-100 font-semibold" : "";
  return (
    <span role="cell" className={`${border} ${style} flex min-w-0 whitespace-pre`} data-kind={line.kind}>
      <span className="w-10 shrink-0 select-none pr-2 text-right text-neutral-400">{number}</span>
      <span className="w-3 shrink-0 select-none text-neutral-500">{changed ? (line.kind === "added" ? "+" : "−") : ""}</span>
      <span className="pr-3">{line.text}</span>
    </span>
  );
}

/** Align a unified diff into rows: runs of removals and additions are paired line by line. */
export function pair(diff: DiffLine[]): [DiffLine | null, DiffLine | null][] {
  const rows: [DiffLine | null, DiffLine | null][] = [];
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
