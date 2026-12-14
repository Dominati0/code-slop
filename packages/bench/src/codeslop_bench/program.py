"""Benchmarking whole C and C++ programs (``codeslop bench prog.c``).

A lab program reads its input from standard input and prints its answer, so a C/C++ benchmark builds the file
once (-O0 by default, as a lab build usually is) and runs the binary on inputs of growing size: generated ones
("n on the first line, then the values") or files the user gives. Each size is run a few times; the report gives
the median wall time, the peak resident memory of the run, a digest of what it printed and its exit status, and
the observed growth over the sizes. With a second version, both are run on identical inputs and compared.

The payload has the same shape as a Python benchmark, so the CLI renders both the same way. Runs are limited in
CPU time, memory, output and wall time, and have no network where the machine can isolate it. Measurements are
evidence on this machine and these inputs, never a proof of complexity.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import random
import shutil
import signal
import statistics
import string
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .runner import MAX_SIZES, BenchmarkRun, BenchmarkSpecError, SizeResult, observed_growth
from .sandbox import Limits, SandboxError, network_isolation_available

PROGRAM_INPUT_KINDS = ("list[int]", "sorted list[int]", "list[str]", "str", "int")
MAX_PROGRAM_N = 10_000_000
OPTIMIZATION_LEVELS = ("0", "1", "2", "3", "s")
_COMPILERS = {"c": ("cc", "gcc", "clang"), "cpp": ("c++", "g++", "clang++")}

PROGRAM_NOTES = [
    "Each size is the median wall time of whole-program runs (start-up included) on the machine that ran them; "
    "other load adds noise. Compare versions measured together, not numbers from different runs.",
    "Matching output on these inputs is evidence of equivalence, not proof. Inputs outside these are not covered.",
    "Peak memory is the largest resident set of one run, so it includes the program's start-up footprint.",
]


@dataclass(frozen=True)
class ProgramSpec:
    """What to run: generated inputs of ``sizes`` (``input_kind``) or the given ``stdin_files``."""

    input_kind: str = "list[int]"
    sizes: tuple[int, ...] = (1_000, 10_000, 100_000)
    stdin_files: tuple[str, ...] = ()
    runs: int = 5
    optimization: str = "0"
    seed: int = 1

    def validate(self) -> None:
        if self.stdin_files:
            if len(self.stdin_files) > MAX_SIZES:
                raise BenchmarkSpecError(f"Give at most {MAX_SIZES} input files.")
        else:
            if self.input_kind not in PROGRAM_INPUT_KINDS:
                raise BenchmarkSpecError(f"input_kind must be one of: {', '.join(PROGRAM_INPUT_KINDS)}.")
            if not 1 <= len(self.sizes) <= MAX_SIZES:
                raise BenchmarkSpecError(f"Give between 1 and {MAX_SIZES} input sizes.")
            if any(not 0 <= n <= MAX_PROGRAM_N for n in self.sizes):
                raise BenchmarkSpecError(f"Input sizes must be between 0 and {MAX_PROGRAM_N:,}.")
            if list(self.sizes) != sorted(set(self.sizes)):
                raise BenchmarkSpecError("Input sizes must be distinct and increasing.")
        if not 1 <= self.runs <= 50:
            raise BenchmarkSpecError("The number of runs per size must be between 1 and 50.")
        if self.optimization not in OPTIMIZATION_LEVELS:
            raise BenchmarkSpecError(f"The optimisation level must be one of: {', '.join(OPTIMIZATION_LEVELS)}.")

    def to_dict(self) -> dict[str, Any]:
        return {"function": "program", "input_kind": "stdin files" if self.stdin_files else self.input_kind,
                "sizes": list(self.sizes) if not self.stdin_files else [], "stdin_files": list(self.stdin_files),
                "runs": self.runs, "optimization": f"-O{self.optimization}", "seed": self.seed}


def make_stdin(kind: str, n: int, seed: int = 1) -> bytes:
    """The generated standard input for size ``n``: the count on the first line, then the values."""
    rng = random.Random(seed * 1_000_003 + n)
    if kind == "int":
        return f"{n}\n".encode()
    if kind == "str":
        return f"{n}\n{''.join(rng.choices(string.ascii_lowercase, k=n))}\n".encode()
    if kind == "list[str]":
        words = ("".join(rng.choices(string.ascii_lowercase, k=8)) for _ in range(n))
        return f"{n}\n{' '.join(words)}\n".encode()
    values = [rng.randrange(n or 1) for _ in range(n)]
    if kind == "sorted list[int]":
        values.sort()
    elif kind != "list[int]":
        raise BenchmarkSpecError(f"input_kind must be one of: {', '.join(PROGRAM_INPUT_KINDS)}.")
    return f"{n}\n{' '.join(map(str, values))}\n".encode()


def compiler_for(language: str) -> str | None:
    return next((c for c in _COMPILERS.get(language, ()) if shutil.which(c)), None)


def build(source: str, language: str, workdir: str, label: str, optimization: str = "0",
          include_dir: str | None = None, display_name: str | None = None) -> str:
    """Compile ``source`` into ``workdir``; returns the binary's path or raises BenchmarkSpecError."""
    compiler = compiler_for(language)
    if compiler is None:
        raise BenchmarkSpecError("No C/C++ compiler was found (cc, gcc or clang).")
    if "main" not in source:
        raise BenchmarkSpecError("The file has no `main`, so it cannot be run on its own.")
    src = Path(workdir) / f"{label}{'.c' if language == 'c' else '.cpp'}"
    src.write_text(source, encoding="utf-8")
    exe = Path(workdir) / label
    extra = ["-I", include_dir] if include_dir else []
    try:
        done = subprocess.run([compiler, f"-O{optimization}", "-w", *extra, "-o", str(exe), str(src), "-lm"],
                              capture_output=True, text=True, timeout=120, check=False)
    except subprocess.TimeoutExpired:
        raise BenchmarkSpecError(f"Building the {label} version took longer than 120 s.") from None
    if done.returncode != 0:
        first = next((ln for ln in done.stderr.splitlines() if "error" in ln), done.stderr[:200])
        first = first.replace(str(src), display_name or src.name).strip()
        raise BenchmarkSpecError(f"The {label} version does not build: {first}")
    return str(exe)


