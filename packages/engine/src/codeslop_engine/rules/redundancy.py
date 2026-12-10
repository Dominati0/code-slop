"""Rules for code that does nothing useful: unused values, dead code, duplicated work."""

from __future__ import annotations

import ast
from collections import Counter, defaultdict

from ..astutil import mutated_names, node_size, walk_scope
from ..models import Dimension, Severity
from .base import RuleContext, RuleSpec, rule

_DYNAMIC_SCOPE_CALLS = {"locals", "vars", "eval", "exec"}
_PURE_CALLS = {"len", "abs", "min", "max", "sum", "sorted", "round", "int", "float", "str", "tuple", "any", "all"}
_TERMINATORS = (ast.Return, ast.Raise, ast.Continue, ast.Break)


@rule("CS001", "unused-variable", Dimension.REDUNDANCY,
      "A local variable is assigned but its value is never read.",
      rationale=("Dead assignments make readers wonder what the value was for, and often point to a forgotten "
                 "step or a leftover from refactoring."))
def unused_variable(ctx: RuleContext, spec: RuleSpec):
    for info in ctx.functions:
        func = info.node
        all_nodes = list(ast.walk(func))
        if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _DYNAMIC_SCOPE_CALLS
               for n in all_nodes):
            continue  # locals()/eval can read any name; nothing is provably unused
        declared = {name for n in all_nodes if isinstance(n, (ast.Global, ast.Nonlocal)) for name in n.names}
        loaded = {n.id for n in all_nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        stores: dict[str, tuple[ast.Name, bool]] = {}
        for node in walk_scope(func):
            targets: list[ast.expr] = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif (isinstance(node, ast.AnnAssign) and node.value is not None) or isinstance(node, ast.NamedExpr):
                targets = [node.target]
            for target in targets:
                unpacked = isinstance(target, (ast.Tuple, ast.List))
                for name in (t for t in ast.walk(target) if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store)):
                    if name.id not in stores or name.lineno < stores[name.id][0].lineno:
                        stores[name.id] = (name, unpacked)
        for name, (node, unpacked) in sorted(stores.items(), key=lambda item: item[1][0].lineno):
            if name in loaded or name in declared or name.startswith("_"):
                continue
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"Local variable `{name}` is assigned but never used.",
                suggestion=(f"Replace `{name}` with `_` in the unpacking target." if unpacked
                            else f"Remove the assignment to `{name}`; keep the right-hand side only if it has "
                                 "side effects."),
                confidence=0.75 if unpacked else 0.9,
                evidence=ctx.snippet(node, 1),
                symbol=info.qualified_name,
            )


def _statement_lists(tree: ast.AST):
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            stmts = getattr(node, field, None)
            if isinstance(stmts, list) and stmts and isinstance(stmts[0], ast.stmt):
                yield stmts


@rule("CS002", "unreachable-code", Dimension.REDUNDANCY,
      "Statements that follow a return, raise, break or continue in the same block can never run.",
      rationale="Code that can never run still has to be read and maintained, and it usually signals a logic mistake.")
def unreachable_code(ctx: RuleContext, spec: RuleSpec):
    for stmts in _statement_lists(ctx.tree):
        for index, stmt in enumerate(stmts[:-1]):
            if isinstance(stmt, _TERMINATORS):
                dead = stmts[index + 1]
                last = stmts[-1]
                keyword = type(stmt).__name__.lower()
                count = len(stmts) - index - 1
                yield ctx.finding(
                    spec, dead,
                    severity=Severity.MEDIUM,
                    message=f"{count} statement(s) after `{keyword}` on line {stmt.lineno} can never execute.",
                    suggestion="Delete the unreachable statements, or move them before the "
                               f"`{keyword}` if they were meant to run.",
                    confidence=1.0,
                    evidence=f"line {stmt.lineno}: {ctx.lines[stmt.lineno - 1].strip()}\n"
                             f"unreachable: lines {dead.lineno}–{last.end_lineno or last.lineno}",
                )
                break


def _scopes(ctx: RuleContext):
    yield None, ctx.tree
    for info in ctx.functions:
        yield info.qualified_name, info.node


def _is_candidate(expr: ast.AST) -> bool:
    if not isinstance(expr, (ast.BinOp, ast.BoolOp, ast.Compare, ast.Call, ast.Subscript)):
        return False
    if node_size(expr) < 8:
        return False
    for child in ast.walk(expr):
        if isinstance(child, ast.Call) and not (isinstance(child.func, ast.Name) and child.func.id in _PURE_CALLS):
            return False  # arbitrary calls may have side effects or return different values
        if isinstance(child, (ast.Await, ast.Yield, ast.YieldFrom, ast.NamedExpr, ast.Lambda)):
            return False
        if isinstance(child, (ast.Subscript, ast.Attribute, ast.Name)) and not isinstance(child.ctx, ast.Load):
            return False
    return True


@rule("CS003", "duplicate-expression", Dimension.REDUNDANCY,
      "The same non-trivial expression is computed more than once on values that do not change in between.",
      rationale=("Recomputing the same value wastes work and creates two places that must be kept in sync when "
                 "the formula changes."))
def duplicate_expression(ctx: RuleContext, spec: RuleSpec):
    for symbol, scope in _scopes(ctx):
        body = scope.body
        store_counts = Counter(
            n.id for n in walk_scope(scope) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        )
        if not isinstance(scope, ast.Module):
            # A parameter is bound once on entry; any reassignment makes its value change.
            store_counts.update(a.arg for a in ast.walk(scope.args) if isinstance(a, ast.arg))
        method_mutated = mutated_names(body, include_rebinding=False)
        groups: dict[str, list[ast.expr]] = defaultdict(list)
        annotations = {
            id(n)
            for owner in walk_scope(scope)
            if isinstance(owner, (ast.AnnAssign, ast.arg)) and owner.annotation is not None
            for n in ast.walk(owner.annotation)
        }
        for node in walk_scope(scope):
            if isinstance(node, ast.expr) and id(node) not in annotations and _is_candidate(node):
                names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
                if any(store_counts[n] > 1 or n in method_mutated for n in names):
                    continue
                groups[ast.dump(node)].append(node)
        reported: list[ast.AST] = []
        for nodes in sorted(groups.values(), key=lambda ns: -node_size(ns[0])):
            if len(nodes) < 2:
                continue
            nodes.sort(key=lambda n: (n.lineno, n.col_offset))
            if any(_contains(outer, nodes[1]) for outer in reported):
                continue
            reported.extend(nodes)
            text = ast.unparse(nodes[0])
            lines = ", ".join(str(n.lineno) for n in nodes)
            yield ctx.finding(
                spec, nodes[1],
                severity=Severity.LOW,
                message=f"`{text}` is computed {len(nodes)} times (lines {lines}).",
                suggestion="Compute it once, store it in a well-named variable, and reuse it.",
                confidence=0.7,
                evidence=f"`{text}` appears on lines {lines}",
                symbol=symbol,
            )


def _contains(outer: ast.AST, inner: ast.AST) -> bool:
    return any(node is inner for node in ast.walk(outer))
