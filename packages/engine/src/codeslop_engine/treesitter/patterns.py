"""Tree-sitter implementations of the pattern rules (CS018–CS021), shared by JavaScript/TypeScript and C/C++.

Each grammar describes where it keeps the parts in a :class:`PatternSyntax`; the decisions themselves are in
:mod:`codeslop_engine.patterns`, so every language reports the same thing in the same words.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .. import aislop, patterns, placeholders
from ..models import Finding, Severity
from ..rules.base import RuleSpec
from . import loops
from .nodes import Node, line_of, operator, text, walk

if TYPE_CHECKING:
    from .context import TreeRuleContext

_COMPARISONS = frozenset({"==", "!=", "===", "!==", "<", ">", "<=", ">="})
#: Comment node types: "comment" (JavaScript, C, Go), "line_comment" / "block_comment" (Java).
COMMENT_TYPES = frozenset({"comment", "line_comment", "block_comment"})


@dataclass(frozen=True)
class PatternSyntax:
    loop: loops.LoopSyntax
    block_types: frozenset[str]  # `{ … }` statement blocks
    function_types: frozenset[str]
    #: Node types allowed in a side-effect-free operand of a self-comparison.
    pure_types: frozenset[str]
    literal_types: frozenset[str]
    #: Top-level node types that count as one definition for CS021 (functions always count).
    definition_types: frozenset[str]
    class_types: frozenset[str]  # counted wherever they are, like functions
    #: (is NaN, is not NaN) expressions for a value.
    nan_checks: Callable[[str, str], tuple[str, str]]
    #: Declarations that introduce a local: returns the declared name and its initial value, or None.
    local_declaration: Callable[[Node], tuple[str, Node | None] | None]
    #: True when the operand of `&` is this name (C, C++); JavaScript has no address-of.
    address_taken: Callable[[Node, str], bool] = lambda scope, name: False
    #: `if` statements that cannot be merged with an inner or outer one (C++ `if constexpr`, init-statements).
    unmergeable_if: Callable[[Node], bool] = lambda node: False


def statements(block: Node) -> list[Node]:
    """A block's statements without comments; Go wraps them in a `statement_list`, which is flattened."""
    out = [c for c in block.named_children if c.type not in COMMENT_TYPES]
    if len(out) == 1 and out[0].type == "statement_list":
        return statements(out[0])
    return out


def _unwrap(node: Node | None) -> Node | None:
    while node is not None and node.type in {"parenthesized_expression", "condition_clause", "expression_statement"}:
        inner = node.child_by_field_name("value") if node.type == "condition_clause" else None
        inner = inner or next((c for c in node.named_children if c.type not in COMMENT_TYPES), None)
        if inner is None:
            return node
        node = inner
    return node


def _int_literal(node: Node | None, syn: PatternSyntax) -> int | None:
    if node is None:
        return None
    if node.type == "unary_expression" and operator(node) == "-":
        inner = _int_literal(node.child_by_field_name("argument") or node.child_by_field_name("operand"), syn)
        return -inner if inner is not None else None
    raw = text(node).lower()
    if not raw.startswith("0x") and any(c in raw for c in ".e"):
        return None  # a floating-point literal
    value = loops._number(node, syn.loop)
    if value is None or not value.is_integer():
        return None
    return int(value)


def _unit_step(update: Node | None, index: str, syn: PatternSyntax) -> int | None:
    if update is None:
        return None
    update = _unwrap(update)
    if update.type in syn.loop.update_types and (target := loops.update_target(update)) is not None \
            and text(target) == index:
        return 1 if "++" in text(update) else -1
    if update.type in syn.loop.compound_assignment_types and text(update.child_by_field_name("left")) == index \
            and _int_literal(loops.single(update.child_by_field_name("right")), syn) == 1:
        return {"+=": 1, "-=": -1}.get(operator(update) or "")
    return None


def _writes(scope: Node, name: str, syn: PatternSyntax) -> list[Node]:
    out = []
    for node in walk(scope):
        if node.type in syn.loop.compound_assignment_types or node.type == "assignment_expression":
            if name in loops.assignment_targets(node.child_by_field_name("left")):
                out.append(node)
        elif node.type in syn.loop.update_types and (target := loops.update_target(node)) is not None \
                and text(target) == name:
            out.append(node)
    return out


