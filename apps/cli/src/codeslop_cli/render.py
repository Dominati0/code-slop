"""Rich terminal rendering. Presentation only: every value comes from the engine's report."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from codeslop_engine import AnalysisReport, Finding, RuleSpec, get_rule, rule_languages
from codeslop_engine.complexity import BASE_ASSUMPTION, SPACE_ASSUMPTION
from codeslop_engine.models import ComplexityEstimate, Strength, ValueKind
from codeslop_engine.scoring import finding_points
from rich.console import Console, Group
from rich.padding import Padding
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

SEVERITY_STYLE = {"high": "bold red", "medium": "yellow", "low": "cyan", "info": "dim"}
BAR_WIDTH = 20
_COMMON_REASONS = {BASE_ASSUMPTION, SPACE_ASSUMPTION}


def score_bar(score: float) -> Text:
    filled = round(score / 100 * BAR_WIDTH)
    return Text("█" * filled + "░" * (BAR_WIDTH - filled))


def render_report(console: Console, report: AnalysisReport, *, explain: bool = False, source: str | None = None,
                  full_code: bool = False) -> None:
    """Print one file's report. Given ``source``, also print the annotated code (--show-code)."""
    name = report.filename or "<stdin>"
    console.print()
    console.rule(Text(f" {name} ", style="bold"), align="left")

    if not report.parsed:
        err = report.syntax_error
        where = f"line {err.line}, column {err.column}" if err and err.line else "unknown location"
        console.print(Text(f"Syntax error at {where}: {err.message if err else ''}", style="bold red"))
        if err and err.text:
            console.print(Padding(Text(err.text), (0, 0, 0, 2)))
        console.print("No analysis was possible. Fix the syntax error and run again.")
        if source is not None:
            render_annotated_source(console, report, source, full=full_code)
        return

    assert report.score is not None and report.metrics is not None
    _render_score(console, report)
    _render_metrics(console, report, explain=explain)
    if source is not None:
        render_annotated_source(console, report, source, full=full_code)
    _render_findings(console, report, explain=explain, table=source is None)
    if source is None:
        _render_strengths(console, report)
    _render_ai_style(console, report)


def _render_score(console: Console, report: AnalysisReport) -> None:
    score = report.score
    header = Text.assemble(("Quality score  ", "bold"), (f"{score.overall:5.1f}", "bold"), " / 100")
    console.print(header)
    bound = max(0.0, 100.0 - score.issue_density)
    console.print(Text(f"the lower of dimension average {score.dimension_average:.1f} and issue bound {bound:.1f} "
                       f"(100 − {score.issue_density:.1f} finding points per 100 code lines)", style="dim"))

    table = Table(box=None, show_header=False, pad_edge=False, padding=(0, 2, 0, 0))
    table.add_column("dimension")
    table.add_column("bar")
    table.add_column("score", justify="right")
    table.add_column("weight", justify="right", style="dim")
    for dim in score.dimensions:
        table.add_row(dim.dimension.value.capitalize(), score_bar(dim.score), f"{dim.score:.0f}",
                      f"×{dim.weight:.2f}")
    console.print(Padding(table, (1, 0, 1, 2)))


