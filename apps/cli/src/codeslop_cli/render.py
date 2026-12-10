"""Rich terminal rendering. Presentation only: every value comes from the engine's report."""

from __future__ import annotations

from codeslop_engine import AnalysisReport, Finding, RuleSpec, get_rule
from codeslop_engine.complexity import BASE_ASSUMPTION, SPACE_ASSUMPTION
from codeslop_engine.models import ComplexityEstimate, ValueKind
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


def render_report(console: Console, report: AnalysisReport, *, explain: bool = False) -> None:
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
        return

    assert report.score is not None and report.metrics is not None
    _render_score(console, report)
    _render_metrics(console, report, explain=explain)
    _render_findings(console, report, explain=explain)


def _render_score(console: Console, report: AnalysisReport) -> None:
    score = report.score
    header = Text.assemble(("Quality score  ", "bold"), (f"{score.overall:5.1f}", "bold"), " / 100")
    console.print(header)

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
        console.print(Text.assemble(("\nComplexity reasoning", "bold"), (f"  Assumed throughout: {BASE_ASSUMPTION} "
                                    f"Space counts auxiliary memory only.", "dim")))
        for fn in m.functions:
            lines = []
            for label, est in (("time", fn.time_complexity), ("space", fn.space_complexity)):
                reasons = [r for r in est.reasons if r not in _COMMON_REASONS]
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


def _render_findings(console: Console, report: AnalysisReport, *, explain: bool) -> None:
    findings = report.findings
    console.print()
    if not findings:
        console.print(Text("No findings.", style="bold"))
        return

    counts = {sev: sum(f.severity.value == sev for f in findings) for sev in SEVERITY_STYLE}
    tally = ", ".join(f"{n} {sev}" for sev, n in counts.items() if n)
    console.print(Text(f"Findings ({len(findings)}: {tally})", style="bold"))

    if not explain:
        table = Table(show_edge=False, pad_edge=False, show_header=True)
        table.add_column("severity")
        table.add_column("line", justify="right")
        table.add_column("rule")
        table.add_column("message", overflow="fold")
        for f in findings:
            table.add_row(Text(f.severity.value, style=SEVERITY_STYLE[f.severity.value]), str(f.location.line),
                          f.rule_id, f.message)
        console.print(table)
        console.print(Text("Run with --explain for evidence, rationale and suggested fixes.", style="dim italic"))
        return

    for f in findings:
        points = finding_points(f, report.metrics.code_lines)
        console.print(_explain_finding(f, get_rule(f.rule_id), points))


def _explain_finding(f: Finding, spec: RuleSpec | None, points: float) -> Panel:
    title = Text.assemble((f" {f.severity.value.upper()} ", SEVERITY_STYLE[f.severity.value]),
                          f" {f.rule_id} {f.name} · line {f.location.line}")
    if f.symbol:
        title.append(f" · {f.symbol}", style="dim")
    parts: list = [Text(f.message, style="bold"), Text()]
    parts.append(Syntax(f.evidence, "python", theme="ansi_light", background_color="default", word_wrap=True)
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


def render_rules(console: Console, rules: list[RuleSpec]) -> None:
    table = Table(show_edge=False, pad_edge=False)
    table.add_column("id")
    table.add_column("name")
    table.add_column("dimension")
    table.add_column("description", overflow="fold")
    for r in rules:
        table.add_row(r.rule_id, r.name, r.dimension.value, r.description)
    console.print(table)
