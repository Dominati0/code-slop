"""Rules for patterns that add code without doing anything: loops that run once, values compared with
themselves, nested `if`s that are one condition, and section banners around single functions.

The decisions themselves live in :mod:`codeslop_engine.patterns` so every language reports them the same way.
"""

from __future__ import annotations

import ast
import io
import tokenize
from collections.abc import Iterator

from .. import patterns
from ..astutil import stored_names
from ..models import Dimension, Severity
from .base import RuleContext, RuleSpec, rule

_COMPARE_OPS = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
_PURE_PARTS = (ast.Name, ast.Attribute, ast.Subscript, ast.Constant, ast.Load, ast.Slice, ast.UnaryOp,
               ast.USub, ast.UAdd, ast.BinOp, ast.operator, ast.Tuple)


def _int(node: ast.AST) -> int | None:
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _int(node.operand)
        return -inner if inner is not None else None
    return None


def _statement_lists(tree: ast.AST) -> Iterator[list[ast.stmt]]:
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            value = getattr(node, field, None)
            if isinstance(value, list) and value and isinstance(value[0], ast.stmt):
                yield value


def _mentions(node: ast.AST, name: str) -> bool:
    return any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(node))


def _for_count(loop: ast.For) -> int | None:
    it = loop.iter
    if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range" \
            and not it.keywords and 1 <= len(it.args) <= 3:
        args = [_int(a) for a in it.args]
        if any(a is None for a in args) or (len(args) == 3 and args[2] == 0):
            return None
        return patterns.range_length(args)  # type: ignore[arg-type]
    if isinstance(it, (ast.List, ast.Tuple)) and not any(isinstance(e, ast.Starred) for e in it.elts):
        return len(it.elts)
    return None


def _while_count(loop: ast.While, before: list[ast.stmt], declared_global: set[str]) -> int | None:
    """`i = 0` … `while i < 1: …; i += 1` with nothing else touching `i`."""
    test = loop.test
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.left, ast.Name)):
        return None
    name, op = test.left.id, _COMPARE_OPS.get(type(test.ops[0]))
    bound = _int(test.comparators[0])
    if op is None or bound is None or name in declared_global or not loop.body:
        return None
    last = loop.body[-1]
    if not (isinstance(last, ast.AugAssign) and isinstance(last.target, ast.Name) and last.target.id == name
            and isinstance(last.op, (ast.Add, ast.Sub)) and _int(last.value) == 1):
        return None
    if name in stored_names(loop.body[:-1]) or any(_mentions(s, name) for s in loop.orelse):
        return None
    step = 1 if isinstance(last.op, ast.Add) else -1
    for stmt in reversed(before):
        if not _mentions(stmt, name):
            continue
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name) \
                and stmt.targets[0].id == name and _int(stmt.value) is not None:
            return patterns.iterations(_int(stmt.value), op, bound, step)  # type: ignore[arg-type]
        return None
    return None


@rule("CS018", "single-iteration-loop", Dimension.SIMPLICITY,
      "A loop whose bounds are constants that make it run exactly once (or never).",
      rationale=("A loop that runs once is straight-line code wearing a counter, a condition and an extra level of "
                 "nesting; the reader has to work out the bounds to see that nothing repeats."))
def single_iteration_loop(ctx: RuleContext, spec: RuleSpec):
    declared_global = {name for node in ast.walk(ctx.tree) if isinstance(node, (ast.Global, ast.Nonlocal))
                       for name in node.names}
    for stmts in _statement_lists(ctx.tree):
        for index, stmt in enumerate(stmts):
            if isinstance(stmt, ast.For):
                count = _for_count(stmt)
            elif isinstance(stmt, ast.While):
                count = _while_count(stmt, stmts[:index], declared_global)
            else:
                continue
            if count is None or count > 1:
                continue
            message, suggestion = patterns.loop_message(count, f"The loop on line {stmt.lineno}")
            yield ctx.finding(
                spec, stmt,
                severity=Severity.MEDIUM,
                message=message,
                suggestion=suggestion,
                confidence=0.95,
                evidence=ctx.snippet(stmt, 1),
            )