def _render_metrics(console: Console, report: AnalysisReport, *, explain: bool) -> None:
    m = report.metrics
    mi = f"maintainability index {m.maintainability_index:.0f} file"
    if m.average_function_maintainability is not None:
        mi += f" / {m.average_function_maintainability:.0f} avg function"
    summary = (
        f"{_plural(m.code_lines, 'code line')} · {_plural(m.function_count, 'function')} · "
        f"{_plural(m.class_count, 'class', 'classes')} · "
        f"cyclomatic avg {m.average_cyclomatic_complexity:.1f} / max {m.max_cyclomatic_complexity} · "
        f"max nesting {m.max_nesting_depth} · {mi} (estimated)"
    )
    console.print(Text(summary, style="dim"))
    if not m.functions:
        return

    table = Table(title="Functions", title_justify="left", title_style="bold", show_edge=False, pad_edge=False)
    table.add_column("function")
    table.add_column("line", justify="right")
    table.add_column("CC", justify="right")
    table.add_column("nesting", justify="right")
    table.add_column("time")
    table.add_column("space")
    for fn in m.functions:
        table.add_row(fn.qualified_name, str(fn.location.line), str(fn.cyclomatic_complexity),
                      str(fn.max_nesting_depth), _estimate_label(fn.time_complexity),
                      _estimate_label(fn.space_complexity))
    console.print()
    console.print(table)
    console.print(Text("time/space are static estimates; 'unknown' means the evidence was insufficient.",
                       style="dim italic"))

    if explain:
        estimates = [e for fn in m.functions for e in (fn.time_complexity, fn.space_complexity)]
        # A reason shared by every estimate (e.g. "not implemented for this language") is printed once.
        shared = set.intersection(*(set(e.reasons) for e in estimates)) - _COMMON_REASONS
        assumed = (f"  Assumed throughout: {BASE_ASSUMPTION} Space counts auxiliary memory only."
                   if any(e.kind is ValueKind.ESTIMATED for e in estimates) else "")
        console.print(Text.assemble(("\nComplexity reasoning", "bold"), (assumed, "dim")))
        for reason in sorted(shared):
            console.print(Text(f"  {reason}", style="dim"))
        if shared and all(e.kind is ValueKind.UNKNOWN for e in estimates):
            return
        for fn in m.functions:
            lines = []
            for label, est in (("time", fn.time_complexity), ("space", fn.space_complexity)):
                reasons = [r for r in est.reasons if r not in _COMMON_REASONS and r not in shared]
                lines.append(Text(f"  {label}: {_estimate_label(est)}"))
                lines += [Text(f"    – {reason}", style="dim") for reason in reasons]
            if len(lines) > 2 or "unknown" in (lines[0].plain + lines[-1].plain):
                console.print(Text(f"{fn.qualified_name}", style="bold"))
                for line in lines:
                    console.print(line)


def _plural(n: int, word: str, plural: str | None = None) -> str:
    return f"{n} {word if n == 1 else plural or word + 's'}"


def _estimate_label(est: ComplexityEstimate) -> str:
    if est.kind is ValueKind.UNKNOWN or not est.notation:
        return "unknown"
    return f"{est.notation} (est.)"


def _render_findings(console: Console, report: AnalysisReport, *, explain: bool, table: bool = True) -> None:
    findings = report.findings
    console.print()
    if not findings:
        console.print(Text("No findings.", style="bold"))
        return

    counts = {sev: sum(f.severity.value == sev for f in findings) for sev in SEVERITY_STYLE}
    tally = ", ".join(f"{n} {sev}" for sev, n in counts.items() if n)
    console.print(Text(f"Findings ({len(findings)}: {tally})", style="bold"))

    if not explain and not table:  # the annotated code already lists every finding
        console.print(Text("Run with --explain for evidence, rationale and score impact.", style="dim italic"))
        return
    if not explain:
        table = Table(show_edge=False, pad_edge=False, show_header=True)
        table.add_column("severity")
        table.add_column("line", justify="right")
        table.add_column("rule")
        table.add_column("message", overflow="fold")
        for f in findings:
            table.add_row(Text(f.severity.value, style=SEVERITY_STYLE[f.severity.value]), str(f.location.line),
                          f.rule_id, Text(f.message))
        console.print(table)
        console.print(Text("Run with --explain for evidence, rationale and suggested fixes.", style="dim italic"))
        return

    for f in findings:
        points = finding_points(f, report.metrics.code_lines)
        console.print(_explain_finding(f, get_rule(f.rule_id), points, report.language))


