"""Metrics for C / C++: the shared Tree-sitter metrics with the C family's node types."""

from __future__ import annotations

from ..treesitter.metrics import Dialect
from ..treesitter.metrics import compute_metrics as _compute
from . import syntax
from .complexity import CComplexityEstimator

DIALECT = Dialect(
    iter_functions=syntax.iter_functions,
    body_of=syntax.body_of,
    parameters=syntax.parameters,
    cyclomatic_complexity=syntax.cyclomatic_complexity,
    max_nesting_depth=syntax.max_nesting_depth,
    class_types=syntax.CLASS_TYPES,
    comment_types=frozenset({"comment"}),
    halstead_operators=frozenset({"binary_expression", "unary_expression", "update_expression",
                                  "assignment_expression", "pointer_expression"}),
    halstead_operands=frozenset({"identifier", "field_identifier", "number_literal", "string_literal",
                                 "char_literal", "raw_string_literal", "true", "false", "null", "nullptr",
                                 "this"}),
    estimator=CComplexityEstimator,
)


def compute_metrics(tree, source: str):
    return _compute(tree, source, DIALECT)
