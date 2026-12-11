"""Measured proof for automatic fixes (``codeslop analyze --fix --prove``): run the original and the fixed code on
the same input and report the speedup and whether the output stayed the same.

Python: every top-level function a fix touched that takes one argument is benchmarked in the sandbox
(``compare_benchmarks``) with the first generated input kind the original accepts. C and C++: both versions are
compiled without optimisation (as a lab build usually is) and run as whole programs on the same standard input,
under CPU, memory and time limits.

A measurement is evidence on this machine and these inputs, never a proof of complexity: the report says so.
"""

from __future__ import annotations

import ast
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .runner import INPUT_KINDS, BenchmarkSpec, benchmark, compare_benchmarks
from .sandbox import SandboxError

PROBE_SIZES = (100,)
PYTHON_SIZES = (1_000, 10_000, 100_000)
C_RUNS = 5
C_TIMEOUT_SECONDS = 10.0
C_MEMORY_BYTES = 512 * 1024 * 1024
MEASURABLE_NS = 20_000_000  # below ~20 ms a whole-program run is mostly process start-up and noise
_COMPILERS = {"c": ("cc", "gcc", "clang"), "cpp": ("c++", "g++", "clang++")}


@dataclass
class Proof:
    target: str  # function name, or "program"
    ok: bool
    speedup: float | None = None  # original time / fixed time; > 1 means the fix is faster
    same_output: bool | None = None
    original_ns: float | None = None
    fixed_ns: float | None = None
    detail: str = ""  # how it was measured, or why it could not be
    sizes: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


NOTE = ("Measured on this machine with these inputs: evidence, not a proof of complexity. Equal outputs on these "
        "inputs do not cover every input.")


# ── Python ──────────────────────────────────────────────────────────────────────────────────────────────────


def one_argument_functions(source: str) -> set[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    names = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            a = node.args
            positional = a.posonlyargs + a.args
            if len(positional) - len(a.defaults) <= 1 and positional and not any(d is None for d in a.kw_defaults):
                names.add(node.name)
    return names


def prove_python(original: str, fixed: str, functions: list[str]) -> list[Proof]:
    """Benchmark each named function in both versions on generated inputs."""
    proofs = []
    usable = one_argument_functions(original) & one_argument_functions(fixed)
    for name in dict.fromkeys(functions):
        if name not in usable:
            proofs.append(Proof(name, False, detail="not a top-level function taking one argument, so there is "
                                                    "no input to generate; measure it with `codeslop bench`"))
            continue
        kind = _accepted_kind(original, name)
        if kind is None:
            proofs.append(Proof(name, False, detail=f"none of the generated inputs ({', '.join(INPUT_KINDS)}) "
                                                    "run without an error"))
            continue
        try:
            result = compare_benchmarks(original, fixed, BenchmarkSpec(name, kind, PYTHON_SIZES, 1, 0.5))
        except (SandboxError, ValueError) as exc:
            proofs.append(Proof(name, False, detail=f"the benchmark could not run: {exc}"))
            continue
        if not (result.original.ok and result.proposed.ok) or not result.sizes:
            failed = result.proposed if result.original.ok else result.original
            proofs.append(Proof(name, False, detail=f"the run failed: {(failed.error or {}).get('message', '')}"))
            continue
        last = result.sizes[-1]
        proofs.append(Proof(
            name, True, speedup=last.speedup, same_output=result.all_outputs_match,
            original_ns=result.original.results[-1].median_ns, fixed_ns=result.proposed.results[-1].median_ns,
            detail=f"{name}({kind}), median of repeated calls in the sandbox, n = "
                   f"{', '.join(f'{s.n:,}' for s in result.sizes)}",
            sizes=[{"n": s.n, "speedup": s.speedup, "same_output": s.outputs_match} for s in result.sizes]))
    return proofs


def _accepted_kind(source: str, name: str) -> str | None:
    for kind in INPUT_KINDS:
        try:
            run, _ = benchmark(source, BenchmarkSpec(name, kind, PROBE_SIZES, 1, 0.05))
        except (SandboxError, ValueError):
            continue
        if run.ok:
            return kind
    return None


# ── C and C++ ───────────────────────────────────────────────────────────────────────────────────────────────


def compiler_for(language: str) -> str | None:
    return next((c for c in _COMPILERS.get(language, ()) if shutil.which(c)), None)


def prove_program(original: str, fixed: str, language: str, stdin: bytes = b"",
                  include_dir: str | None = None) -> Proof:
    """Compile both versions (-O0) and run each C_RUNS times on ``stdin``; compare time and output."""
    compiler = compiler_for(language)
    if compiler is None:
        return Proof("program", False, detail="no C/C++ compiler found (cc, gcc or clang)")
    if "main" not in original:
        return Proof("program", False, detail="the file has no `main`, so it cannot be run on its own")
    suffix = ".c" if language == "c" else ".cpp"
    with tempfile.TemporaryDirectory() as tmp:
        binaries = []
        for label, code in (("original", original), ("fixed", fixed)):
            src = Path(tmp) / f"{label}{suffix}"
            src.write_text(code, encoding="utf-8")
            exe = Path(tmp) / label
            extra = ["-I", include_dir] if include_dir else []
            build = subprocess.run([compiler, "-O0", "-w", *extra, "-o", str(exe), str(src), "-lm"],
                                   capture_output=True, text=True, timeout=60, check=False)
            if build.returncode != 0:
                first = next((ln for ln in build.stderr.splitlines() if "error" in ln), build.stderr[:200])
                return Proof("program", False, detail=f"the {label} version does not build: {first.strip()}")
            binaries.append(str(exe))
        try:
            a_times, a_out = _timed_runs(binaries[0], stdin)
            b_times, b_out = _timed_runs(binaries[1], stdin)
        except subprocess.TimeoutExpired:
            return Proof("program", False, detail=f"a run took longer than {C_TIMEOUT_SECONDS:.0f} s")
    a, b = statistics.median(a_times), statistics.median(b_times)
    how = (f"whole program built with -O0, median of {C_RUNS} runs on "
           f"{'the given input' if stdin else 'empty input'} ({len(stdin):,} bytes)")
    if a < MEASURABLE_NS and b < MEASURABLE_NS:
        return Proof("program", False, same_output=a_out == b_out, original_ns=a, fixed_ns=b,
                     detail=f"{how}: both finish in under 20 ms, too fast to tell apart; give a larger input "
                            "with --stdin")
    return Proof("program", True, speedup=round(a / b, 2) if b > 0 else None, same_output=a_out == b_out,
                 original_ns=a, fixed_ns=b, detail=how)


def _limit() -> None:  # pragma: no cover - runs in the child
    import resource

    for limit, value in ((resource.RLIMIT_CPU, int(C_TIMEOUT_SECONDS) + 1), (resource.RLIMIT_AS, C_MEMORY_BYTES)):
        try:
            resource.setrlimit(limit, (value, value))
        except (ValueError, OSError):  # macOS refuses RLIMIT_AS; the wall-clock timeout still applies
            pass


def _timed_runs(binary: str, stdin: bytes) -> tuple[list[float], bytes]:
    times, output = [], b""
    for _ in range(C_RUNS):
        start = time.perf_counter_ns()
        run = subprocess.run([binary], input=stdin, capture_output=True, timeout=C_TIMEOUT_SECONDS, check=False,
                             preexec_fn=_limit if sys.platform != "win32" else None,
                             env={"PATH": os.environ.get("PATH", ""), "LC_ALL": "C"})
        times.append(time.perf_counter_ns() - start)
        output = run.stdout + f"\nexit {run.returncode}".encode()
    return times, output