def _render_strengths(console: Console, report: AnalysisReport) -> None:
    """Good practices the engine verified. They are listed for the reader and never change the score."""
    if not report.strengths:
        return
    console.print()
    console.print(Text(f"Done right ({len(report.strengths)}, not part of the score)", style="bold green"))
    table = Table(show_edge=False, pad_edge=False, show_header=True)
    table.add_column("line", justify="right")
    table.add_column("check")
    table.add_column("what is good", overflow="fold")
    for s in report.strengths:
        table.add_row(str(s.location.line), Text(s.check_id, style="green"), Text(s.message))
    console.print(table)
    console.print(Text("Run with --show-code or --explain to see them in your code.", style="dim italic"))


def _render_ai_style(console: Console, report: AnalysisReport) -> None:
    """Stylistic signals often seen in generated code. Heuristic, never scored, never a claim of authorship."""
    style = report.ai_style
    if style is None or style.assessment == "insufficient_evidence":
        return
    console.print()
    label = style.assessment.replace("_", " ")
    console.print(Text(f"AI-style signals: {label} (heuristic, not part of the score)", style="bold magenta"))
    table = Table(show_edge=False, pad_edge=False, show_header=True)
    table.add_column("signal")
    table.add_column("lines", overflow="fold")
    table.add_column("what was seen", overflow="fold")
    for s in style.signals:
        shown = ", ".join(str(n) for n in s.lines[:8]) + (" …" if len(s.lines) > 8 else "")
        table.add_row(Text(s.signal_id, style="magenta"), shown, Text(s.message))
    console.print(table)
    console.print(Text(style.disclaimer, style="dim italic"))


def _explain_finding(f: Finding, spec: RuleSpec | None, points: float, language: str = "python") -> Panel:
    title = Text.assemble((f" {f.severity.value.upper()} ", SEVERITY_STYLE[f.severity.value]),
                          f" {f.rule_id} {f.name} · line {f.location.line}")
    if f.symbol:
        title.append(f" · {f.symbol}", style="dim")
    parts: list = [Text(f.message, style="bold"), Text()]
    parts.append(Syntax(f.evidence, language, theme="ansi_light", background_color="default", word_wrap=True)
                 if _looks_like_code(f.evidence) else Text(f.evidence, style="dim"))
    if spec and spec.rationale:
        parts += [Text(), Text.assemble(("Why it matters  ", "bold"), spec.rationale)]
    parts += [
        Text(),
        Text.assemble(("Suggestion  ", "bold"), f.suggestion),
        Text.assemble(("Confidence  ", "bold"), f"{f.confidence:.0%}",
                      ("   Score impact  ", "bold"), f"−{points:.1f} {f.dimension.value}"),
    ]
    return Panel(Group(*parts), title=title, title_align="left", border_style="dim", padding=(0, 1))


def _looks_like_code(evidence: str) -> bool:
    return not evidence.startswith(("line ", "`", "loop on line", "deepest block", "lines "))


def render_summary(console: Console, reports: list[AnalysisReport]) -> None:
    table = Table(title="Summary", title_justify="left", title_style="bold", show_edge=False, pad_edge=False)
    table.add_column("file", overflow="fold")
    table.add_column("score", justify="right")
    table.add_column("findings", justify="right")
    table.add_column("high", justify="right")
    for r in reports:
        if r.parsed:
            high = sum(f.severity.value == "high" for f in r.findings)
            table.add_row(r.filename or "", f"{r.score.overall:.1f}", str(len(r.findings)), str(high))
        else:
            table.add_row(r.filename or "", Text("syntax error", style="red"), "–", "–")
    console.print()
    console.print(table)
    scored = [r.score.overall for r in reports if r.parsed]
    if scored:
        console.print(Text(f"Mean score {sum(scored) / len(scored):.1f} over {len(scored)} file(s).", style="bold"))


def _short(language: str) -> str:
    return {"python": "py", "javascript": "js", "typescript": "ts", "cpp": "c++"}.get(language, language)


