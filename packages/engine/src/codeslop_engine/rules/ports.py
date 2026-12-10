"""Python implementations of rules first defined for another language (imported after their definitions)."""

from __future__ import annotations

import ast
from collections.abc import Iterator
from itertools import pairwise

from ..models import Severity
from .base import RuleContext, RuleSpec, implements


def _statement_lists(node: ast.AST) -> Iterator[list[ast.stmt]]:
    for field in ("body", "orelse", "finalbody"):
        value = getattr(node, field, None)
        if isinstance(value, list) and value and isinstance(value[0], ast.stmt):
            yield value
    if isinstance(node, ast.Try | ast.TryStar):
        for handler in node.handlers:
            yield handler.body
    if isinstance(node, ast.Match):
        for case in node.cases:
            yield case.body


def _names(node: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def _closure_or_scope_names(func: ast.AST) -> set[str]:
    """Names declared global/nonlocal in ``func`` or read by a function nested in it."""
    out: set[str] = set()
    for node in ast.walk(func):
        if isinstance(node, ast.Global | ast.Nonlocal):
            out.update(node.names)
        elif node is not func and isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda):
            out |= _names(node)
    return out


@implements("CS023", "python")
def redundant_temporary(ctx: RuleContext, spec: RuleSpec):
    """`x = expr` directly followed by `return x` (ruff's RET504)."""
    for info in ctx.functions:
        func = info.node
        shared = None
        for node in ast.walk(func):
            if node is not func and isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                continue  # visited as its own function (or not a function body)
            for stmts in _statement_lists(node):
                for stmt, following in pairwise(stmts):
                    if not (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                            and isinstance(stmt.targets[0], ast.Name)
                            and isinstance(following, ast.Return) and isinstance(following.value, ast.Name)
                            and following.value.id == stmt.targets[0].id):
                        continue
                    if ctx.enclosing_symbol(stmt) != info.qualified_name:
                        continue  # belongs to a nested function
                    name = stmt.targets[0].id
                    if stmt.value.end_lineno != stmt.value.lineno:
                        continue  # a name for a multi-line value labels it; returning it whole reads worse
                    if name in _names(stmt.value):
                        continue  # `x = x + 1`: the old value is part of the expression
                    if shared is None:
                        shared = _closure_or_scope_names(func)
                    if name in shared:
                        continue  # global, nonlocal or captured by a closure: the binding may be the point
                    value = ast.get_source_segment(ctx.source, stmt.value) or "..."
                    shown = " ".join(value.split())
                    if len(shown) > 80:
                        shown = shown[:77] + "..."
                    yield ctx.finding(
                        spec, stmt, severity=Severity.LOW,
                        message=f"`{name}` is set on line {stmt.lineno} only to be returned on the next line.",
                        suggestion=f"Return the value directly: `return {shown}`.",
                        confidence=0.6, evidence=ctx.snippet(stmt, 1), symbol=info.qualified_name)
