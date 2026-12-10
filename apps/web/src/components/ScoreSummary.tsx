import { capitalize, formatScore } from "../lib/format";
import type { QualityScore } from "../lib/types";
import { ScoreBar } from "./ScoreBar";

export function ScoreSummary({ score }: { score: QualityScore }) {
  return (
    <section aria-label="Quality score">
      <div className="flex items-baseline gap-3">
        <span className="font-mono text-5xl font-semibold tracking-tight" data-testid="overall-score">
          {formatScore(score.overall)}
        </span>
        <span className="font-mono text-sm text-neutral-500">/ 100 quality score</span>
      </div>
      <p className="mt-2 text-xs text-neutral-500" data-testid="score-bounds">
        {`The lower of the dimension average (${formatScore(score.dimension_average)}) and the issue bound ` +
          `(${formatScore(Math.max(0, 100 - score.issue_density))}: 100 minus ${score.issue_density.toFixed(1)} ` +
          "finding points per 100 lines of code)."}
      </p>
      <dl className="mt-6 grid grid-cols-[8.5rem_1fr_2.5rem] items-center gap-x-4 gap-y-2.5 text-sm">
        {score.dimensions.map((d) => (
          <div key={d.dimension} className="contents">
            <dt className="text-neutral-700">
              {capitalize(d.dimension)}
              <span className="ml-1.5 font-mono text-xs text-neutral-400">×{d.weight.toFixed(2)}</span>
            </dt>
            <dd>
              <ScoreBar value={d.score} label={`${d.dimension} score`} />
            </dd>
            <dd className="text-right font-mono tabular-nums">{Math.round(d.score)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