def render_rules(console: Console, rules: list[RuleSpec], strengths: list | None = None) -> None:
    table = Table(show_edge=False, pad_edge=False)
    table.add_column("id")
    table.add_column("name")
    table.add_column("dimension")
    table.add_column("languages")
    table.add_column("description", overflow="fold")
    for r in rules:
        languages = ", ".join(_short(lang) for lang in rule_languages(r.rule_id))
        table.add_row(r.rule_id, r.name, r.dimension.value, languages, Text(r.description))
    console.print(table)
    if strengths:
        console.print()
        console.print(Text("Good practices recognised (shown with ✓, never part of the score)", style="bold"))
        good = Table(show_edge=False, pad_edge=False)
        good.add_column("id")
        good.add_column("name")
        good.add_column("languages")
        good.add_column("description", overflow="fold")
        for g in strengths:
            good.add_row(g.check_id, g.name, ", ".join(_short(lang) for lang in g.languages), Text(g.description))
        console.print(good)


def _duration(ns: float) -> str:
    for unit, scale in (("s", 1e9), ("ms", 1e6), ("µs", 1e3)):
        if ns >= scale:
            return f"{ns / scale:.3g} {unit}"
    return f"{ns:.3g} ns"


def _bytes(n: int) -> str:
    for unit, scale in (("MB", 1 << 20), ("KB", 1 << 10)):
        if n >= scale:
            return f"{n / scale:.3g} {unit}"
    return f"{n} B"


def render_benchmark(console: Console, payload: dict, *, original_name: str, proposed_name: str | None) -> None:
    spec = payload["spec"]
    program = "language" in payload  # a whole C/C++ program run on stdin
    console.print()
    title = (f" benchmark: program on stdin ({spec['input_kind']}, {spec['optimization']}, {spec['runs']} runs) "
             if program else f" benchmark: {spec['function']}({spec['input_kind']}) ")
    console.rule(Text(title, style="bold"), align="left")
    runs = [(original_name, payload["original"])]
    if proposed_name:
        runs.append((proposed_name, payload["proposed"]))
    for name, run in runs:
        if not run["ok"]:
            e = run["error"]
            where = f" on line {e['line']}" if e.get("line") else ""
            size = f" at n={e['n']}" if e.get("n") is not None else ""
            console.print(f"[bold red]{name}[/]: {e['error']}{where}{size}: {e['message']}", highlight=False)
    table = Table(box=None, pad_edge=False, header_style="dim")
    files = program and bool(spec.get("stdin_files"))
    if files:
        table.add_column("input")
    table.add_column("input bytes" if files else "n", justify="right")
    for name, _ in runs:
        table.add_column(f"time · {Path(name).name}", justify="right")
        table.add_column("peak mem", justify="right")
    if proposed_name:
        table.add_column("speedup", justify="right")
        table.add_column("same output", justify="center")
    rows_a = payload["original"]["results"]
    rows_b = payload["proposed"]["results"] if proposed_name else []
    compared = {row["n"]: row for row in payload.get("sizes", [])}
    for i, a in enumerate(rows_a):
        cells = [a["output"].get("input") or ""] if files else []
        cells += [f"{a['n']:,}", _duration(a["median_ns"]), _bytes(a["peak_memory_bytes"])]
        if proposed_name:
            b = rows_b[i] if i < len(rows_b) else None
            cells += [_duration(b["median_ns"]), _bytes(b["peak_memory_bytes"])] if b else ["–", "–"]
            c = compared.get(a["n"])
            cells += [f"{c['speedup']}×" if c and c["speedup"] else "–",
                      ("yes" if c["outputs_match"] else "[bold red]NO[/]") if c else "–"]
        table.add_row(*cells)
    console.print(table)
    for name, run in runs:
        growth = run.get("growth")
        if growth and growth["exponent"] is not None:
            console.print(f"observed growth · {Path(name).name}: time ∝ n^{growth['exponent']} "
                          f"over n={growth['sizes_used'][0]:,}–{growth['sizes_used'][-1]:,}", highlight=False)
    isolation = "network isolated" if payload["network_isolated"] else "[yellow]network NOT isolated on this machine[/]"
    console.print(f"[dim]{'built and run with CPU, memory and time limits' if program else 'sandboxed process'}"
                  f" · {isolation}[/]")
    for note in payload["notes"]:
        console.print(f"[dim]· {note}[/]", highlight=False)


