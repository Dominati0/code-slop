"""`codeslop` command-line entry point.

Exit codes:
  0  analysis completed and no quality gate failed
  1  a quality gate failed (--fail-under / --fail-on)
  2  usage or input error (missing file, unsupported language, file too large, ...)
  3  at least one file could not be parsed (syntax error)
  4  benchmark: the code failed or was stopped inside the sandbox, or outputs differ (--against)
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

import codeslop_engine
import typer
from codeslop_bench import (
    INPUT_KINDS,
    BenchmarkSpec,
    SandboxError,
    benchmark,
    compare_benchmarks,
)
from codeslop_bench.program import ProgramSpec, benchmark_program
from codeslop_bench.runner import NOTES as BENCH_NOTES
from codeslop_engine import AnalysisReport, SourceTooLargeError, UnsupportedLanguageError, all_rules, analyze
from codeslop_engine.strengths import all_checks
from rich.console import Console
from rich.text import Text

from . import __version__, fixing, history, html_report
from . import learn as learning
from . import watch as watching
from .files import InputError, collect_files, read_source
from .render import (
    FULL_LISTING_MAX_LINES,
    render_benchmark,
    render_delta,
    render_history,
    render_recorded,
    render_report,
    render_rules,
    render_summary,
)

EXIT_OK, EXIT_GATE_FAILED, EXIT_INPUT_ERROR, EXIT_SYNTAX_ERROR, EXIT_BENCH_FAILED = 0, 1, 2, 3, 4
WATCH_INTERVAL = 0.5  # seconds between checks for a saved file
SEVERITY_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3}

app = typer.Typer(
    name="codeslop",
    help="Find unnecessary complexity and inefficiency in your code. No AI key needed.",
    add_completion=False,
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)


class OutputFormat(StrEnum):
    text = "text"
    json = "json"


class Language(StrEnum):
    python = "python"
    javascript = "javascript"
    typescript = "typescript"
    c = "c"
    cpp = "cpp"
    java = "java"
    go = "go"


class TextLanguage(StrEnum):
    en = "en"
    id = "id"


class GateSeverity(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"codeslop {__version__} (engine {codeslop_engine.__version__})")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool, typer.Option("--version", "-V", help="Show the version and exit.", callback=_version_callback,
                           is_eager=True)
    ] = False,
) -> None:
    """Code Slop: make your code worth keeping."""


@app.command("analyze")
def analyze_command(
    paths: Annotated[list[Path], typer.Argument(help="Files or directories to analyse. Use '-' for stdin.")],
    output_format: Annotated[OutputFormat, typer.Option("--format", "-f", help="Report format on stdout.")] = (
        OutputFormat.text
    ),
    explain: Annotated[
        bool, typer.Option("--explain", help="Show your annotated code (as --show-code), plus evidence, rationale, "
                           "suggestions and complexity reasoning.")
    ] = False,
    show_code: Annotated[
        bool, typer.Option("--show-code", "-c", help="Show your code with the lines to fix marked, the fix under "
                           "each one, and functions with no findings ticked.")
    ] = False,
    full_code: Annotated[
        bool, typer.Option("--full-code", help="With --show-code, show every line even in long files (by "
                           f"default files over {FULL_LISTING_MAX_LINES} lines hide clean stretches).")
    ] = False,
    output: Annotated[
        Path | None, typer.Option("--output", "-o", help="Also write the JSON report to this file.")
    ] = None,
    fail_under: Annotated[
        float | None, typer.Option(help="Exit with code 1 if any file scores below this (0–100).", min=0, max=100)
    ] = None,
    fail_on: Annotated[
        GateSeverity | None, typer.Option(help="Exit with code 1 if any finding has at least this severity.")
    ] = None,
    language: Annotated[
        Language | None,
        typer.Option("--language", "-l", help="Language of stdin input (default python). Files are detected by "
                     "extension."),
    ] = None,
    learn: Annotated[
        bool, typer.Option("--learn", help="Learning mode: for each kind of finding, the idea behind it and a "
                           "small exercise, with the answers at the end.")
    ] = False,
    lang: Annotated[
        TextLanguage | None, typer.Option("--lang", help="Language of --learn: en or id (Bahasa Indonesia). "
                                          "Default: $CODESLOP_LANG, else id on an Indonesian system, else en.")
    ] = None,
    fix: Annotated[
        bool, typer.Option("--fix", help="Show the findings Code Slop can repair automatically as a diff, then "
                           "ask before writing them to the file.")
    ] = False,
    yes: Annotated[
        bool, typer.Option("--yes", "-y", help="With --fix, write the fixes without asking.")
    ] = False,
    prove: Annotated[
        bool, typer.Option("--prove", help="With --fix, run the original and the fixed code on the same input and "
                           "report the measured speedup (Python functions in the sandbox; C/C++ programs built "
                           "with -O0).")
    ] = False,
    prove_input: Annotated[
        Path | None, typer.Option("--prove-input", help="With --prove, the standard input to run a C/C++ program "
                                  "on (default: empty).")
    ] = None,
    record: Annotated[
        bool, typer.Option("--record", help="Add each file's score to the score history (see `codeslop history`). "
                           "Unchanged files are not added again.")
    ] = False,
    tag: Annotated[
        str | None, typer.Option("--tag", help="With --record, label these runs, e.g. an assignment: tugas-3.")
    ] = None,
    history_file: Annotated[
        Path | None, typer.Option("--history", help="History file (default: $CODESLOP_HISTORY, else "
                                  ".codeslop/history.jsonl in the current folder).")
    ] = None,
    html: Annotated[
        Path | None, typer.Option("--html", help="Also write a self-contained HTML report to this file, to share "
                                  "(e.g. with a lecturer). Labels follow --lang.")
    ] = None,
    title: Annotated[
        str | None, typer.Option("--title", help="With --html, the report's title (e.g. your name and the "
                                 "assignment).")
    ] = None,
    watch: Annotated[
        bool, typer.Option("--watch", "-w", help="Keep running and analyse again every time a file is saved. "
                           "Ctrl+C to stop.")
    ] = False,
) -> None:
    """Analyse source files and report findings, metrics and a quality score."""
    err = Console(stderr=True)
    if title is not None and html is None:
        err.print("[bold red]error:[/] --title needs --html", highlight=False)
        raise typer.Exit(EXIT_INPUT_ERROR)
    if watch:
        problem = ("--watch cannot read stdin ('-')" if any(str(p) == "-" for p in paths)
                   else "--watch shows text; it cannot be combined with --format json" if output_format is
                   OutputFormat.json else "--watch cannot be combined with --fix" if fix or prove or yes else None)
        if problem:
            err.print(f"[bold red]error:[/] {problem}", highlight=False)
            raise typer.Exit(EXIT_INPUT_ERROR)
        if tag is not None and not record:
            err.print("[bold red]error:[/] --tag needs --record", highlight=False)
            raise typer.Exit(EXIT_INPUT_ERROR)
        try:
            collect_files(paths)
        except InputError as exc:
            err.print(f"[bold red]error:[/] {exc}", highlight=False)
            raise typer.Exit(EXIT_INPUT_ERROR) from None
        text_lang = lang.value if lang else learning.default_language()
        _watch(paths, explain=explain, listing=show_code or full_code or explain, full_code=full_code,
               learn=learn, lang=text_lang, record=record, tag=tag, history_file=history_file, html=html,
               title=title, output=output)
        raise typer.Exit(EXIT_OK)
    try:
        sources: list[str] = []
        reports = _run(paths, language.value if language else None, sources)
    except InputError as exc:
        err.print(f"[bold red]error:[/] {exc}", highlight=False)
        raise typer.Exit(EXIT_INPUT_ERROR) from None

    if (prove or prove_input) and not fix:
        err.print("[bold red]error:[/] --prove needs --fix", highlight=False)
        raise typer.Exit(EXIT_INPUT_ERROR)
    if tag is not None and not record:
        err.print("[bold red]error:[/] --tag needs --record", highlight=False)
        raise typer.Exit(EXIT_INPUT_ERROR)
    fixes = [fixing.plan(src, r) if r.parsed else None for r, src in zip(reports, sources, strict=True)] \
        if fix else []
    if prove:
        try:
            stdin = prove_input.read_bytes() if prove_input else b""
        except OSError as exc:
            err.print(f"[bold red]error:[/] cannot read {prove_input}: {exc.strerror}", highlight=False)
            raise typer.Exit(EXIT_INPUT_ERROR) from None
        for report, result in zip(reports, fixes, strict=True):
            if result is not None:
                fixing.prove(report, result, stdin)
    payload = _json_payload(reports)
    if fix:
        _add_fixes(payload, fixes)
    if learn and output_format is OutputFormat.json:
        _add_lessons(payload, lang.value if lang else learning.default_language())
    if output is not None:
        try:
            output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            err.print(f"[bold red]error:[/] cannot write {output}: {exc.strerror}", highlight=False)
            raise typer.Exit(EXIT_INPUT_ERROR) from None

    if record:
        recorded = _record(reports, sources, history.history_path(history_file), tag)
    if html is not None:
        _write_html(html, reports, sources, lang.value if lang else learning.default_language(), title,
                    history.history_path(history_file))

    if output_format is OutputFormat.json:
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    else:
        console = Console()
        listing = show_code or full_code or explain
        for report, source in zip(reports, sources, strict=True):
            render_report(console, report, explain=explain, source=source if listing else None, full_code=full_code)
            if learn and report.parsed:
                learning.render(console, report, lang.value if lang else learning.default_language())
        if len(reports) > 1:
            render_summary(console, reports)
        if output is not None:
            console.print(f"\nJSON report written to {output}", highlight=False)
        if html is not None:
            console.print(f"\nHTML report written to {html}", highlight=False)
    if record:
        render_recorded(Console(stderr=output_format is OutputFormat.json), recorded,
                        history.history_path(history_file))
    if fix:
        _apply_fixes(reports, fixes, yes=yes, quiet=output_format is OutputFormat.json)

    raise typer.Exit(_exit_code(reports, fail_under, fail_on))


def _add_lessons(payload: dict[str, Any], lang: str) -> None:
    for entry in payload.get("reports", [payload]):
        entry["lessons"] = learning.lessons_json(entry, lang)


def _add_fixes(payload: dict[str, Any], fixes: list) -> None:
    entries = payload.get("reports", [payload])
    for entry, result in zip(entries, fixes, strict=True):
        entry["fixes"] = result.to_dict() if result is not None else None
        if result is not None and result.proofs is not None:
            entry["fixes"]["proofs"] = [p.to_dict() for p in fixing.proofs_of(result)]


def _apply_fixes(reports: list[AnalysisReport], fixes: list, *, yes: bool, quiet: bool) -> None:
    """Show each file's fixes and write them: with --yes, or after a yes at the prompt."""
    console = Console(stderr=quiet)
    for report, result in zip(reports, fixes, strict=True):
        if result is None:
            continue
        name = report.filename or "<stdin>"
        if not quiet:
            fixing.render(console, result, name)
        if not result.changed or report.filename is None:
            continue
        if not yes:
            if quiet or not (sys.stdin.isatty() and sys.stdout.isatty()):
                console.print(f"[dim]Nothing was written. Run again with --fix --yes to apply these fixes to "
                              f"{name}.[/]", highlight=False)
                continue
            if not typer.confirm(f"Write these fixes to {name}?", default=False):
                console.print("[dim]Nothing was written.[/]")
                continue
        try:
            fixing.write(Path(report.filename), result)
        except OSError as exc:
            Console(stderr=True).print(f"[bold red]error:[/] cannot write {name}: {exc.strerror}", highlight=False)
            continue
        count = sum(not f.support for f in result.applied)
        console.print(f"[bold green]Fixed {count} finding{'s' if count != 1 else ''} in {name}.[/]", highlight=False)


