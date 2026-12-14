import { Eye, EyeOff, GraduationCap } from "lucide-react";
import { useEffect, useState } from "react";
import { getLessons } from "../../lib/api";
import type { AnalysisReport, Language, Lesson, LessonLanguage } from "../../lib/types";
import { Spark } from "../ui/Spark";
import { EmptyNote } from "./IssuesTab";

const WORDS = {
  en: { idea: "The idea", task: "Exercise", show: "Show answer", hide: "Hide answer", yours: "In your code", intro: "One idea and one small exercise per kind of finding. Try the exercise before opening the answer." },
  id: { idea: "Konsep", task: "Latihan", show: "Lihat jawaban", hide: "Sembunyikan", yours: "Di kodemu", intro: "Satu konsep dan satu latihan untuk setiap jenis temuan. Kerjakan latihannya dulu sebelum membuka jawaban." },
};

export function defaultLessonLanguage(): LessonLanguage {
  return typeof navigator !== "undefined" && navigator.language?.toLowerCase().startsWith("id") ? "id" : "en";
}

/** Learning mode (`--learn`): the concept behind each finding, with an exercise, in English or Indonesian. */
export function LearnTab({ report, lang, onLang, onReveal }: { report: AnalysisReport; lang: LessonLanguage; onLang: (l: LessonLanguage) => void; onReveal: (line: number) => void }) {
  const ruleIds = [...new Set(report.findings.map((f) => f.rule_id))];
  const key = `${report.language}|${lang}|${ruleIds.join(",")}`;
  const [state, setState] = useState<{ key: string; lessons?: Lesson[]; error?: string } | null>(null);

  useEffect(() => {
    if (ruleIds.length === 0) return;
    let cancelled = false;
    getLessons(ruleIds, report.language as Language, lang)
      .then((lessons) => !cancelled && setState({ key, lessons }))
      .catch((err: Error) => !cancelled && setState({ key, error: err.message }));
    return () => {
      cancelled = true;
    };
    // key captures every input
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  if (ruleIds.length === 0) return <EmptyNote title="Nothing to learn from this file">No findings, so no lessons. Well done.</EmptyNote>;
  const w = WORDS[lang];
  const current = state?.key === key ? state : null;
  const linesByRule = new Map<string, number[]>();
  for (const f of report.findings) linesByRule.set(f.rule_id, [...(linesByRule.get(f.rule_id) ?? []), f.location.line]);
  const names = new Map(report.findings.map((f) => [f.rule_id, f.name]));

  return (
    <div>
      <div className="flex items-center gap-3 border-b border-line px-4 py-3">
        <GraduationCap size={14} className="shrink-0 text-soft" />
        <p className="flex-1 text-xs leading-relaxed text-muted">{w.intro}</p>
        <div className="flex shrink-0 rounded-md border border-line p-0.5 font-mono text-[11px]" role="group" aria-label="Lesson language">
          {(["en", "id"] as const).map((l) => (
            <button
              key={l}
              type="button"
              onClick={() => onLang(l)}
              aria-pressed={lang === l}
              className={`rounded px-2 py-0.5 uppercase transition-colors ${lang === l ? "bg-fg text-bg" : "text-muted hover:text-fg"}`}
            >
              {l}
            </button>
          ))}
        </div>
      </div>
      {!current && (
        <p className="flex items-center gap-2 px-4 py-6 font-mono text-xs text-muted">
          <Spark size={11} state="working" /> Loading lessons…
        </p>
      )}
      {current?.error && (
        <p role="alert" className="px-4 py-6 text-xs text-slop">
          {current.error}
        </p>
      )}
      {current?.lessons && current.lessons.length === 0 && (
        <EmptyNote title="No lessons for these rules yet">The suggestions in Improvements still explain each finding.</EmptyNote>
      )}
      <ol className="divide-y divide-line">
        {current?.lessons?.map((lesson, i) => (
          <LessonItem key={lesson.rule_id} index={i + 1} lesson={lesson} name={names.get(lesson.rule_id) ?? ""} lines={linesByRule.get(lesson.rule_id) ?? []} words={w} onReveal={onReveal} />
        ))}
      </ol>
    </div>
  );
}

function LessonItem({ index, lesson, name, lines, words, onReveal }: { index: number; lesson: Lesson; name: string; lines: number[]; words: (typeof WORDS)["en"]; onReveal: (line: number) => void }) {
  const [answer, setAnswer] = useState(false);
  return (
    <li className="cs-rise space-y-3 px-4 py-4 text-[13px] leading-relaxed">
      <p className="flex items-baseline gap-2">
        <span className="font-mono text-[11px] text-faint">{String(index).padStart(2, "0")}</span>
        <span className="font-medium">{name}</span>
        <span className="font-mono text-[11px] text-faint">{lesson.rule_id}</span>
      </p>
      <div>
        <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">{words.idea}</p>
        <p className="mt-1 text-soft">{lesson.concept.replace(/\*/g, "")}</p>
      </div>
      <div>
        <p className="font-mono text-[10.5px] uppercase tracking-[0.14em] text-faint">
          {words.task} · {lesson.exercise_language}
        </p>
        <p className="mt-1 text-soft">{lesson.task}</p>
        <pre className="cs-scroll mt-2 overflow-x-auto rounded-md border border-line bg-surface px-3 py-2 font-mono text-xs leading-5">{lesson.exercise}</pre>
        <button type="button" onClick={() => setAnswer((a) => !a)} className="mt-2 inline-flex items-center gap-1.5 text-xs text-muted hover:text-fg" aria-expanded={answer}>
          {answer ? <EyeOff size={12} /> : <Eye size={12} />}
          {answer ? words.hide : words.show}
        </button>
        {answer && (
          <pre className="cs-rise cs-scroll mt-2 overflow-x-auto rounded-md border border-clean/30 bg-clean-soft px-3 py-2 font-mono text-xs leading-5">{lesson.answer}</pre>
        )}
      </div>
      <p className="font-mono text-[11px] text-faint">
        {words.yours}:{" "}
        {[...new Set(lines)].slice(0, 8).map((l) => (
          <button key={l} type="button" onClick={() => onReveal(l)} className="mr-1.5 hover:text-fg">
            L{l}
          </button>
        ))}
      </p>
    </li>
  );
}
