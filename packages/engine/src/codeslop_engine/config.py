"""Engine thresholds. Defaults are documented in docs/rules.md."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EngineConfig:
    max_nesting_depth: int = 4
    max_cyclomatic_complexity: int = 10
    long_function_lines: int = 50
    max_parameters: int = 6
    max_source_bytes: int = 1_000_000
