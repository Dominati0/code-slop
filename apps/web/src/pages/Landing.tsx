import { ArrowRight, ArrowUpRight, BookOpenText, Gauge, ListChecks, ScanSearch, Sigma, Wand2 } from "lucide-react";
import { Comparison } from "../components/landing/Comparison";
import { Features } from "../components/landing/Features";
import { ProductPreview } from "../components/landing/ProductPreview";
import { button } from "../components/ui/button";
import { Reveal } from "../components/ui/Reveal";
import { Spark } from "../components/ui/Spark";
import { useAnalysis } from "../lib/analysis";
import { GITHUB_URL } from "../lib/links";
import { Link, navigate } from "../lib/router";
import { SHOWCASE_FILENAME, SLOP_SOURCE, useShowcaseComparison } from "../lib/showcase";

const LANGS = ["Python", "JavaScript", "TypeScript", "C", "C++", "Java", "Go"];

const PILLARS = [
  { icon: ScanSearch, title: "Identify problems", body: "Dead code, unreachable lines, risky error handling and duplicated work, each tied to a line." },
  { icon: Sigma, title: "Understand complexity", body: "Big-O per function, cyclomatic complexity and nesting, with the reasoning written out." },
  { icon: Gauge, title: "Detect inefficiency", body: "A list scanned inside a loop, strings grown with +=, strlen() in a loop condition." },
  { icon: ListChecks, title: "Review quality", body: "Seven dimensions and one score, where every deducted point is traced to its cause." },
  { icon: Wand2, title: "Apply improvements", body: "Safe fixes applied and verified by re-analysis. Everything else gets a concrete suggestion." },
  { icon: BookOpenText, title: "Learn why", body: "The idea behind each rule and a short exercise, in English or Bahasa Indonesia." },
];

const TERMINAL = [
  ["codeslop analyze main.c --fix --prove", "repair what is safe, then measure the speedup"],
  ["codeslop analyze main.c --learn --lang id", "learning mode with exercises, in Indonesian"],
  ["codeslop analyze src/ --watch", "re-check on every save"],
  ["codeslop analyze main.c --html report.html", "a shareable one-page report"],
  ["codeslop analyze main.c --record && codeslop history", "track your score over time"],
  ["codeslop bench slow.c --against fast.c", "measure two versions in a sandbox"],
  ["codeslop analyze src/ --fail-under 80", "a quality gate for CI"],
];

