"""Python implementations of the rules taught by the slop corpus (tests/fixtures/slop-corpus): CS031 onwards."""

from __future__ import annotations

import ast

from .. import placeholders
from ..models import Dimension, Severity
from .base import RuleContext, RuleSpec, rule
from .patterns import _comment_blocks


def _innermost_function(ctx: RuleContext, line: int):
    best = None
    for info in ctx.functions:  # later entries are nested deeper
        node = info.node
        if node.lineno < line <= (node.end_lineno or node.lineno):
            best = info
    return best


@rule("CS031", "placeholder-code", Dimension.RELIABILITY,
      "A comment inside a function admitting its code is a stand-in: \"In a real application, you would…\", "
      "\"for demonstration purposes\", \"replace with actual …\", \"mock data for now\".",
      rationale=("A stub that returns invented data or reports success it did not earn looks finished to every "
                 "caller. Either do the work or fail loudly until it exists."))
def placeholder_code(ctx: RuleContext, spec: RuleSpec):
    if placeholders.skips_file(ctx.filename):
        return
    blocks: list[tuple[int, str]] = [(b.start_line, b.text) for b in _comment_blocks(ctx.source)]
    for info in ctx.functions:
        doc = ast.get_docstring(info.node, clean=False)
        if doc and info.node.body:
            blocks.append((info.node.body[0].lineno, doc))
    reported: set[str] = set()
    for line, raw in sorted(blocks):
        info = _innermost_function(ctx, line)
        if info is None or info.qualified_name in reported:
            continue
        phrase = placeholders.placeholder_phrase(raw)
        if phrase is None:
            continue
        reported.add(info.qualified_name)
        yield ctx.finding_at_line(spec, line, severity=Severity.MEDIUM,
                                  message=placeholders.message(info.qualified_name, phrase),
                                  suggestion=placeholders.SUGGESTIONS["python"], confidence=0.75,
                                  symbol=info.qualified_name)


def _only_reraises(handler: ast.ExceptHandler) -> bool:
    """`except …: raise` or `except … as e: raise e`."""
    if len(handler.body) != 1 or not isinstance(handler.body[0], ast.Raise):
        return False
    stmt = handler.body[0]
    if stmt.cause is not None:
        return False
    if stmt.exc is None:
        return True
    return isinstance(stmt.exc, ast.Name) and handler.name is not None and stmt.exc.id == handler.name


@rule("CS032", "useless-catch", Dimension.REDUNDANCY,
      "A try statement whose every handler only re-raises what it caught (`except Exception as e: raise e`, "
      "`catch (e) { throw e; }`, `catch (...) { throw; }`).",
      rationale=("A handler that rethrows unchanged handles nothing: the exception would propagate the same way "
                 "without it. It adds a block and an indentation level, and suggests error handling that is "
                 "not there."))
def useless_catch(ctx: RuleContext, spec: RuleSpec):
    for node in ast.walk(ctx.tree):
        if not isinstance(node, ast.Try) or not node.handlers:
            continue
        if not all(_only_reraises(h) for h in node.handlers):
            continue
        first = node.handlers[0]
        named = any(isinstance(h.body[0], ast.Raise) and h.body[0].exc is not None for h in node.handlers)
        if node.finalbody:
            suggestion = "Remove the `except` clause and keep `try: … finally: …`."
        else:
            suggestion = ("Remove the `try`/`except` and let the exception propagate. To add context, raise a new "
                          "exception `from` the original; to recover, handle it.")
        if named:
            suggestion += " (`raise e` also adds a misleading line to the traceback; a bare `raise` would not.)"
        yield ctx.finding(spec, first, severity=Severity.LOW,
                          message=f"The `try` on line {node.lineno} only re-raises what it catches.",
                          suggestion=suggestion, confidence=0.9, evidence=ctx.snippet(first, 2))