def _record(reports: list[AnalysisReport], sources: list[str], path: Path, tag: str | None,
            ) -> history.RecordResult:
    try:
        return history.record(reports, sources, path, tag)
    except history.HistoryError as exc:
        Console(stderr=True).print(f"[bold red]error:[/] {exc}", highlight=False)
        raise typer.Exit(EXIT_INPUT_ERROR) from None


def _write_html(target: Path, reports: list[AnalysisReport], sources: list[str], lang: str, title: str | None,
                history_file: Path) -> None:
    """Write the shareable HTML report; each file's score history is included when there is one."""
    try:
        runs = history.select(history.load(history_file))
    except history.HistoryError:
        runs = {}
    keys = [history.file_key(r.filename, history_file) if r.filename else None for r in reports]
    page = html_report.render(reports, sources, lang=lang, title=title, history=runs, history_keys=keys)
    try:
        target.write_text(page, encoding="utf-8")
    except OSError as exc:
        Console(stderr=True).print(f"[bold red]error:[/] cannot write {target}: {exc.strerror}", highlight=False)
        raise typer.Exit(EXIT_INPUT_ERROR) from None


def _watch(paths: list[Path], *, explain: bool, listing: bool, full_code: bool, learn: bool, lang: str,
           record: bool, tag: str | None, history_file: Path | None, html: Path | None, title: str | None,
           output: Path | None) -> None:
    """Analyse at start and again after every save; show only what changed, with the score change."""
    console = Console()
    reports: dict[Path, AnalysisReport] = {}
    sources: dict[Path, str] = {}
    hist = history.history_path(history_file)

    def on_change(updated: list[Path], removed: list[Path], all_files: list[Path]) -> None:
        for path in removed:
            reports.pop(path, None)
            sources.pop(path, None)
        previous = {p: reports[p].score.overall for p in updated if p in reports and reports[p].parsed}
        fresh: list[Path] = []
        for path in updated:
            try:
                sources[path] = read_source(path)
                reports[path] = _analyze_one(sources[path], str(path))
                fresh.append(path)
            except InputError as exc:
                console.print(f"[bold red]error:[/] {exc}", highlight=False)
        if console.is_terminal:
            console.clear()
        stamp = datetime.now().strftime("%H:%M:%S")
        console.print(f"[dim]codeslop watch · {stamp} · {len(reports)} file{'s' if len(reports) != 1 else ''} · "
                      "Ctrl+C to stop[/]", highlight=False)
        for path in fresh:
            report = reports[path]
            render_report(console, report, explain=explain, source=sources[path] if listing else None,
                          full_code=full_code)
            if learn and report.parsed:
                learning.render(console, report, lang)
        changes = [(p, previous[p], reports[p].score.overall) for p in fresh
                   if p in previous and reports[p].parsed]
        if changes:
            console.print()
            for path, before, after in changes:
                arrow = Text.assemble(str(path), f"  {before:.1f} → {after:.1f}  ")
                arrow.append_text(render_delta(after - before))
                console.print(arrow, highlight=False)
        ordered = [reports[p] for p in all_files if p in reports]
        if len(ordered) > 1:
            render_summary(console, ordered)
        if record and fresh:
            try:
                result = history.record([reports[p] for p in fresh], [sources[p] for p in fresh], hist, tag)
                render_recorded(console, result, hist)
            except history.HistoryError as exc:
                console.print(f"[bold red]error:[/] {exc}", highlight=False)
        order = [p for p in all_files if p in reports]
        if html is not None and order:
            try:
                _write_html(html, [reports[p] for p in order], [sources[p] for p in order], lang, title, hist)
                console.print(f"[dim]HTML report updated: {html}[/]", highlight=False)
            except typer.Exit:
                pass
        if output is not None and order:
            payload = _json_payload([reports[p] for p in order])
            try:
                output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            except OSError as exc:
                console.print(f"[bold red]error:[/] cannot write {output}: {exc.strerror}", highlight=False)

    def on_error(message: str) -> None:
        console.print(f"[yellow]waiting:[/] {message}", highlight=False)

    watching.watch(paths, on_change, on_error, interval=WATCH_INTERVAL)


