"""Code Slop benchmarking. Runs submitted functions in a sandboxed subprocess; never in the caller's process."""

__version__ = "0.1.0.dev0"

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
    "BenchmarkComparison",
    "BenchmarkRun",
    "BenchmarkSpec",
    "BenchmarkSpecError",
    "Limits",
    "SandboxError",
    "__version__",
    "benchmark",
    "check_function",
    "compare_benchmarks",
    "network_isolation_available",
]