export default function Landing() {
  const live = useShowcaseComparison();
  const { setSource } = useAnalysis();

  const openShowcase = () => {
    setSource(SLOP_SOURCE, SHOWCASE_FILENAME);
    navigate("/analyze");
  };

  return (
    <div className="overflow-x-clip">
      {/* Hero */}
      <section className="relative">
        <div className="bg-grid pointer-events-none absolute inset-x-0 -top-14 h-[640px] opacity-60" aria-hidden />
        <div className="relative mx-auto max-w-6xl px-5 pb-20 pt-16 sm:pt-24">
          <Reveal>
            <a
              href={`${GITHUB_URL}/releases`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-full border border-line bg-raised py-1 pl-1.5 pr-3 text-xs text-muted transition-colors hover:border-line-strong hover:text-fg"
            >
              <span className="inline-flex items-center gap-1 rounded-full bg-spark-soft px-2 py-0.5 font-mono text-[10.5px] text-spark">
                <Spark size={9} /> v0.3.0
              </span>
              Open source · MIT · 64 rules
              <ArrowUpRight size={12} />
            </a>
            <h1 className="mt-7 max-w-3xl text-[42px] font-semibold leading-[1.04] tracking-[-0.035em] sm:text-[64px]">
              Your code runs.
              <br />
              <span className="text-muted">But is it good?</span>
            </h1>
            <p className="mt-6 max-w-xl text-[17px] leading-relaxed text-soft">
              An offline-first code analyzer that helps developers identify issues, understand complexity, and write better code.
            </p>
            <div className="mt-9 flex flex-wrap items-center gap-3">
              <Link href="/analyze" className={button("primary", "lg", "group")}>
                Start analyzing
                <ArrowRight size={15} className="transition-transform group-hover:translate-x-0.5" />
              </Link>
              <a href={GITHUB_URL} target="_blank" rel="noreferrer" className={button("secondary", "lg")}>
                Explore on GitHub
              </a>
            </div>
            <p className="mt-6 flex flex-wrap gap-x-3 gap-y-1 font-mono text-[11.5px] text-faint">
              {LANGS.map((l, i) => (
                <span key={l}>
                  {l}
                  {i < LANGS.length - 1 && <span className="ml-3 text-line-strong">/</span>}
                </span>
              ))}
            </p>
          </Reveal>
          <Reveal delay={150} className="mt-14">
            <ProductPreview live={live} />
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-faint">
              <span>Live: this preview is the engine's answer for the file shown, computed when the page loaded.</span>
              <button type="button" onClick={openShowcase} className="inline-flex items-center gap-1 text-muted hover:text-fg">
                Open it in the analyzer <ArrowRight size={12} />
              </button>
            </div>
          </Reveal>
        </div>
      </section>

      {/* Product introduction */}
      <section id="product" className="scroll-mt-16 border-t border-line">
        <div className="mx-auto grid max-w-6xl gap-12 px-5 py-24 md:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] md:gap-20">
          <Reveal>
            <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-faint">Product</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-[40px] sm:leading-[1.08]">
              Less guesswork.
              <br />
              Better code.
            </h2>
            <p className="mt-5 max-w-sm text-[15px] leading-relaxed text-muted">
              Code Slop reads your code, never runs it, and tells you what is longer, slower or riskier than it needs to be. Every
              claim comes with the line, the evidence and the reason.
            </p>
          </Reveal>
          <ol className="grid gap-x-10 sm:grid-cols-2">
            {PILLARS.map(({ icon: Icon, title, body }, i) => (
              <li key={title} className="group border-t border-line">
                <Reveal delay={i * 60} className="py-5">
                  <div className="flex items-center gap-3">
                    <Icon size={16} strokeWidth={1.6} className="text-soft transition-colors group-hover:text-fg" />
                    <h3 className="text-[15px] font-medium">{title}</h3>
                    <span className="ml-auto font-mono text-[11px] text-faint">0{i + 1}</span>
                  </div>
                  <p className="mt-2 text-[13.5px] leading-relaxed text-muted">{body}</p>
                </Reveal>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <Features live={live} />

      <Comparison live={live} />

      {/* Terminal */}
      <section className="border-t border-line">
        <div className="mx-auto grid max-w-6xl gap-12 px-5 py-24 md:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] md:gap-20">
          <Reveal>
            <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-faint">In your terminal</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight">The same engine, wherever you write code.</h2>
            <p className="mt-4 max-w-sm text-[15px] leading-relaxed text-muted">
              The CLI, the VS Code extension and this site share one engine and give identical results. The CLI adds watch mode,
              HTML reports, score history and sandboxed benchmarks.
            </p>
            <a href={`${GITHUB_URL}#install`} target="_blank" rel="noreferrer" className={button("secondary", "md", "mt-6")}>
              Install the CLI <ArrowUpRight size={13} />
            </a>
          </Reveal>
          <Reveal delay={100}>
            <div className="shadow-panel overflow-hidden rounded-xl border border-line bg-[#0d0d0d] text-[#e8e8e4]">
              <div className="flex items-center gap-2 border-b border-white/10 px-4 py-2 font-mono text-[10.5px] text-white/40">
                <span className="h-1.5 w-1.5 rounded-full bg-white/20" /> zsh
              </div>
              <ul className="space-y-3 p-5 font-mono text-[12.5px]">
                {TERMINAL.map(([cmd, note]) => (
                  <li key={cmd}>
                    <p className="whitespace-pre-wrap break-all">
                      <span className="select-none text-white/35">$ </span>
                      {cmd}
                    </p>
                    <p className="text-[11.5px] text-white/40"># {note}</p>
                  </li>
                ))}
              </ul>
            </div>
          </Reveal>
        </div>
      </section>

      {/* Final CTA */}
      <section className="relative border-t border-line">
        <div className="mx-auto max-w-6xl px-5 py-28 text-center">
          <Reveal>
            <Spark size={22} state="idle" />
            <h2 className="mx-auto mt-6 max-w-2xl text-3xl font-semibold tracking-tight sm:text-5xl sm:leading-[1.05]">
              Understand your code.
              <br />
              Own your workflow.
            </h2>
            <p className="mx-auto mt-5 max-w-md text-[15px] leading-relaxed text-muted">
              Start analyzing your code with a smarter, more local-first approach.
            </p>
            <div className="mt-9 flex flex-wrap justify-center gap-3">
              <Link href="/analyze" className={button("primary", "lg", "group")}>
                Explore Code Slop
                <ArrowRight size={15} className="transition-transform group-hover:translate-x-0.5" />
              </Link>
              <Link href="/docs" className={button("ghost", "lg")}>
                Read the docs
              </Link>
            </div>
          </Reveal>
        </div>
      </section>
    </div>
  );
}