@app.command("history")
def history_command(
    paths: Annotated[
        list[Path] | None, typer.Argument(help="Files or folders to show (default: everything recorded).")
    ] = None,
    tag: Annotated[str | None, typer.Option("--tag", help="Only runs recorded with this tag.")] = None,
    history_file: Annotated[
        Path | None, typer.Option("--history", help="History file (default: $CODESLOP_HISTORY, else "
                                  ".codeslop/history.jsonl in the current folder).")
    ] = None,
    output_format: Annotated[OutputFormat, typer.Option("--format", "-f", help="Report format on stdout.")] = (
        OutputFormat.text
    ),
) -> None:
    """Show how each file's quality score changed over the runs recorded with `analyze --record`."""
    path = history.history_path(history_file)
    try:
        entries = history.load(path)
    except history.HistoryError as exc:
        Console(stderr=True).print(f"[bold red]error:[/] {exc}", highlight=False)
        raise typer.Exit(EXIT_INPUT_ERROR) from None
    keys = [history.file_key(str(p), path) for p in paths] if paths else None
    grouped = history.select(entries, keys, tag)
    if output_format is OutputFormat.json:
        sys.stdout.write(json.dumps({"history_file": str(path), "files": [
            {"file": f, **history.summary(runs), "entries": runs} for f, runs in grouped.items()]}, indent=2,
            ensure_ascii=False) + "\n")
    else:
        render_history(Console(), grouped, path, detailed=bool(paths) and len(grouped) == 1)
    raise typer.Exit(EXIT_OK)


