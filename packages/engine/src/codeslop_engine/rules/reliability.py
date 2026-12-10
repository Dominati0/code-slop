"""Rules for constructs that commonly hide bugs."""

from __future__ import annotations

import ast

from ..models import Dimension, Severity
from .base import RuleContext, RuleSpec, rule

_MUTABLE_FACTORIES = {"list", "dict", "set", "defaultdict", "OrderedDict", "Counter", "deque"}


@rule("CS013", "bare-except", Dimension.RELIABILITY,
      "`except:` catches everything, including KeyboardInterrupt and SystemExit.",
      rationale="A bare `except:` also catches Ctrl+C and interpreter shutdown, and hides the real error.")
def bare_except(ctx: RuleContext, spec: RuleSpec):
    for node in ast.walk(ctx.tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            yield ctx.finding(
                spec, node,
                severity=Severity.MEDIUM,
                message="Bare `except:` catches every exception, including interrupts and exits.",
                suggestion="Catch the specific exceptions you expect, or at least `except Exception:`.",
                confidence=1.0,
                evidence=ctx.snippet(node, 2),
            )


@rule("CS014", "mutable-default-argument", Dimension.RELIABILITY,
      "A mutable default value is created once and shared across calls.",
      rationale="Default values are evaluated once, so a mutable default keeps changes from one call to the next.")
def mutable_default_argument(ctx: RuleContext, spec: RuleSpec):
    for info in ctx.functions:
        args = info.node.args
        for default in [*args.defaults, *(d for d in args.kw_defaults if d is not None)]:
            mutable = isinstance(default, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)) or (
                isinstance(default, ast.Call) and isinstance(default.func, ast.Name)
                and default.func.id in _MUTABLE_FACTORIES
            )
            if mutable:
                yield ctx.finding(
                    spec, default,
                    severity=Severity.MEDIUM,
                    message=f"`{info.node.name}` uses the mutable default `{ast.unparse(default)}`, "
                            "which is shared between calls.",
                    suggestion="Default to `None` and create the object inside the function.",
                    confidence=0.95,
                    evidence=ctx.snippet(default, 1),
                    symbol=info.qualified_name,
                )


@rule("CS017", "silenced-exception", Dimension.RELIABILITY,
      "An exception handler does nothing, so failures disappear without a trace.",
      rationale=("Swallowing an exception silently turns a visible failure into wrong behaviour later, far from "
                 "the cause."))
def silenced_exception(ctx: RuleContext, spec: RuleSpec):
    for node in ast.walk(ctx.tree):
        if not isinstance(node, ast.ExceptHandler):
            continue
        body = node.body
        silent = all(
            isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                                        and s.value.value is Ellipsis)
            for s in body
        )
        if silent:
            caught = ast.unparse(node.type) if node.type else "everything"
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"Exception handler for {caught} silently ignores the error.",
                suggestion="Log the error, handle it, or use `contextlib.suppress(...)` to make the intent explicit.",
                confidence=0.8,
                evidence=ctx.snippet(node, 2),
            )