# ── Score history (analyze --record, codeslop history) ─────────────────────────


def _local(stamp: str) -> str:
    """A recorded UTC time shown in this machine's time zone."""
    try:
        return datetime.fromisoformat(stamp).astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return stamp[:16]


def render_delta(change: float) -> Text:
    if abs(change) < 0.05:
        return Text("±0", style="dim")
    return Text(f"{change:+.1f}", style="green" if change > 0 else "red")


def render_recorded(console: Console, result, path: Path) -> None:
    """One line per recorded file after `analyze --record`."""
    if not result.added and not result.unchanged:
        return
    console.print()
    for entry in result.added:
        line = Text.assemble(("recorded ", "dim"), entry["file"], f"  {entry['score']:.1f}")
        before = result.previous.get(entry["file"])
        if before is not None:
            line.append(f"  (was {before:.1f}, ")
            line.append_text(render_delta(entry["score"] - before))
            line.append(")")
        console.print(line, highlight=False)
    if result.unchanged:
        console.print(f"[dim]unchanged since the last record, not added: {', '.join(result.unchanged)}[/]",
                      highlight=False)
    console.print(f"[dim]history: {path} · see it with `codeslop history`[/]", highlight=False)


def render_history(console: Console, grouped: dict, path: Path, *, detailed: bool = False) -> None:
    from .history import sparkline, summary

    if not grouped:
        console.print(f"No score history yet in {path}. Record runs with `codeslop analyze FILE --record`.",
                      highlight=False)
        return
    console.print()
    console.rule(Text(" score history ", style="bold"), align="left")
    if detailed:
        (name, runs), = grouped.items()
        console.print(Text(name, style="bold"))
        table = Table(box=None, pad_edge=False, header_style="dim")
        for col, justify in (("recorded", "left"), ("tag", "left"), ("score", "right"), ("change", "right"),
                             ("findings", "right"), ("high/med/low", "right")):
            table.add_column(col, justify=justify)
        previous = None
        for run in runs:
            sev = run.get("severity", {})
            table.add_row(_local(run["time"]), run.get("tag") or "", f"{run['score']:.1f}",
                          render_delta(run["score"] - previous) if previous is not None else Text(""),
                          str(run.get("findings", "")),
                          f"{sev.get('high', 0)}/{sev.get('medium', 0)}/{sev.get('low', 0)}")
            previous = run["score"]
        console.print(Padding(table, (1, 0, 0, 2)))
        console.print(Padding(Text(sparkline([r["score"] for r in runs], 60)), (1, 0, 0, 2)))
    else:
        table = Table(box=None, pad_edge=False, header_style="dim")
        for col, justify in (("file", "left"), ("runs", "right"), ("first", "right"), ("last", "right"),
                             ("best", "right"), ("change", "right"), ("trend", "left"), ("last recorded", "left")):
            table.add_column(col, justify=justify)
        for name, runs in grouped.items():
            s = summary(runs)
            table.add_row(name, str(s["runs"]), f"{s['first']:.1f}", f"{s['last']:.1f}", f"{s['best']:.1f}",
                          render_delta(s["change"]), sparkline([r["score"] for r in runs]),
                          _local(s["last_time"]))
        console.print(table)
    console.print(f"[dim]{path} · local time · scores from engine versions "
                  f"{', '.join(sorted({r.get('engine_version', '?') for runs in grouped.values() for r in runs}))}"
                  "[/]", highlight=False)


# ── Annotated source listing (--show-code) ────────────────────────────────────
# Presentation only: which lines are flagged, which functions are clean and what to fix all come
# from the engine's report (finding locations, function spans, suggestions). Nothing is re-analysed.

FULL_LISTING_MAX_LINES = 60  # shorter files are always shown in full
CODE_CONTEXT = 2  # clean lines kept around each flagged line in a collapsed listing
MIN_COLLAPSE = 3  # never hide fewer lines than this
TAB_SIZE = 4
_SEVERITY_ORDER = ["info", "low", "medium", "high"]
_LEXERS = {"python": "python", "javascript": "javascript", "typescript": "typescript", "c": "c", "cpp": "cpp",
           "java": "java", "go": "go"}


