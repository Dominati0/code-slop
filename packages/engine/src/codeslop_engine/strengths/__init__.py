"""Good-practice checks: the code that is already right, shown next to the findings.

A strength is reported only when the evidence is in the file itself (for example a `scanf` width that is
smaller than the declared buffer). Strengths are informational: they are never part of the quality score,
so they cannot hide or offset a finding. See docs/strengths.md.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

from ..models import Strength


@dataclass(frozen=True)
class StrengthSpec:
    check_id: str
    name: str
    description: str
    languages: tuple[str, ...]


Check = Callable[[Any, StrengthSpec], Iterator[Strength]]
_CHECKS: list[tuple[StrengthSpec, Check]] = []


def check(check_id: str, name: str, description: str, *languages: str) -> Callable[[Check], Check]:
    def register(fn: Check) -> Check:
        _CHECKS.append((StrengthSpec(check_id, name, description, languages), fn))
        return fn

    return register


def all_checks() -> list[StrengthSpec]:
    return sorted((spec for spec, _ in _CHECKS), key=lambda s: s.check_id)


def find_strengths(ctx: Any, language: str) -> list[Strength]:
    """Every strength the checks for ``language`` find, in source order."""
    out = [s for spec, fn in _CHECKS if language in spec.languages for s in fn(ctx, spec)]
    out.sort(key=lambda s: (s.location.line, s.location.column, s.check_id))
    return out


from . import cfamily as _cfamily  # noqa: E402,F401  (registers the C and C++ checks)
