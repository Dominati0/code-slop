"""Code Slop benchmarking. Runs submitted functions in a sandboxed subprocess; never in the caller's process."""

__version__ = "0.3.0"

from .program import PROGRAM_INPUT_KINDS, ProgramSpec, benchmark_program, make_stdin
from .runner import (
    INPUT_KINDS,
    BenchmarkComparison,
    BenchmarkRun,
    BenchmarkSpec,
    BenchmarkSpecError,
    benchmark,
    check_function,
    compare_benchmarks,
)
from .sandbox import Limits, SandboxError, network_isolation_available

__all__ = [
    "INPUT_KINDS",
    "PROGRAM_INPUT_KINDS",
    "BenchmarkComparison",
    "BenchmarkRun",
    "BenchmarkSpec",
    "BenchmarkSpecError",
    "Limits",
    "ProgramSpec",
    "SandboxError",
    "__version__",
    "benchmark",
    "benchmark_program",
    "check_function",
    "compare_benchmarks",
    "make_stdin",
    "network_isolation_available",
]
