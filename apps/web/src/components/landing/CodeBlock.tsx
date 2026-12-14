// A read-only code view for the landing page: a tiny Python highlighter (keywords, strings, comments,
// numbers), line numbers, and per-line marks in the issue (coral) or improvement (green) colour.
import type { ReactNode } from "react";

const KEYWORDS = new Set(
  "def return if else elif for in not and or is try except finally with as class import from pass continue break while lambda yield None True False raise".split(" "),
);
const BUILTINS = new Set("str set len range open bool int list dict max min sorted join".split(" "));
const TOKEN = /(#.*$)|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)|(\s+)|(.)/g;

export function highlight(line: string): ReactNode[] {
  const out: ReactNode[] = [];
  let m: RegExpExecArray | null;
  let i = 0;
  TOKEN.lastIndex = 0;
  while ((m = TOKEN.exec(line)) !== null) {
    const [text, comment, string, number, word] = m;
    const k = i++;
    if (comment) out.push(<span key={k} className="italic text-faint">{text}</span>);
    else if (string) out.push(<span key={k} className="text-[#5f6b52] dark:text-[#a9b69a]">{text}</span>);
    else if (number) out.push(<span key={k} className="text-[#8a5a2b] dark:text-[#d6a774]">{text}</span>);
    else if (word && KEYWORDS.has(word)) out.push(<span key={k} className="font-semibold text-fg">{text}</span>);
    else if (word && BUILTINS.has(word)) out.push(<span key={k} className="text-soft">{text}</span>);
    else out.push(<span key={k}>{text}</span>);
    if (text.length === 0) break;
  }
  return out;
}

export type Mark = "slop" | "clean";

interface Props {
  source: string;
  marks?: Map<number, Mark>;
  notes?: Map<number, string>;
  /** Lines appear marked only once this is true (for the reveal transition). */
  show?: boolean;
  /** ms between each marked line appearing. */
  stagger?: number;
  className?: string;
  dense?: boolean;
}

export function CodeBlock({ source, marks, notes, show = true, stagger = 60, className = "", dense = false }: Props) {
  const lines = source.split("\n");
  let order = 0;
  return (
    <pre className={`cs-scroll overflow-x-auto font-mono ${dense ? "text-[11.5px] leading-[19px]" : "text-[12.5px] leading-[21px]"} ${className}`}>
      <code className="block min-w-max py-3">
        {lines.map((line, idx) => {
          const n = idx + 1;
          const mark = marks?.get(n);
          const note = notes?.get(n);
          const delay = mark ? order++ * stagger : 0;
          const on = Boolean(mark && show);
          return (
            <span key={n} className="relative flex pr-4">
              <span
                className={`absolute inset-0 transition-opacity duration-500 ${mark === "slop" ? "bg-slop-soft" : mark === "clean" ? "bg-clean-soft" : ""} ${on ? "opacity-100" : "opacity-0"}`}
                style={{ transitionDelay: `${delay}ms` }}
                aria-hidden
              />
              <span
                className={`absolute left-0 top-0 h-full w-[2px] transition-opacity duration-500 ${mark === "slop" ? "bg-slop" : mark === "clean" ? "bg-clean" : ""} ${on ? "opacity-100" : "opacity-0"}`}
                style={{ transitionDelay: `${delay}ms` }}
                aria-hidden
              />
              <span className="relative w-10 shrink-0 select-none pr-4 text-right text-faint/70">{n}</span>
              <span className="relative whitespace-pre text-soft">{line.length ? highlight(line) : " "}</span>
              {note && (
                <span
                  className={`relative ml-6 hidden self-center whitespace-nowrap font-sans text-[10.5px] transition-opacity duration-500 sm:inline ${mark === "clean" ? "text-clean" : "text-slop"} ${on ? "opacity-100" : "opacity-0"}`}
                  style={{ transitionDelay: `${delay + 120}ms` }}
                >
                  ← {note}
                </span>
              )}
            </span>
          );
        })}
      </code>
    </pre>
  );
}