def _mentions(node: Node, name: str) -> bool:
    return any(n.type == "identifier" and text(n) == name for n in [node, *walk(node)])


def _enclosing_function(node: Node, syn: PatternSyntax) -> Node | None:
    current = node.parent
    while current is not None and current.type not in syn.function_types:
        current = current.parent
    return current


def for_count(loop: Node, syn: PatternSyntax) -> int | None:
    parts = loops.header_of(loop, syn.loop)
    if parts is None:
        return None
    init = parts.child_by_field_name(syn.loop.init_field)
    cond = _unwrap(next((c for c in parts.children_by_field_name("condition")
                         if c.is_named and c.type not in {"empty_statement", *COMMENT_TYPES}), None))
    if init is None or cond is None or cond.type != "binary_expression":
        return None
    index, start_node = loops.loop_start(init, syn.loop)
    start, bound = _int_literal(start_node, syn), _int_literal(cond.child_by_field_name("right"), syn)
    if index is None or start is None or bound is None or text(cond.child_by_field_name("left")) != index:
        return None
    step = _unit_step(parts.child_by_field_name(syn.loop.update_field), index, syn)
    body = loop.child_by_field_name("body")
    if step is None or body is None or loops.assigns(body, index, syn.loop) or syn.address_taken(body, index):
        return None
    return patterns.iterations(start, operator(cond) or "", bound, step)


def while_count(loop: Node, before: list[Node], syn: PatternSyntax) -> int | None:
    """`int i = 0;` … `while (i < 1) { …; i++; }` where nothing else in the function writes `i`."""
    cond = _unwrap(loop.child_by_field_name("condition"))
    body = loop.child_by_field_name("body")
    if cond is None or cond.type != "binary_expression" or body is None or body.type not in syn.block_types:
        return None
    left = cond.child_by_field_name("left")
    bound = _int_literal(cond.child_by_field_name("right"), syn)
    if left is None or left.type != "identifier" or bound is None:
        return None
    name = text(left)
    stmts = statements(body)
    if not stmts or stmts[-1].type != "expression_statement":
        return None
    step = _unit_step(stmts[-1], name, syn)
    func = _enclosing_function(loop, syn)
    if step is None or func is None or len(_writes(func, name, syn)) != 1 or syn.address_taken(func, name):
        return None
    for stmt in reversed(before):
        if not _mentions(stmt, name):
            continue
        declared = syn.local_declaration(stmt)
        if declared is None or declared[0] != name:
            return None
        start = _int_literal(declared[1], syn)
        return patterns.iterations(start, operator(cond) or "", bound, step) if start is not None else None
    return None


def _blocks(root: Node, syn: PatternSyntax) -> Iterator[Node]:
    for node in [root, *walk(root)]:
        if node.type in syn.block_types or node.type in {"translation_unit", "program", "case_statement",
                                                         "switch_case"}:
            yield node


def single_iteration_loops(ctx: TreeRuleContext, spec: RuleSpec, syn: PatternSyntax) -> Iterator[Finding]:
    for block in _blocks(ctx.root, syn):
        if block.has_error:
            continue
        stmts = statements(block)
        for index, stmt in enumerate(stmts):
            if stmt.type == "for_statement":
                count = for_count(stmt, syn)
            elif stmt.type == "while_statement":
                count = while_count(stmt, stmts[:index], syn)
            else:
                continue
            if count is None or count > 1:
                continue
            message, suggestion = patterns.loop_message(count, f"The loop on line {line_of(stmt)}")
            yield ctx.finding(spec, stmt, severity=Severity.MEDIUM, message=message, suggestion=suggestion,
                              confidence=0.95, evidence=f"line {line_of(stmt)}: {loops.header_text(stmt)}")


