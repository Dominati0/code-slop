"""Public benchmarking API: validate a spec, run it in the sandbox, and compare two versions."""

from __future__ import annotations

import ast
import math
from dataclasses import dataclass, field
from typing import Any

from .sandbox import Limits, run_job

INPUT_KINDS = ("list[int]", "sorted list[int]", "list[str]", "str", "int")
MAX_SIZES = 6
DEFAULT_MAX_N = 1_000_000


class BenchmarkSpecError(ValueError):
    """The request cannot be benchmarked as given."""


@dataclass(frozen=True)
class BenchmarkSpec:
    function: str
    input_kind: str = "list[int]"
    sizes: tuple[int, ...] = (100, 1_000, 10_000)
    seed: int = 1
    budget_seconds_per_size: float = 1.0

    def validate(self, max_n: int = DEFAULT_MAX_N) -> None:
        if not self.function.isidentifier():
            raise BenchmarkSpecError("The function name is not a valid identifier.")
        if self.input_kind not in INPUT_KINDS:
            raise BenchmarkSpecError(f"input_kind must be one of: {', '.join(INPUT_KINDS)}.")
        if not 1 <= len(self.sizes) <= MAX_SIZES:
            raise BenchmarkSpecError(f"Give between 1 and {MAX_SIZES} input sizes.")
        if any(not 0 <= n <= max_n for n in self.sizes):
            raise BenchmarkSpecError(f"Input sizes must be between 0 and {max_n:,}.")
        if list(self.sizes) != sorted(set(self.sizes)):
            raise BenchmarkSpecError("Input sizes must be distinct and increasing.")
        if not 0.05 <= self.budget_seconds_per_size <= 5:
            raise BenchmarkSpecError("The time budget per size must be between 0.05 and 5 seconds.")


def check_function(source: str, name: str) -> None:
    """The function must be defined at module level and callable with exactly one argument."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise BenchmarkSpecError(f"The code has a syntax error on line {exc.lineno}.") from None
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name:
            if isinstance(node, ast.AsyncFunctionDef):
                raise BenchmarkSpecError(f"`{name}` is async; only regular functions can be benchmarked.")
            a = node.args
            positional = a.posonlyargs + a.args
            required = len(positional) - len(a.defaults)
            required_kw = sum(d is None for d in a.kw_defaults)
            if required_kw or required > 1 or (not positional and a.vararg is None):
                raise BenchmarkSpecError(f"`{name}` must accept exactly one argument (the generated input).")
            return
    raise BenchmarkSpecError(f"No top-level function named `{name}`.")


@dataclass
class SizeResult:
    n: int
    median_ns: float
    min_ns: float
    max_ns: float
    samples: int
    loops: int
    peak_memory_bytes: int
    output_digest: str
    output: dict[str, Any]


@dataclass
class Growth:
    """Least-squares slope of log(time) against log(n). Observed on this machine, not a Big-O proof."""

    exponent: float | None
    sizes_used: list[int]
    note: str


@dataclass
class BenchmarkRun:
    ok: bool
    results: list[SizeResult] = field(default_factory=list)
    growth: Growth | None = None
    error: dict[str, Any] | None = None  # {stage, error, message, line, n?}

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "results": [r.__dict__ for r in self.results],
            "growth": self.growth.__dict__ if self.growth else None,
            "error": self.error,
        }


def observed_growth(results: list[SizeResult]) -> Growth:
    usable = [r for r in results if r.n >= 2 and r.median_ns > 0]
    if len(usable) < 3:
        return Growth(None, [r.n for r in usable], "At least three sizes of 2 or more are needed to fit a trend.")
    xs = [math.log(r.n) for r in usable]
    ys = [math.log(r.median_ns) for r in usable]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / sxx
    return Growth(
        round(slope, 2),
        [r.n for r in usable],
        "Time grew roughly like n^k over these sizes on this machine. Small sizes are dominated by constant "
        "overhead, and a measured trend is evidence, not a complexity proof.",
    )


def benchmark(source: str, spec: BenchmarkSpec, limits: Limits | None = None) -> tuple[BenchmarkRun, bool]:
    """Run ``spec`` against ``source``. Returns the run and whether the network was isolated."""
    spec.validate()
    check_function(source, spec.function)
    job = {
        "source": source,
        "function": spec.function,
        "input_kind": spec.input_kind,
        "sizes": list(spec.sizes),
        "seed": spec.seed,
        "budget_ns_per_size": int(spec.budget_seconds_per_size * 1e9),
    }
    raw, isolated = run_job(job, limits or Limits())
    results = [SizeResult(**r) for r in raw.get("results", [])]
    if not raw.get("ok"):
        error = {k: raw.get(k) for k in ("stage", "error", "message", "line", "n")}
        return BenchmarkRun(False, results, None, error), isolated
    return BenchmarkRun(True, results, observed_growth(results)), isolated


@dataclass
class SizeComparison:
    n: int
    outputs_match: bool
    speedup: float | None  # original median / proposed median; > 1 means the proposal is faster
    memory_ratio: float | None  # proposed peak / original peak


@dataclass
class BenchmarkComparison:
    spec: BenchmarkSpec
    original: BenchmarkRun
    proposed: BenchmarkRun
    sizes: list[SizeComparison]
    all_outputs_match: bool | None
    network_isolated: bool
    limits: Limits
    notes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "spec": {**self.spec.__dict__, "sizes": list(self.spec.sizes)},
            "original": self.original.to_dict(),
            "proposed": self.proposed.to_dict(),
            "sizes": [s.__dict__ for s in self.sizes],
            "all_outputs_match": self.all_outputs_match,
            "network_isolated": self.network_isolated,
            "limits": self.limits.to_dict(),
            "notes": self.notes,
        }


NOTES = [
    "Times are medians of repeated calls in an isolated process on the machine that ran them; other load on that "
    "machine adds noise. Compare versions measured together, not numbers from different runs.",
    "Matching outputs on generated inputs are evidence of equivalence, not proof. Edge cases outside these inputs "
    "are not covered.",
    "Peak memory is what Python allocated during one call (tracemalloc), excluding the input itself.",
]


def compare_benchmarks(
    original: str, proposed: str, spec: BenchmarkSpec, limits: Limits | None = None
) -> BenchmarkComparison:
    """Benchmark both versions on identical inputs and compare their outputs, speed and memory."""
    limits = limits or Limits()
    spec.validate()
    check_function(original, spec.function)
    check_function(proposed, spec.function)
    before, iso_a = benchmark(original, spec, limits)
    after, iso_b = benchmark(proposed, spec, limits)
    rows = []
    for a, b in zip(before.results, after.results, strict=False):
        rows.append(SizeComparison(
            n=a.n,
            outputs_match=a.output_digest == b.output_digest,
            speedup=round(a.median_ns / b.median_ns, 2) if b.median_ns > 0 else None,
            memory_ratio=round(b.peak_memory_bytes / a.peak_memory_bytes, 2) if a.peak_memory_bytes > 0 else None,
        ))
    match = all(r.outputs_match for r in rows) if rows and before.ok and after.ok else None
    return BenchmarkComparison(spec, before, after, rows, match, iso_a and iso_b, limits, NOTES)


