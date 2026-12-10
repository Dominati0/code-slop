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
