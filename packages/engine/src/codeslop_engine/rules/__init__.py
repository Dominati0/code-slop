"""Static analysis rules. Importing this package registers every rule.

Rules are defined once (id, name, dimension, rationale) with their Python implementation; other languages
register their own implementation of the same rule (``codeslop_engine.js.rules``, ``codeslop_engine.cfamily.rules``,
``codeslop_engine.java.rules``, ``codeslop_engine.golang.rules``).
"""

from . import efficiency, patterns, redundancy, reliability, simplicity, slop, structure  # noqa: F401  (registration)
from .base import IMPLEMENTATIONS, REGISTRY, SPECS, RuleContext, RuleSpec, rule_languages, rules_for

__all__ = ["IMPLEMENTATIONS", "REGISTRY", "SPECS", "RuleContext", "RuleSpec", "all_rules", "get_rule", "rule_languages",
           "rules_for"]


def all_rules() -> list[RuleSpec]:
    return sorted(SPECS.values(), key=lambda s: s.rule_id)


def get_rule(rule_id: str) -> RuleSpec | None:
    return SPECS.get(rule_id.upper())


from ..cfamily import corpus as _c_corpus  # noqa: E402, F401
from ..cfamily import lab as _c_lab  # noqa: E402, F401  (CS044–CS057, programming-lab mistakes)
from ..cfamily import patterns as _c_patterns  # noqa: E402, F401  (registers the C / C++ implementations)
from ..cfamily import rules as _c_rules  # noqa: E402, F401
from ..cfamily import safety as _c_safety  # noqa: E402, F401
from ..cfamily import slop as _c_slop  # noqa: E402, F401
from ..golang import rules as _go_rules  # noqa: E402, F401  (registers the Go implementations)
from ..java import rules as _java_rules  # noqa: E402, F401  (registers the Java implementations)
from ..js import patterns as _js_patterns  # noqa: E402, F401  (registers the JavaScript / TypeScript implementations)
from ..js import rules as _js_rules  # noqa: E402, F401
from ..js import slop as _js_slop  # noqa: E402, F401
from . import ports as _python_ports  # noqa: E402, F401  (Python implementations of rules defined above)