@app.command("rules")
def rules_command() -> None:
    """List every static analysis rule."""
    render_rules(Console(), all_rules(), all_checks())


@app.command("bench")
def bench_command(
    path: Annotated[Path, typer.Argument(help="Python file containing the function, or a C/C++ program.")],
    function: Annotated[
        str | None, typer.Option("--function", "-F", help="Python: top-level function taking one argument. "
                                 "Not used for C/C++, where the whole program runs.")
    ] = None,
    input_kind: Annotated[
        str, typer.Option("--input", "-i", help=f"Generated input: {', '.join(INPUT_KINDS)}. A C/C++ program "
                          "reads it on stdin: n on the first line, then the values.")
    ] = "list[int]",
    sizes: Annotated[
        str | None, typer.Option(help="Comma-separated input sizes, increasing (default 100,1000,10000 for "
                                 "Python, 1000,10000,100000 for C/C++).")
    ] = None,
    against: Annotated[
        Path | None, typer.Option("--against", "-a", help="Second version to run on identical inputs.")
    ] = None,
    stdin_files: Annotated[
        list[Path] | None, typer.Option("--stdin", help="C/C++: run on this input file instead of generated "
                                        "input. Repeat for several sizes, smallest first.")
    ] = None,
    runs: Annotated[int, typer.Option("--runs", help="C/C++: runs per input size (median is reported).",
                                      min=1, max=50)] = 5,
    optimization: Annotated[
        str, typer.Option("--opt", help="C/C++: compiler optimisation level (0, 1, 2, 3 or s).")
    ] = "0",
    output_format: Annotated[OutputFormat, typer.Option("--format", "-f", help="Report format on stdout.")] = (
        OutputFormat.text
    ),
) -> None:
    """Measure time, memory and output in an isolated process: a Python function, or a whole C/C++ program on
    stdin. Optionally compare against another version on identical inputs."""
    err = Console(stderr=True)
    language = codeslop_engine.detect_language(path.name)
    try:
        if language in ("c", "cpp"):
            payload, failed = _bench_program(path, language, input_kind, sizes, against, stdin_files or [], runs,
                                             optimization, function)
        elif stdin_files or optimization != "0" or runs != 5:
            raise InputError("--stdin, --runs and --opt are for C/C++ programs")
        else:
            if function is None:
                raise InputError("--function is required for a Python file")
            spec = BenchmarkSpec(function=function, input_kind=input_kind,
                                 sizes=_parse_sizes(sizes or "100,1000,10000"))
            original = read_source(path)
            if against is None:
                run, isolated = benchmark(original, spec)
                payload = {"spec": {**spec.__dict__, "sizes": list(spec.sizes)}, "original": run.to_dict(),
                           "network_isolated": isolated, "notes": BENCH_NOTES}
                failed = not run.ok
            else:
                result = compare_benchmarks(original, read_source(against), spec)
                payload = result.to_dict()
                failed = not (result.original.ok and result.proposed.ok) or result.all_outputs_match is False
    except ValueError as exc:  # includes BenchmarkSpecError and bad --sizes
        err.print(f"[bold red]error:[/] {exc}", highlight=False)
        raise typer.Exit(EXIT_INPUT_ERROR) from None
    except InputError as exc:
        err.print(f"[bold red]error:[/] {exc}", highlight=False)
        raise typer.Exit(EXIT_INPUT_ERROR) from None
    except SandboxError as exc:
        err.print(f"[bold red]error:[/] {exc}", highlight=False)
        raise typer.Exit(EXIT_BENCH_FAILED) from None

    if output_format is OutputFormat.json:
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    else:
        render_benchmark(Console(), payload, original_name=str(path), proposed_name=str(against) if against else None)
    raise typer.Exit(EXIT_BENCH_FAILED if failed else EXIT_OK)


