// The landing page's demonstration. The two versions are written by hand (the clean one is a rewrite of
// the sloppy one); every score, finding, Big-O estimate, fix and lesson shown for them is computed live by
// the engine when the page loads. Nothing here is precomputed.
import { useEffect, useState } from "react";
import { compareSources, fixSource, getLessons } from "../api";
import type { Comparison, FixPlan, Lesson, LessonLanguage } from "../types";
import cleanSource from "./orders_clean.py?raw";
import slopSource from "./orders_slop.py?raw";

export const SLOP_SOURCE = slopSource.trimEnd();
export const CLEAN_SOURCE = cleanSource.trimEnd();
export const SHOWCASE_FILENAME = "orders.py";
export const LESSON_RULE = "CS008"; // list membership inside a loop: the O(n²) in `process`

export type Live<T> = { kind: "loading" } | { kind: "ok"; data: T } | { kind: "error"; message: string };

let comparison: Promise<Comparison> | null = null;
let plan: Promise<FixPlan> | null = null;
const lessons = new Map<LessonLanguage, Promise<Lesson[]>>();

function useLive<T>(get: () => Promise<T>, deps: unknown[] = []): Live<T> {
  const [state, setState] = useState<Live<T>>({ kind: "loading" });
  useEffect(() => {
    let cancelled = false;
    setState({ kind: "loading" });
    get()
      .then((data) => !cancelled && setState({ kind: "ok", data }))
      .catch((err: Error) => !cancelled && setState({ kind: "error", message: err.message }));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return state;
}

/** The engine's comparison of the sloppy and the clean version (both reports, diff, Big-O per function). */
export function useShowcaseComparison(): Live<Comparison> {
  return useLive(() => {
    comparison ??= compareSources(SLOP_SOURCE, CLEAN_SOURCE, SHOWCASE_FILENAME).catch((err) => {
      comparison = null;
      throw err;
    });
    return comparison;
  });
}

/** The engine's automatic-fix plan for the sloppy version, verified by re-analysis. */
export function useShowcaseFix(enabled: boolean): Live<FixPlan> {
  return useLive(() => {
    if (!enabled) return new Promise<FixPlan>(() => {});
    plan ??= fixSource(SLOP_SOURCE, SHOWCASE_FILENAME, "python").catch((err) => {
      plan = null;
      throw err;
    });
    return plan;
  }, [enabled]);
}

export function useShowcaseLesson(lang: LessonLanguage, enabled: boolean): Live<Lesson | null> {
  return useLive(() => {
    if (!enabled) return new Promise<Lesson | null>(() => {});
    let found = lessons.get(lang);
    if (!found) {
      found = getLessons([LESSON_RULE], "python", lang).catch((err) => {
        lessons.delete(lang);
        throw err;
      });
      lessons.set(lang, found);
    }
    return found.then((ls) => ls[0] ?? null);
  }, [lang, enabled]);
}

/** Forget cached engine answers (tests). */
export function resetShowcase(): void {
  comparison = null;
  plan = null;
  lessons.clear();
}