def self_comparisons(ctx: TreeRuleContext, spec: RuleSpec, syn: PatternSyntax) -> Iterator[Finding]:
    for node in walk(ctx.root):
        if node.type != "binary_expression" or node.has_error:
            continue
        op = operator(node)
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        if op not in _COMPARISONS or left is None or right is None or left.type in syn.literal_types:
            continue
        shown = " ".join(text(left).split())
        if shown != " ".join(text(right).split()):
            continue
        if not all(n.type in syn.pure_types for n in [left, *walk(left)]):
            continue  # a call or an assignment may give a different value each time
        is_nan, not_nan = syn.nan_checks(shown, ctx.language)
        message, suggestion = patterns.self_comparison_message(shown, op, is_nan, not_nan)
        yield ctx.finding(spec, node, severity=Severity.LOW, message=message, suggestion=suggestion,
                          confidence=0.9, evidence=" ".join(text(node).split()))


def _only_inner_if(consequence: Node | None, syn: PatternSyntax) -> Node | None:
    if consequence is None:
        return None
    if consequence.type in syn.block_types:
        stmts = statements(consequence)
        if len(stmts) != 1:
            return None
        consequence = stmts[0]
    return consequence if consequence.type == "if_statement" else None


def _collapsible_inner(node: Node, syn: PatternSyntax) -> Node | None:
    if node.type != "if_statement" or node.has_error or node.child_by_field_name("alternative") is not None:
        return None
    inner = _only_inner_if(node.child_by_field_name("consequence"), syn)
    if inner is None or inner.child_by_field_name("alternative") is not None:
        return None
    if syn.unmergeable_if(node) or syn.unmergeable_if(inner):
        return None
    if _unwrap(node.child_by_field_name("condition")) is None or _unwrap(inner.child_by_field_name("condition")) \
            is None:
        return None
    return inner


def collapsible_ifs(ctx: TreeRuleContext, spec: RuleSpec, syn: PatternSyntax) -> Iterator[Finding]:
    candidates = [n for n in walk(ctx.root) if n.type == "if_statement"]
    nested = {inner.id for n in candidates if (inner := _collapsible_inner(n, syn)) is not None}
    for node in candidates:
        if node.id in nested or _collapsible_inner(node, syn) is None:
            continue  # a chain is reported once, at its outermost `if`
        chain = [node]
        while (inner := _collapsible_inner(chain[-1], syn)) is not None:
            chain.append(inner)
        conditions = [" ".join(text(_unwrap(n.child_by_field_name("condition"))).split()) for n in chain]
        merged = "if (" + " && ".join(f"({c})" for c in conditions) + ")"
        yield ctx.finding(
            spec, node,
            severity=Severity.LOW,
            message=patterns.collapsible_message([line_of(n) for n in chain]),
            suggestion=f"Merge them: `{merged}` (drop the parentheses that are not needed).",
            confidence=0.85,
            evidence=ctx.snippet(node, len(chain)),
        )


def comment_blocks(root: Node) -> list[patterns.CommentBlock]:
    blocks: list[patterns.CommentBlock] = []
    for node in walk(root):
        if node.type not in COMMENT_TYPES:
            continue
        start, end = line_of(node), node.end_point[0] + 1
        if blocks and blocks[-1].end_line == start - 1:
            prev = blocks[-1]
            blocks[-1] = patterns.CommentBlock(prev.start_line, end, f"{prev.text}\n{text(node)}")
        else:
            blocks.append(patterns.CommentBlock(start, end, text(node)))
    return blocks


def banner_comments(ctx: TreeRuleContext, spec: RuleSpec, syn: PatternSyntax) -> Iterator[Finding]:
    definitions = {line_of(f.node) for f in ctx.functions}
    definitions |= {line_of(n) for n in walk(ctx.root) if n.type in syn.definition_types
                    and (n.parent == ctx.root or n.type in syn.class_types)}
    definitions = sorted(definitions)
    report = patterns.banner_report(comment_blocks(ctx.root), definitions)
    if report is None:
        return
    message, suggestion = patterns.banner_message(report)
    yield ctx.finding_at_line(spec, report.first_line, severity=Severity.LOW, message=message,
                              suggestion=suggestion, confidence=0.6)