def _parse_sizes(sizes: str) -> tuple[int, ...]:
    try:
        return tuple(int(s) for s in sizes.split(",") if s.strip())
    except ValueError:
        raise ValueError("--sizes must be comma-separated integers.") from None


def _bench_program(path: Path, language: str, input_kind: str, sizes: str | None, against: Path | None,
                   stdin_files: list[Path], runs: int, optimization: str, function: str | None,
                   ) -> tuple[dict[str, Any], bool]:
    if function is not None:
        raise InputError("--function is for Python; a C/C++ benchmark runs the whole program")
    if stdin_files and sizes:
        raise InputError("give either --sizes (generated input) or --stdin files, not both")
    if against is not None and codeslop_engine.detect_language(against.name) != language:
        raise InputError(f"{against}: --against must be in the same language as {path}")
    spec = ProgramSpec(input_kind=input_kind, sizes=_parse_sizes(sizes or "1000,10000,100000"),
                       stdin_files=tuple(str(p) for p in stdin_files), runs=runs, optimization=optimization)
    payload = benchmark_program(read_source(path), language, spec,
                                against=read_source(against) if against is not None else None,
                                include_dir=str(path.resolve().parent), names=(str(path), str(against)))
    proposed = payload.get("proposed")
    failed = not payload["original"]["ok"] or (proposed is not None and not proposed["ok"]) \
        or payload.get("all_outputs_match") is False
    return payload, failed