@rule("CS019", "self-comparison", Dimension.READABILITY,
      "A value is compared with itself (`x == x`, `x != x`, `x < x`).",
      rationale=("Comparing a value with itself is either always true or false, or an obscure NaN test; the "
                 "language's NaN function says the same thing in words."))
def self_comparison(ctx: RuleContext, spec: RuleSpec):
    for node in ast.walk(ctx.tree):
        if not isinstance(node, ast.Compare) or len(node.ops) != 1:
            continue
        op = _COMPARE_OPS.get(type(node.ops[0]))
        left, right = node.left, node.comparators[0]
        if op is None or ast.dump(left) != ast.dump(right) or isinstance(left, ast.Constant):
            continue
        if not all(isinstance(n, _PURE_PARTS) for n in ast.walk(left)):
            continue  # a call may return a different value each time
        expr = ast.unparse(left)
        message, suggestion = patterns.self_comparison_message(expr, op, f"math.isnan({expr})",
                                                               f"not math.isnan({expr})")
        yield ctx.finding(spec, node, severity=Severity.LOW, message=message, suggestion=suggestion,
                          confidence=0.9, evidence=ast.unparse(node))


@rule("CS020", "collapsible-if", Dimension.SIMPLICITY,
      "An `if` without `else` whose only statement is another `if` without `else`.",
      rationale="Two nested conditions that guard the same block are one condition; nesting them adds a level "
                "of indentation and makes the reader look for an `else` that is not there.")
def collapsible_if(ctx: RuleContext, spec: RuleSpec):
    def inner_of(node: ast.AST) -> ast.If | None:
        if not isinstance(node, ast.If) or node.orelse or len(node.body) != 1:
            return None
        inner = node.body[0]
        return inner if isinstance(inner, ast.If) and not inner.orelse else None

    nested = {id(inner) for node in ast.walk(ctx.tree) if (inner := inner_of(node)) is not None}
    for node in ast.walk(ctx.tree):
        if id(node) in nested or inner_of(node) is None:
            continue  # a chain is reported once, at its outermost `if`
        chain = [node]
        while (inner := inner_of(chain[-1])) is not None:
            chain.append(inner)
        merged = "if " + " and ".join(f"({ast.unparse(n.test)})" for n in chain) + ":"
        yield ctx.finding(
            spec, node,
            severity=Severity.LOW,
            message=patterns.collapsible_message([n.lineno for n in chain]),
            suggestion=f"Merge them: `{merged}` (drop the parentheses that are not needed).",
            confidence=0.85,
            evidence=ctx.snippet(node, 2),
        )


def _comment_blocks(source: str) -> list[patterns.CommentBlock]:
    blocks: list[patterns.CommentBlock] = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, SyntaxError):
        return blocks
    for tok in tokens:
        if tok.type != tokenize.COMMENT:
            continue
        line = tok.start[0]
        if blocks and blocks[-1].end_line == line - 1:
            prev = blocks[-1]
            blocks[-1] = patterns.CommentBlock(prev.start_line, line, f"{prev.text}\n{tok.string}")
        else:
            blocks.append(patterns.CommentBlock(line, line, tok.string))
    return blocks


@rule("CS021", "banner-comments", Dimension.READABILITY,
      "Decorative banner comments (`# ==== NAME ====`) that each head a single function or class.",
      rationale=("A banner above every definition repeats the name below it in capitals and fences; it adds "
                 "lines to read without grouping anything."))
def banner_comments(ctx: RuleContext, spec: RuleSpec):
    definitions = [n.lineno for n in ast.walk(ctx.tree)
                   if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    report = patterns.banner_report(_comment_blocks(ctx.source), definitions)
    if report is None:
        return
    message, suggestion = patterns.banner_message(report)
    yield ctx.finding_at_line(spec, report.first_line, severity=Severity.LOW, message=message,
                              suggestion=suggestion, confidence=0.6)
