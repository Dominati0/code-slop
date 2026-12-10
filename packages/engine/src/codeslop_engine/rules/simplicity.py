"""Rules for abstractions and constructs that add code without adding value."""

from __future__ import annotations

import ast

from ..models import Dimension, Severity
from .base import RuleContext, RuleSpec, rule


def _without_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        return body[1:]
    return body


@rule("CS007", "single-method-class", Dimension.SIMPLICITY,
      "A class holds only `__init__` and one public method, so it behaves like a function with extra steps.",
      rationale=("A class used as a one-shot function adds a constructor, state and indirection without adding "
                 "behaviour."))
def single_method_class(ctx: RuleContext, spec: RuleSpec):
    for node in ast.walk(ctx.tree):
        if not isinstance(node, ast.ClassDef) or node.decorator_list or node.keywords:
            continue
        if any(not (isinstance(b, ast.Name) and b.id == "object") for b in node.bases):
            continue  # subclasses may be satisfying an interface
        body = _without_docstring(node.body)
        methods = [s for s in body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))]
        if len(methods) != len(body):
            continue  # class attributes, nested classes, etc. suggest a richer role
        names = [m.name for m in methods]
        public = [n for n in names if not n.startswith("_")]
        if "__init__" in names and len(names) == 2 and len(public) == 1:
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"Class `{node.name}` only has `__init__` and `{public[0]}()`.",
                suggestion=f"Consider a plain function that takes the constructor arguments plus the arguments of "
                           f"`{public[0]}()`; use `functools.partial` if you need to pre-bind configuration.",
                confidence=0.6,
                evidence=f"class {node.name}: methods = {', '.join(names)}",
                symbol=node.name,
            )


@rule("CS011", "trivial-wrapper", Dimension.SIMPLICITY,
      "A function only forwards its parameters, unchanged, to another call.",
      rationale="A wrapper that adds nothing is one more name to learn and one more hop when reading the code.")
def trivial_wrapper(ctx: RuleContext, spec: RuleSpec):
    for info in ctx.functions:
        func = info.node
        if func.decorator_list or info.class_name:
            continue
        body = _without_docstring(func.body)
        if len(body) != 1 or not isinstance(body[0], ast.Return) or not isinstance(body[0].value, ast.Call):
            continue
        call = body[0].value
        params = [a.arg for a in func.args.args]
        if func.args.vararg or func.args.kwarg or func.args.kwonlyargs or call.keywords:
            continue
        if len(call.args) != len(params) or not all(
            isinstance(a, ast.Name) and a.id == p for a, p in zip(call.args, params, strict=True)
        ):
            continue
        target = ast.unparse(call.func)
        yield ctx.finding(
            spec, func,
            severity=Severity.LOW,
            message=f"`{func.name}` only forwards its arguments to `{target}`.",
            suggestion=f"Call `{target}` directly, or alias it (`{func.name} = {target}`) "
                       "if the name is part of an API.",
            confidence=0.8,
            evidence=ctx.snippet(func, 3),
            symbol=info.qualified_name,
        )


def _returns_bool(stmts: list[ast.stmt]) -> bool | None:
    if len(stmts) == 1 and isinstance(stmts[0], ast.Return) and isinstance(stmts[0].value, ast.Constant) \
            and isinstance(stmts[0].value.value, bool):
        return stmts[0].value.value
    return None


@rule("CS012", "redundant-boolean", Dimension.SIMPLICITY,
      "Boolean logic is spelled out longhand: `if c: return True else: return False`, or `x == True`.",
      rationale="Spelling out boolean logic longhand adds lines and branches that hide a one-expression answer.")
def redundant_boolean(ctx: RuleContext, spec: RuleSpec):
    for node in ast.walk(ctx.tree):
        if isinstance(node, ast.If):
            then = _returns_bool(node.body)
            other = _returns_bool(node.orelse)
            if then is not None and other is not None and then != other:
                condition = ast.unparse(node.test)
                replacement = f"return bool({condition})" if then else f"return not ({condition})"
                yield ctx.finding(
                    spec, node,
                    severity=Severity.LOW,
                    message="An if/else only returns True or False.",
                    suggestion=f"Replace the whole statement with `{replacement}` "
                               "(drop `bool()` if the condition is already a boolean).",
                    confidence=0.95,
                    evidence=ctx.snippet(node, 4),
                )
        elif isinstance(node, ast.Compare):
            for op, right in zip(node.ops, node.comparators, strict=True):
                if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(right, ast.Constant) \
                        and isinstance(right.value, bool):
                    yield ctx.finding(
                        spec, node,
                        severity=Severity.LOW,
                        message=f"Comparison `{ast.unparse(node)}` compares against a boolean literal.",
                        suggestion="Use the value directly (`if x:` / `if not x:`).",
                        confidence=0.85,
                        evidence=ast.unparse(node),
                    )