def _run(paths: list[Path], language: str | None = None, sources: list[str] | None = None) -> list[AnalysisReport]:
    """Analyse every input; when ``sources`` is given, each file's text is appended to it in order."""
    sources = [] if sources is None else sources
    if [str(p) for p in paths] == ["-"]:
        sources.append(sys.stdin.read())
        return [_analyze_one(sources[-1], None, language or "python")]
    if any(str(p) == "-" for p in paths):
        raise InputError("'-' (stdin) cannot be combined with other paths")
    if language is not None:
        raise InputError("--language applies to stdin ('-') only; files are detected by their extension")
    reports = []
    for path in collect_files(paths):
        sources.append(read_source(path))
        reports.append(_analyze_one(sources[-1], str(path)))
    return reports


def _analyze_one(source: str, filename: str | None, language: str | None = None) -> AnalysisReport:
    try:
        return analyze(source, filename=filename, language=language)
    except (UnsupportedLanguageError, SourceTooLargeError) as exc:
        raise InputError(f"{filename or '<stdin>'}: {exc}") from exc


def _json_payload(reports: list[AnalysisReport]) -> dict[str, Any]:
    """One input gives exactly the engine's report (same shape as the API); several give a wrapper."""
    if len(reports) == 1:
        return reports[0].to_dict()
    scored = [r.score.overall for r in reports if r.parsed and r.score]
    return {
        "schema_version": reports[0].schema_version,
        "engine_version": codeslop_engine.__version__,
        "summary": {
            "files": len(reports),
            "parsed": len(scored),
            "findings": sum(len(r.findings) for r in reports),
            "mean_score": round(sum(scored) / len(scored), 2) if scored else None,
        },
        "reports": [r.to_dict() for r in reports],
    }


def _exit_code(reports: list[AnalysisReport], fail_under: float | None, fail_on: GateSeverity | None) -> int:
    if any(not r.parsed for r in reports):
        return EXIT_SYNTAX_ERROR
    if fail_under is not None and any(r.score.overall < fail_under for r in reports):
        return EXIT_GATE_FAILED
    if fail_on is not None:
        threshold = SEVERITY_RANK[fail_on.value]
        if any(SEVERITY_RANK[f.severity.value] >= threshold for r in reports for f in r.findings):
            return EXIT_GATE_FAILED
    return EXIT_OK


if __name__ == "__main__":
    app()
