"""Metrics for Java: the shared Tree-sitter metrics with Java's node types."""

from __future__ import annotations

from ..treesitter.metrics import Dialect
from ..treesitter.metrics import compute_metrics as _compute
from . import syntax
from .complexity import JavaComplexityEstimator

DIALECT = Dialect(
    iter_functions=syntax.iter_functions,
    body_of=syntax.body_of,
    parameters=syntax.parameters,
    cyclomatic_complexity=syntax.cyclomatic_complexity,
    max_nesting_depth=syntax.max_nesting_depth,
    class_types=syntax.CLASS_TYPES,
    comment_types=syntax.COMMENT_TYPES,
    halstead_operators=frozenset({"binary_expression", "unary_expression", "update_expression",
                                  "assignment_expression", "instanceof_expression"}),
    halstead_operands=frozenset({"identifier", "decimal_integer_literal", "hex_integer_literal",
                                 "octal_integer_literal", "binary_integer_literal", "decimal_floating_point_literal",
                                 "hex_floating_point_literal", "string_literal", "character_literal",
                                 "text_block", "true", "false", "null_literal", "this", "super"}),
    estimator=JavaComplexityEstimator,
)


def compute_metrics(tree, source: str):
    return _compute(tree, source, DIALECT)