@dataclass
class _Run:
    ns: int
    max_rss: int
    stdout: bytes
    returncode: int
    timed_out: bool


#: A tiny launcher built next to the program: it sets the limits, runs the program as its own child and reports
#: that child's wall time, peak resident memory and exit status. Measuring from a separate small process keeps the
#: Python interpreter's memory out of the figure (a child forked from Python starts with Python's resident set).
_LAUNCHER = r"""
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static void cap(int what, rlim_t value) { struct rlimit r; r.rlim_cur = r.rlim_max = value; setrlimit(what, &r); }

int main(int argc, char **argv) {
    if (argc < 4) return 2;
    struct timespec a, b;
    clock_gettime(CLOCK_MONOTONIC, &a);
    pid_t pid = fork();
    if (pid < 0) return 3;
    if (pid == 0) {
        cap(RLIMIT_CPU, (rlim_t)atoll(argv[1]));
        cap(RLIMIT_AS, (rlim_t)atoll(argv[2]));
        cap(RLIMIT_CORE, 0);
        int null = open("/dev/null", O_WRONLY);
        if (null >= 0) dup2(null, 2);
        execv(argv[3], argv + 3);
        _exit(127);
    }
    int status;
    struct rusage usage;
    if (wait4(pid, &status, 0, &usage) < 0) return 4;
    clock_gettime(CLOCK_MONOTONIC, &b);
    long long ns = (long long)(b.tv_sec - a.tv_sec) * 1000000000LL + (b.tv_nsec - a.tv_nsec);
    int code = WIFEXITED(status) ? WEXITSTATUS(status) : -WTERMSIG(status);
    fprintf(stderr, "codeslop-run %lld %ld %d\n", ns, (long)usage.ru_maxrss, code);
    return 0;
}
"""


def _build_launcher(workdir: str) -> str:
    compiler = compiler_for("c")
    if compiler is None:
        raise BenchmarkSpecError("No C compiler was found (cc, gcc or clang) to run the program.")
    src = Path(workdir) / "launcher.c"
    src.write_text(_LAUNCHER, encoding="utf-8")
    exe = Path(workdir) / "launcher"
    done = subprocess.run([compiler, "-O1", "-w", "-o", str(exe), str(src)], capture_output=True, text=True,
                          timeout=60, check=False)
    if done.returncode != 0:
        raise SandboxError(f"The run launcher could not be built: {done.stderr.strip()[:200]}")
    return str(exe)


def _run_once(launcher: str, binary: str, stdin_path: str, limits: Limits, isolated: bool, cwd: str) -> _Run:
    command = [launcher, str(limits.cpu_seconds), str(limits.memory_bytes), binary]
    if isolated:
        command = ["unshare", "-rn", *command]
    with open(stdin_path, "rb") as stdin, tempfile.TemporaryFile() as out:
        proc = subprocess.Popen(command, stdin=stdin, stdout=out, stderr=subprocess.PIPE, cwd=cwd,
                                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, start_new_session=True)
        try:
            _, err = proc.communicate(timeout=limits.wall_seconds)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            return _Run(int(limits.wall_seconds * 1e9), 0, b"", -signal.SIGKILL, True)
        out.seek(0)
        stdout = out.read(limits.output_bytes + 1)
    line = next((ln for ln in err.decode(errors="replace").splitlines() if ln.startswith("codeslop-run ")), None)
    if line is None:
        raise SandboxError(f"The program could not be started (launcher exit status {proc.returncode}).")
    ns, rss, code = (int(v) for v in line.split()[1:])
    if code == 127:
        raise SandboxError("The program could not be started.")
    # ru_maxrss is in kilobytes on Linux and bytes on macOS
    return _Run(ns, rss if sys.platform == "darwin" else rss * 1024, stdout, code, False)


