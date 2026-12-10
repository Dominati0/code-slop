// Monaco cannot run in jsdom; tests use a textarea with the same props.
import type { Reveal } from "../components/CodeEditor";

export default function MockEditor({
  value,
  onChange,
  markedLines = [],
  reveal,
}: {
  value: string;
  onChange: (v: string) => void;
  markedLines?: number[];
  reveal?: Reveal | null;
}) {
  return (
    <div>
      <textarea aria-label="Source code" value={value} onChange={(e) => onChange(e.target.value)} />
      <output data-testid="marked-lines">{markedLines.join(",")}</output>
      <output data-testid="revealed-line">{reveal?.line ?? ""}</output>
    </div>
  );
}
