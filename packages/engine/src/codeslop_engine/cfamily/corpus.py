"""C and C++ implementations of the rules taught by the slop corpus (tests/fixtures/slop-corpus)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..models import Severity
from ..rules.base import RuleSpec, implements
from ..treesitter.nodes import Node, line_of, text, walk

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

C_FAMILY = ("c", "cpp")


def _body_statements(block: Node | None) -> list[Node]:
    if block is None:
        return []
    return [c for c in block.named_children if c.type != "comment"]


def _catch_name(clause: Node) -> str | None:
    params = clause.child_by_field_name("parameters")
    if params is None:
        return None
    for decl in params.named_children:
        for n in [decl, *walk(decl)]:
            if n.type == "identifier" and n.parent is not None and n.parent.type in {
                    "reference_declarator", "parameter_declaration", "pointer_declarator"}:
                return text(n)
    return None


def _rethrow(clause: Node) -> str | None:
    """'bare' for `throw;`, 'copy' for `throw e;` (e being the caught object), else None."""
    stmts = _body_statements(clause.child_by_field_name("body"))
    if len(stmts) != 1 or stmts[0].type != "throw_statement":
        return None
    thrown = [c for c in stmts[0].named_children if c.type != "comment"]
    if not thrown:
        return "bare"
    name = _catch_name(clause)
    if len(thrown) == 1 and thrown[0].type == "identifier" and name is not None and text(thrown[0]) == name:
        return "copy"
    return None


@implements("CS032", "cpp")
def useless_catch(ctx: TreeRuleContext, spec: RuleSpec):
    for node in walk(ctx.root):
        if node.type != "try_statement":
            continue
        clauses = [c for c in node.named_children if c.type == "catch_clause"]
        kinds = [_rethrow(c) for c in clauses]
        if not clauses or None in kinds:
            continue
        suggestion = "Remove the `try`/`catch` and let the exception propagate; catch only where you can handle it."
        if "copy" in kinds:
            suggestion += (" `throw e;` is worse than useless: it throws a copy of the static type of `e`, so an "
                           "exception caught as `std::exception&` loses its real type (slicing). Use `throw;` when "
                           "a rethrow is really needed.")
        yield ctx.finding(spec, clauses[0], severity=Severity.MEDIUM if "copy" in kinds else Severity.LOW,
                          message=f"The `try` on line {line_of(node)} only rethrows what it catches.",
                          suggestion=suggestion, confidence=0.9, evidence=ctx.snippet(clauses[0], 2))