def _inputs(spec: ProgramSpec, workdir: str) -> list[tuple[int, str]]:
    """(n, path) for each input. For given files, n is the file's size in bytes."""
    if spec.stdin_files:
        found = []
        for name in spec.stdin_files:
            path = Path(name)
            if not path.is_file():
                raise BenchmarkSpecError(f"{name}: no such input file.")
            found.append((path.stat().st_size, str(path.resolve())))
        return found
    paths = []
    for n in spec.sizes:
        path = Path(workdir) / f"input-{n}.txt"
        path.write_bytes(make_stdin(spec.input_kind, n, spec.seed))
        paths.append((n, str(path)))
    return paths


def _measure(launcher: str, binary: str, inputs: list[tuple[int, str]], spec: ProgramSpec, limits: Limits,
             isolated: bool, cwd: str) -> BenchmarkRun:
    results: list[SizeResult] = []
    for n, path in inputs:
        runs: list[_Run] = []
        for _ in range(spec.runs):
            run = _run_once(launcher, binary, path, limits, isolated, cwd)
            error = _failure(run, limits)
            if error:
                return BenchmarkRun(False, results, None, {"stage": "run", "error": error[0], "message": error[1],
                                                           "line": None, "n": n})
            runs.append(run)
        times = [r.ns for r in runs]
        last = runs[-1]
        digest = hashlib.sha256(last.stdout + f"\nexit {last.returncode}".encode()).hexdigest()[:16]
        results.append(SizeResult(
            n=n, median_ns=statistics.median(times), min_ns=min(times), max_ns=max(times), samples=len(times),
            loops=1, peak_memory_bytes=max(r.max_rss for r in runs), output_digest=digest,
            output={"type": "stdout", "length": len(last.stdout), "exit": last.returncode,
                    "input": Path(path).name if spec.stdin_files else None}))
    return BenchmarkRun(True, results, observed_growth(results) if not spec.stdin_files else None)


def _failure(run: _Run, limits: Limits) -> tuple[str, str] | None:
    if run.timed_out:
        return "Timeout", f"the run took longer than {limits.wall_seconds:g} s"
    if run.returncode in (-signal.SIGXCPU, -signal.SIGKILL):
        return "CPU limit", f"the run was stopped by the {limits.cpu_seconds} s CPU limit"
    if run.returncode < 0:
        name = signal.Signals(-run.returncode).name if -run.returncode in signal.valid_signals() else "a signal"
        return "Crash", f"the program was killed by {name}"
    if len(run.stdout) > limits.output_bytes:
        return "Output limit", f"the program printed more than {limits.output_bytes:,} bytes"
    return None


def benchmark_program(source: str, language: str, spec: ProgramSpec, *, against: str | None = None,
                      limits: Limits | None = None, include_dir: str | None = None,
                      names: tuple[str, str] = ("original", "proposed")) -> dict[str, Any]:
    """Build and run one version (or two, on identical inputs). Returns the CLI/API benchmark payload."""
    if language not in _COMPILERS:
        raise BenchmarkSpecError(f"Program benchmarks are for C and C++, not {language}.")
    spec.validate()
    limits = limits or Limits(wall_seconds=10.0, cpu_seconds=10)
    isolated = network_isolation_available()
    with tempfile.TemporaryDirectory(prefix="codeslop-bench-c-") as workdir:
        binaries = [build(source, language, workdir, "original", spec.optimization, include_dir, names[0])]
        if against is not None:
            binaries.append(build(against, language, workdir, "proposed", spec.optimization, include_dir, names[1]))
        launcher = _build_launcher(workdir)
        inputs = _inputs(spec, workdir)
        run_dir = Path(workdir) / "run"
        run_dir.mkdir()
        try:
            runs = [_measure(launcher, b, inputs, spec, limits, isolated, str(run_dir)) for b in binaries]
        except OSError as exc:
            raise SandboxError(f"The program could not be started: {exc.strerror}") from None
    payload: dict[str, Any] = {"spec": spec.to_dict(), "language": language, "original": runs[0].to_dict(),
                               "network_isolated": isolated, "limits": limits.to_dict(), "notes": PROGRAM_NOTES}
    if against is None:
        return payload
    rows = []
    for a, b in zip(runs[0].results, runs[1].results, strict=False):
        rows.append({"n": a.n, "outputs_match": a.output_digest == b.output_digest,
                     "speedup": round(a.median_ns / b.median_ns, 2) if b.median_ns > 0 else None,
                     "memory_ratio": round(b.peak_memory_bytes / a.peak_memory_bytes, 2)
                     if a.peak_memory_bytes > 0 else None})
    both_ok = runs[0].ok and runs[1].ok
    payload.update({"proposed": runs[1].to_dict(), "sizes": rows,
                    "all_outputs_match": all(r["outputs_match"] for r in rows) if rows and both_ok else None})
    return payload
