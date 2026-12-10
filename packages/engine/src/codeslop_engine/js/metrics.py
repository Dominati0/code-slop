"""Metrics for JavaScript / TypeScript: the shared Tree-sitter metrics with JavaScript's node types."""

from __future__ import annotations

from ..treesitter.metrics import Dialect
from ..treesitter.metrics import compute_metrics as _compute
from . import syntax
from .complexity import JsComplexityEstimator

DIALECT = Dialect(
    iter_functions=syntax.iter_functions,
    body_of=syntax.body_of,
    parameters=syntax.parameters,
    cyclomatic_complexity=syntax.cyclomatic_complexity,
    max_nesting_depth=syntax.max_nesting_depth,
    class_types=syntax.CLASS_TYPES,
    comment_types=frozenset({"comment", "html_comment"}),
    halstead_operators=frozenset({"binary_expression", "unary_expression", "update_expression",
                                  "augmented_assignment_expression"}),
    halstead_operands=frozenset({"identifier", "shorthand_property_identifier", "number", "string", "true",
                                 "false", "null", "undefined", "regex"}),
    estimator=JsComplexityEstimator,
)


def compute_metrics(tree, source: str):
    return _compute(tree, source, DIALECT)