def placeholder_code(ctx: TreeRuleContext, spec: RuleSpec) -> Iterator[Finding]:
    """CS031 for the Tree-sitter languages: see :mod:`codeslop_engine.placeholders`."""
    if placeholders.skips_file(ctx.filename):
        return
    reported: set[int] = set()
    for node in walk(ctx.root):
        if node.type not in COMMENT_TYPES:
            continue
        owner = None
        for info in ctx.functions:
            if info.node.start_byte < node.start_byte and node.end_byte <= info.node.end_byte and (
                    owner is None or info.node.start_byte >= owner.node.start_byte):
                owner = info
        if owner is None or id(owner) in reported:
            continue
        phrase = placeholders.placeholder_phrase(text(node))
        if phrase is None:
            continue
        reported.add(id(owner))
        yield ctx.finding_at_line(spec, line_of(node), severity=Severity.MEDIUM,
                                  message=placeholders.message(owner.qualified_name, phrase),
                                  suggestion=placeholders.SUGGESTIONS[ctx.language], confidence=0.75,
                                  symbol=owner.qualified_name)


def _owner(ctx: TreeRuleContext, node: Node):
    owner = None
    for info in ctx.functions:
        if info.node.start_byte < node.start_byte and node.end_byte <= info.node.end_byte and (
                owner is None or info.node.start_byte >= owner.node.start_byte):
            owner = info
    return owner


def elided_code(ctx: TreeRuleContext, spec: RuleSpec) -> Iterator[Finding]:
    """CS064 for the Tree-sitter languages: see :mod:`codeslop_engine.aislop`."""
    if placeholders.skips_file(ctx.filename):
        return
    for node in walk(ctx.root):
        if node.type not in COMMENT_TYPES:
            continue
        line = line_of(node)
        if ctx.lines[line - 1][: node.start_point[1]].strip():
            continue  # a trailing comment explains its line; an elision stands alone
        phrase = aislop.elision_phrase(text(node))
        if phrase is None:
            continue
        owner = _owner(ctx, node)
        yield ctx.finding_at_line(spec, line, severity=Severity.MEDIUM, message=aislop.elision_message(phrase),
                                  suggestion=aislop.ELISION_SUGGESTIONS[ctx.language], confidence=0.85,
                                  symbol=owner.qualified_name if owner else None)


_STRING_TYPES = frozenset({"string", "template_string", "string_literal", "raw_string_literal",
                           "interpreted_string_literal"})
_QUOTES = re.compile(r'^(?:[A-Za-z0-9]*R"[^(]*\(|[A-Za-z0-9]*["\'`])|(?:\)[^"]*"|["\'`])$')


def string_value(node: Node) -> str | None:
    """The characters of a string literal without its quotes, or None for templates with substitutions."""
    if node.type not in _STRING_TYPES or any(c.type == "template_substitution" for c in node.named_children):
        return None
    return _QUOTES.sub("", text(node))


def _shown_as_hint(node: Node) -> bool:
    """`input.placeholder = "YOUR_API_KEY"`, `{ placeholder: "<your token>" }`, `<input placeholder="…">`."""
    p = node.parent
    while p is not None and p.type in {"parenthesized_expression", "ternary_expression", "binary_expression",
                                       "jsx_expression", "conditional_expression", "literal_element"}:
        p = p.parent
    if p is None:
        return False
    target = None
    if p.type in {"assignment_expression", "augmented_assignment_expression", "assignment"}:
        target = p.child_by_field_name("left")
    elif p.type in {"pair", "keyed_element"}:
        target = p.child_by_field_name("key")
    elif p.type == "variable_declarator" or p.type == "init_declarator":
        target = p.child_by_field_name("name") or p.child_by_field_name("declarator")
    elif p.type == "jsx_attribute":
        target = p.named_children[0] if p.named_child_count else None
    elif p.type == "arguments" and p.parent is not None:
        target = p.parent.child_by_field_name("function")
    return target is not None and bool(aislop.SHOWN_AS_HINT.search(text(target)))


def placeholder_credential(ctx: TreeRuleContext, spec: RuleSpec) -> Iterator[Finding]:
    """CS065 for the Tree-sitter languages: see :mod:`codeslop_engine.aislop`."""
    if placeholders.skips_file(ctx.filename):
        return
    for node in walk(ctx.root):
        value = string_value(node)
        if value is None or not aislop.placeholder_credential(value) or _shown_as_hint(node):
            continue
        yield ctx.finding(spec, node, severity=Severity.MEDIUM, message=aislop.credential_message(value.strip()),
                          suggestion=aislop.CREDENTIAL_SUGGESTIONS[ctx.language], confidence=0.85,
                          evidence=ctx.snippet(node, 1))
