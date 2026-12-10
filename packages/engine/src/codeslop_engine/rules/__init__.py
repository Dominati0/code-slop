"""Static analysis rules. Importing this package registers every rule.

Rules are defined once (id, name, dimension, rationale) with their Python implementation; other languages
register their own implementation of the same rule (``codeslop_engine.js.rules``, ``codeslop_engine.cfamily.rules``).
"""

from . import efficiency, redundancy, reliability, simplicity, structure  # noqa: F401  (registration)
from .base import IMPLEMENTATIONS, REGISTRY, RuleContext, RuleSpec, rule_languages, rules_for

__all__ = ["IMPLEMENTATIONS", "REGISTRY", "RuleContext", "RuleSpec", "all_rules", "get_rule", "rule_languages",
           "rules_for"]


def all_rules() -> list[RuleSpec]:
    return sorted((spec for spec, _ in REGISTRY), key=lambda s: s.rule_id)


def get_rule(rule_id: str) -> RuleSpec | None:
    return next((spec for spec, _ in REGISTRY if spec.rule_id == rule_id.upper()), None)


from ..cfamily import rules as _c_rules  # noqa: E402, F401  (registers the C / C++ implementations)
from ..js import rules as _js_rules  # noqa: E402, F401  (registers the JavaScript / TypeScript implementations)
