"""Metrics for Go: the shared Tree-sitter metrics with Go's node types."""

from __future__ import annotations

from ..treesitter.metrics import Dialect
from ..treesitter.metrics import compute_metrics as _compute
from . import syntax
from .complexity import GoComplexityEstimator

DIALECT = Dialect(
    iter_functions=syntax.iter_functions,
    body_of=syntax.body_of,
    parameters=syntax.parameters,
    cyclomatic_complexity=syntax.cyclomatic_complexity,
    max_nesting_depth=syntax.max_nesting_depth,
    class_types=frozenset({"type_spec"}),
    comment_types=syntax.COMMENT_TYPES,
    halstead_operators=frozenset({"binary_expression", "unary_expression", "inc_statement", "dec_statement",
                                  "assignment_statement", "short_var_declaration", "send_statement"}),
    halstead_operands=frozenset({"identifier", "field_identifier", "int_literal", "float_literal",
                                 "imaginary_literal", "rune_literal", "interpreted_string_literal",
                                 "raw_string_literal", "true", "false", "nil", "iota"}),
    estimator=GoComplexityEstimator,
)


def compute_metrics(tree, source: str):
    return _compute(tree, source, DIALECT)