def _worst(severities: list[str]) -> str:
    return max(severities, key=_SEVERITY_ORDER.index)


def _clean_functions(report: AnalysisReport) -> dict[int, list[str]]:
    """Header line -> names of functions in which no finding starts."""
    starts = [f.location.line for f in report.findings]
    clean: dict[int, list[str]] = {}
    for fn in report.metrics.functions if report.metrics else []:
        first, last = fn.location.line, fn.location.end_line or fn.location.line
        if not any(first <= line <= last for line in starts):
            clean.setdefault(first, []).append(fn.qualified_name)
    return clean


def _visible_lines(total: int, anchors: set[int], keep: set[int], full: bool) -> list[int | tuple[int, int]]:
    """Line numbers to print; a (first, last) tuple stands for a hidden stretch."""
    if full or total <= FULL_LISTING_MAX_LINES:
        return list(range(1, total + 1))
    shown = set(keep)
    for line in anchors:
        shown.update(range(line - CODE_CONTEXT, line + CODE_CONTEXT + 1))
    shown = {n for n in shown if 1 <= n <= total}
    out: list[int | tuple[int, int]] = []
    n = 1
    while n <= total:
        if n in shown:
            out.append(n)
            n += 1
            continue
        end = n
        while end + 1 <= total and end + 1 not in shown:
            end += 1
        if end - n + 1 >= MIN_COLLAPSE:
            out.append((n, end))
        else:
            out.extend(range(n, end + 1))
        n = end + 1
    return out


def _highlighted_lines(source: str, language: str) -> list[Text]:
    lines = source.splitlines()
    expanded = "\n".join(line.expandtabs(TAB_SIZE) for line in lines)
    syntax = Syntax(expanded, _LEXERS.get(language, "text"), theme="ansi_light", background_color="default")
    text = syntax.highlight(expanded)
    text.rstrip()
    parts = list(text.split("\n", allow_blank=True))
    parts += [Text()] * (len(lines) - len(parts))
    return parts[: len(lines)]


def _visual_col(raw: str, column: int) -> int:
    """1-based character column -> 0-based display offset with tabs expanded."""
    return len(raw[: max(column - 1, 0)].expandtabs(TAB_SIZE))


def _carets(raw: str, f: Finding) -> Text | None:
    loc = f.location
    if loc.end_line not in (None, loc.line) or not loc.end_column or loc.end_column <= loc.column:
        return None
    start, end = _visual_col(raw, loc.column), _visual_col(raw, loc.end_column)
    stripped = raw.expandtabs(TAB_SIZE)
    if start <= len(stripped) - len(stripped.lstrip()) and end >= len(stripped.rstrip()):
        return None  # the whole line: carets would add nothing
    return Text(" " * start + "^" * max(end - start, 1), style=SEVERITY_STYLE[f.severity.value])


