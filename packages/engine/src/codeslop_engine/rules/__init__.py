"""Static analysis rules. Importing this package registers every rule."""

from . import efficiency, redundancy, reliability, simplicity, structure  # noqa: F401  (registration)
from .base import REGISTRY, RuleContext, RuleSpec

__all__ = ["REGISTRY", "RuleContext", "RuleSpec", "all_rules", "get_rule"]


def all_rules() -> list[RuleSpec]:
    return sorted((spec for spec, _ in REGISTRY), key=lambda s: s.rule_id)


def get_rule(rule_id: str) -> RuleSpec | None:
    return next((spec for spec, _ in REGISTRY if spec.rule_id == rule_id.upper()), None)
