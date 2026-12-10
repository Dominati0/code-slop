"""JavaScript / TypeScript implementations of the rules taught by the slop corpus, and of C rules that carry over."""

from __future__ import annotations

from itertools import pairwise
from typing import TYPE_CHECKING

from ..models import Severity
from ..rules.base import RuleSpec, implements
from . import syntax
from .syntax import Node, line_of, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

JS = ("javascript", "typescript")


def _relay_declaration(stmt: Node) -> tuple[str, Node] | None:
    """`const x = value;` / `let x = value;` with one plain, untyped declarator: (x, value)."""
    if stmt.type not in {"lexical_declaration", "variable_declaration"}:
        return None
    if stmt.child_count == 0 or text(stmt.children[0]) not in {"const", "let", "var"}:
        return None  # `using` / `await using` dispose the value at scope exit: the binding is the point
    declarators = [c for c in stmt.named_children if c.type == "variable_declarator"]
    if len(declarators) != 1:
        return None
    decl = declarators[0]
    name, value = decl.child_by_field_name("name"), decl.child_by_field_name("value")
    if name is None or value is None or name.type != "identifier" or decl.child_by_field_name("type"):
        return None  # a type annotation checks the value against a declared type
    return text(name), value


def _returns(stmt: Node, name: str) -> bool:
    if stmt.type != "return_statement":
        return False
    values = [c for c in stmt.named_children if c.type != "comment"]
    return len(values) == 1 and values[0].type == "identifier" and text(values[0]) == name


@implements("CS023", *JS)
def redundant_temporary(ctx: TreeRuleContext, spec: RuleSpec):
    """`const x = expr; return x;`."""
    for info in ctx.functions:
        body = syntax.body_of(info.node)
        if body is None or body.type != "statement_block":
            continue
        blocks = [body, *(n for n in syntax.walk_scope(body) if n.type == "statement_block")]
        for block in blocks:
            for stmt, following in pairwise(syntax.statements(block)):
                relay = _relay_declaration(stmt)
                if relay is None or not _returns(following, relay[0]):
                    continue
                name, value = relay
                if value.start_point[0] != value.end_point[0]:
                    continue  # a name for a multi-line value labels it; returning it whole reads worse
                if any(n.type == "identifier" and text(n) == name for n in syntax.walk(value)):
                    continue  # the initialiser refers to the name (a closure or a self-reference)
                shown = " ".join(text(value).split())
                if len(shown) > 80:
                    shown = shown[:77] + "..."
                yield ctx.finding(
                    spec, stmt, severity=Severity.LOW,
                    message=f"`{name}` is declared on line {line_of(stmt)} only to be returned on the next line.",
                    suggestion=f"Return the value directly: `return {shown};`.",
                    confidence=0.6, evidence=ctx.snippet(stmt, 1), symbol=info.qualified_name)


@implements("CS032", *JS)
def useless_catch(ctx: TreeRuleContext, spec: RuleSpec):
    """`catch (e) { throw e; }` (ESLint's no-useless-catch)."""
    for node in syntax.walk(ctx.root):
        if node.type != "try_statement":
            continue
        handler = node.child_by_field_name("handler")
        if handler is None:
            continue
        param = handler.child_by_field_name("parameter")
        body = handler.child_by_field_name("body")
        stmts = syntax.statements(body) if body is not None else []
        if param is None or param.type != "identifier" or len(stmts) != 1 or stmts[0].type != "throw_statement":
            continue
        thrown = [c for c in stmts[0].named_children if c.type != "comment"]
        if len(thrown) != 1 or thrown[0].type != "identifier" or text(thrown[0]) != text(param):
            continue
        if node.child_by_field_name("finalizer") is not None:
            suggestion = "Remove the `catch` clause and keep `try { … } finally { … }`."
        else:
            suggestion = ("Remove the `try`/`catch` and let the error propagate. To add context, throw a new error "
                          "with `{ cause: error }`; to recover, handle it.")
        yield ctx.finding(spec, handler, severity=Severity.LOW,
                          message=f"The `try` on line {line_of(node)} only rethrows what it catches.",
                          suggestion=suggestion, confidence=0.9, evidence=ctx.snippet(handler, 2))