def render_annotated_source(console: Console, report: AnalysisReport, source: str, *, full: bool = False) -> None:
    """The file itself, with flagged lines marked and each fix written underneath."""
    if not source.strip():
        return
    raw_lines = source.splitlines()
    total = len(raw_lines)
    code = _highlighted_lines(source, report.language)

    starting: dict[int, list[Finding]] = {}
    covering: dict[int, list[str]] = {}
    for f in report.findings:
        first = min(max(f.location.line, 1), total)
        last = min(max(f.location.end_line or first, first), total)
        starting.setdefault(first, []).append(f)
        for n in range(first, last + 1):
            covering.setdefault(n, []).append(f.severity.value)
    clean = _clean_functions(report) if report.parsed else {}
    good: dict[int, list[Strength]] = {}
    for strength in report.strengths:
        good.setdefault(min(max(strength.location.line, 1), total), []).append(strength)

    error_line = None
    if not report.parsed and report.syntax_error and report.syntax_error.line:
        error_line = min(max(report.syntax_error.line, 1), total)

    anchors = set(starting) | set(good) | ({error_line} if error_line else set())
    visible = _visible_lines(total, anchors, set(clean), full)

    console.print()
    title = "Your code" + (" (clean stretches hidden)" if any(isinstance(v, tuple) for v in visible) else "")
    console.print(Text(title, style="bold"))
    console.print(Text("  ▶ needs fixing   │ inside a flagged block   ✓ done right (good practice, or a function "
                       "with no findings)", style="dim"))

    width = len(str(total))
    grid = Table.grid(padding=(0, 1))
    grid.add_column(no_wrap=True, justify="right")  # line number
    grid.add_column(no_wrap=True, width=1)  # marker
    grid.add_column(overflow="fold")  # code and notes

    def note(content: Text | Padding, marker: str = "", style: str = "") -> None:
        grid.add_row("", Text(marker, style=style), content)

    any_hidden = False
    for item in visible:
        if isinstance(item, tuple):
            any_hidden = True
            first, last = item
            hidden = last - first + 1
            grid.add_row(Text("⋮", style="dim"), "", Text(f"{hidden} line{'s' if hidden != 1 else ''} with no "
                                                       f"findings ({first}–{last})", style="dim italic"))
            continue
        n = item
        line_text = code[n - 1].copy()
        raw = raw_lines[n - 1]
        number = Text(str(n).rjust(width))
        if n == error_line:
            grid.add_row(Text(str(n).rjust(width), style="bold red"), Text("▶", style="bold red"), line_text)
            col = report.syntax_error.column
            pad = " " * (_visual_col(raw, col) if col else 0)
            note(Text.assemble(pad, ("^ syntax error: ", "bold red"), report.syntax_error.message))
            continue
        here = starting.get(n, [])
        if n in clean and not here:
            line_text.append("   ← " + ", ".join(clean[n]) + ": no findings", style="green")
        if here:
            sev = _worst([f.severity.value for f in here])
            number.stylize(f"bold {SEVERITY_STYLE[sev]}")
            grid.add_row(number, Text("▶", style=SEVERITY_STYLE[sev]), line_text)
        elif n in good or (n in clean and n not in covering):
            number.stylize("green")
            grid.add_row(number, Text("✓", style="green"), line_text)
        elif n in covering:
            sev = _worst(covering[n])
            number.stylize("dim")
            grid.add_row(number, Text("│", style=SEVERITY_STYLE[sev]), line_text)
        else:
            number.stylize("dim")
            grid.add_row(number, "", line_text)
        if not here and n not in good:
            continue
        expanded = raw.expandtabs(TAB_SIZE)
        indent = len(expanded) - len(expanded.lstrip())
        bar = SEVERITY_STYLE[_worst(covering[n])] if n in covering else ""
        for f in sorted(here, key=lambda f: (-_SEVERITY_ORDER.index(f.severity.value), f.location.column)):
            carets = _carets(raw, f)
            if carets is not None:
                note(carets, "│", bar)
            style = SEVERITY_STYLE[f.severity.value]
            span = ""
            if f.location.end_line and f.location.end_line > f.location.line:
                span = f" (lines {f.location.line}–{f.location.end_line})"
            note(Padding(Text.assemble((f"└ {f.severity.value.upper()} {f.rule_id}", style), f" {f.message}",
                                       (span, "dim")), (0, 0, 0, indent)), "│", bar)
            note(Padding(Text.assemble(("fix: ", "bold green"), f.suggestion), (0, 0, 0, indent + 2)), "│", bar)
        for strength in good.get(n, []):
            note(Padding(Text.assemble((f"✓ GOOD {strength.check_id}", "bold green"), f" {strength.message}"),
                         (0, 0, 0, indent)), "│" if bar else "", bar)
    console.print(Padding(grid, (0, 0, 0, 1)))
    if any_hidden:
        console.print(Text("Some clean lines were hidden. Add --full-code to see every line.", style="dim italic"))
