"""`codeslop analyze --fix`: show the engine's automatic fixes as a diff and write them only when asked."""

from __future__ import annotations

import difflib
import shutil
import subprocess
import tempfile
from pathlib import Path

from codeslop_bench.prove import NOTE as PROOF_NOTE
from codeslop_bench.prove import Proof, prove_program, prove_python
from codeslop_engine import AnalysisReport, get_rule
from codeslop_engine.fixes import FixResult, fix_source
from codeslop_engine.models import Dimension
from rich.console import Console
from rich.syntax import Syntax
from rich.text import Text

_COMPILERS = {"c": ("cc", "gcc", "clang"), "cpp": ("c++", "g++", "clang++")}
_SUFFIX = {"c": ".c", "cpp": ".cpp"}


def plan(source: str, report: AnalysisReport) -> FixResult:
    """The engine's fixes for one file, rejected as a whole if they stop a C/C++ file from compiling."""
    result = fix_source(source, filename=report.filename, language=report.language, report=report)
    if result.changed and report.language in _COMPILERS:
        broken = compile_error(result.fixed, report.language, report.filename)
        if broken and not compile_error(source, report.language, report.filename):
            result.rejected = f"the fixed file no longer compiles ({broken}); nothing was changed"
            result.fixed, result.applied = source, []
    return result


#: Fixes that are about speed; --prove measures the code they touch.
def _speeds_up(rule_id: str) -> bool:
    spec = get_rule(rule_id)
    return rule_id == "CS041" or (spec is not None and spec.dimension is Dimension.EFFICIENCY)


def prove(report: AnalysisReport, result: FixResult, stdin: bytes) -> None:
    """Measure the original against the fixed code; the proofs are stored on the result (``result.proofs``)."""
    fixes = [f for f in result.applied if not f.support and _speeds_up(f.rule_id)]
    result.proofs = []
    if not fixes or not result.changed:
        return
    if report.language == "python":
        functions = []
        for fix in fixes:
            for fn in report.metrics.functions if report.metrics else []:
                last = fn.location.end_line or fn.location.line
                if fn.location.line <= fix.line <= last and "." not in fn.qualified_name:
                    functions.append(fn.qualified_name)
        if functions:
            result.proofs = prove_python(result.original, result.fixed, functions)
    elif report.language in _COMPILERS:
        include = str(Path(report.filename).resolve().parent) if report.filename else None
        result.proofs = [prove_program(result.original, result.fixed, report.language, stdin, include)]


def proofs_of(result: FixResult) -> list[Proof]:
    return result.proofs or []


def compile_error(source: str, language: str, filename: str | None) -> str | None:
    """The first compiler error for `source` (syntax and types only, nothing is built), or None. None as well
    when no compiler is installed: the check is a safety net, not a requirement."""
    compiler = next((c for c in _COMPILERS[language] if shutil.which(c)), None)
    if compiler is None:
        return None
    include = ["-I", str(Path(filename).resolve().parent)] if filename else []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"check{_SUFFIX[language]}"
        path.write_text(source, encoding="utf-8")
        try:
            run = subprocess.run([compiler, "-fsyntax-only", "-w", *include, str(path)], capture_output=True,
                                 text=True, timeout=30, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return None
    if run.returncode == 0:
        return None
    first = next((line for line in run.stderr.splitlines() if "error" in line), run.stderr.strip()[:200])
    return first.split("error:", 1)[-1].strip() or "compiler error"


def diff(result: FixResult, name: str) -> str:
    return "".join(difflib.unified_diff(result.original.splitlines(keepends=True),
                                        result.fixed.splitlines(keepends=True),
                                        fromfile=f"{name} (now)", tofile=f"{name} (fixed)", n=2))


def render(console: Console, result: FixResult, name: str) -> None:
    console.print()
    if result.rejected:
        console.print(Text(f"Automatic fixes: {result.rejected}.", style="bold yellow"))
        return
    if not result.applied:
        console.print(Text("Automatic fixes: none of these findings can be fixed automatically; follow the "
                           "suggestions above.", style="dim"))
        return
    fixes = [f for f in result.applied if not f.support]
    console.print(Text(f"Automatic fixes ({len(fixes)})", style="bold green"))
    for fix in result.applied:
        mark = "+" if fix.support else ("✓" if fix.resolved else "~")
        console.print(Text.assemble((f"  {mark} line {fix.line} ", "green"), (f"{fix.rule_id}  " if not fix.support
                                                                              else "", "bold"), fix.title))
        if fix.note:
            console.print(Text(f"      note: {fix.note}", style="dim"))
    console.print()
    console.print(Syntax(diff(result, name), "diff", theme="ansi_light", background_color="default"))
    if result.before and result.after and result.before.score and result.after.score:
        console.print(Text(f"Score after the fixes: {result.before.score.overall:.1f} → "
                           f"{result.after.score.overall:.1f}", style="bold"))
    _render_proofs(console, result)
    left = list(result.after.findings) if result.after else []
    if left:
        console.print(Text(f"{len(left)} finding(s) still need a human: see the suggestions above.", style="dim"))


def write(path: Path, result: FixResult) -> None:
    path.write_text(result.fixed, encoding="utf-8")


def _duration(ns: float | None) -> str:
    if ns is None:
        return "–"
    for unit, scale in (("s", 1e9), ("ms", 1e6), ("µs", 1e3)):
        if ns >= scale:
            return f"{ns / scale:.3g} {unit}"
    return f"{ns:.3g} ns"


def _render_proofs(console: Console, result: FixResult) -> None:
    if result.proofs is None:
        return
    proofs = result.proofs
    console.print()
    if not proofs:
        console.print(Text("Measured speedup: none of these fixes is about speed, so there is nothing to measure.",
                           style="dim"))
        return
    console.print(Text("Measured speedup (original vs fixed)", style="bold"))
    for p in proofs:
        if not p.ok:
            console.print(Text.assemble((f"  {p.target}: ", "bold"), ("not measured: ", "yellow"), p.detail))
            continue
        same = ("same output" if p.same_output else "OUTPUT DIFFERS") if p.same_output is not None else ""
        console.print(Text.assemble(
            (f"  {p.target}: ", "bold"),
            (f"{p.speedup}× faster" if p.speedup and p.speedup >= 1 else f"{p.speedup}× (not faster)",
             "bold green" if p.speedup and p.speedup >= 1.1 else "yellow"),
            f"  {_duration(p.original_ns)} → {_duration(p.fixed_ns)}  ",
            (same, "green" if p.same_output else "bold red")))
        console.print(Text(f"    {p.detail}", style="dim"))
    console.print(Text(PROOF_NOTE, style="dim italic"))
