// Monaco cannot run in jsdom; tests use a textarea with the same props.
import type { Reveal } from "../components/CodeEditor";

export default function MockEditor({
  value,
  onChange,
  markedLines = [],
  reveal,
  ariaLabel = "Source code",
  language = "python",
}: {
  value: string;
  onChange: (v: string) => void;
  markedLines?: number[];
  reveal?: Reveal | null;
  ariaLabel?: string;
  language?: string;
}) {
  return (
    <div>
      <textarea aria-label={ariaLabel} value={value} onChange={(e) => onChange(e.target.value)} />
      <output data-testid="marked-lines">{markedLines.join(",")}</output>
      <output data-testid="revealed-line">{reveal?.line ?? ""}</output>
      <output data-testid="editor-language">{language}</output>
    </div>
  );
}
