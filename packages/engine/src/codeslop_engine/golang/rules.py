"""Go implementations of the language-agnostic rules, and the Go-specific rules (CS062, CS063).

Each implementation reuses the rule's id, name, dimension and rationale and only reports what Go semantics
support. Rules whose premise does not hold, or that the compiler already enforces, are not ported (see
docs/rules.md, "Go"):

* CS001 unused-variable and CS040 unused-import: the Go compiler rejects both.
* CS003 duplicate-expression and CS006 loop-invariant-computation need purity knowledge of calls that one
  file cannot give.
* CS007 single-method-class: Go has no classes; one-method interfaces and types are idiomatic.
* CS011 trivial-wrapper: thin wrappers are how Go packages expose a stable API.
* CS013, CS017 and CS032: Go has no exceptions; errors are values.
* CS014 mutable-default-argument: Go has no default arguments.
* CS018 single-iteration-loop: not ported yet.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from itertools import pairwise
from typing import TYPE_CHECKING

from ..models import Dimension, Severity
from ..rules.base import RuleSpec, define, implements
from ..treesitter import patterns as shared
from . import syntax
from .complexity import LOOP_SYNTAX, declared_kinds
from .syntax import Node, line_of, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

GO = ("go",)


def _short(node: Node | str, limit: int = 80) -> str:
    out = " ".join((node if isinstance(node, str) else text(node)).split())
    return out if len(out) <= limit else out[: limit - 3] + "..."


def _blocks(root: Node) -> Iterator[Node]:
    for node in syntax.walk(root):
        if node.type == "block" or node.type in syntax.CASE_TYPES:
            yield node


# --------------------------------------------------------------------------------------------- redundancy

@implements("CS002", *GO)
def unreachable_code(ctx: TreeRuleContext, spec: RuleSpec):
    """Statements after `return`, `break`, `continue`, `goto` or `panic(…)` in the same block (go vet's
    unreachable check; the compiler accepts them). Generated files (`// Code generated … DO NOT EDIT.`) are
    skipped: lexer and parser generators emit such statements on purpose."""
    if is_generated(ctx.source):
        return
    for block in _blocks(ctx.root):
        stmts = syntax.statements(block)
        for index, stmt in enumerate(stmts[:-1]):
            keyword = _terminator(stmt)
            if keyword is None:
                continue
            dead: list[Node] = []
            for follower in stmts[index + 1:]:
                if follower.type in {"labeled_statement", "empty_statement"}:
                    break  # a label is a `goto` target
                if follower.type not in {"type_declaration", "const_declaration"}:
                    dead.append(follower)
            if dead:
                line = line_of(stmt)
                yield ctx.finding(
                    spec, dead[0], severity=Severity.MEDIUM,
                    message=f"{len(dead)} statement(s) after `{keyword}` on line {line} can never execute.",
                    suggestion=f"Delete the unreachable statements, or move them before the `{keyword}` if they "
                               "were meant to run.",
                    confidence=1.0,
                    evidence=f"line {line}: {ctx.lines[line - 1].strip()}\n"
                             f"unreachable: lines {line_of(dead[0])}–{syntax.end_line_of(dead[-1])}")
            break


_GENERATED = re.compile(r"^// Code generated .* DO NOT EDIT\.$", re.MULTILINE)


def is_generated(source: str) -> bool:
    """Go's convention for machine-written files (`go generate`, protoc, golex, stringer)."""
    return bool(_GENERATED.search(source[:4000]))


def _terminator(stmt: Node) -> str | None:
    if stmt.type in syntax.TERMINATOR_TYPES:
        return stmt.type.removesuffix("_statement")
    if stmt.type == "expression_statement" and stmt.named_children:
        call = stmt.named_children[0]
        if call.type == "call_expression" and syntax.call_name(call) == "panic":
            return "panic"
    return None


def _results(func: Node) -> int | None:
    result = func.child_by_field_name("result")
    if result is None:
        return 0
    if result.type == "parameter_list":
        named = [c for c in result.named_children if c.type == "parameter_declaration"]
        if any(c.children_by_field_name("name") for c in named):
            return None  # named results: `return x` may be documentation
        return len(named)
    return 1


@implements("CS023", *GO)
def redundant_temporary(ctx: TreeRuleContext, spec: RuleSpec):
    """`x := expr` directly followed by `return x` in a function with one, unnamed result."""
    for info in ctx.functions:
        if _results(info.node) != 1:
            continue
        body = syntax.body_of(info.node)
        blocks = [body, *(n for n in syntax.walk_scope(body) if n.type == "block")]
        for block in blocks:
            for stmt, following in pairwise(syntax.statements(block)):
                if stmt.type != "short_var_declaration" or following.type != "return_statement":
                    continue
                left, right = stmt.child_by_field_name("left"), stmt.child_by_field_name("right")
                names = [c for c in left.named_children] if left is not None else []
                values = [c for c in right.named_children] if right is not None else []
                returned = [c for c in following.named_children]
                if len(names) != 1 or len(values) != 1 or len(returned) != 1:
                    continue
                returned_value = returned[0].named_children[0] if returned[0].type == "expression_list" and \
                    len(returned[0].named_children) == 1 else returned[0]
                name, value = text(names[0]), values[0]
                if returned_value.type != "identifier" or text(returned_value) != name:
                    continue
                if value.start_point[0] != value.end_point[0] or value.type == "func_literal":
                    continue
                if any(n.type == "identifier" and text(n) == name for n in syntax.walk(value)):
                    continue
                yield ctx.finding(
                    spec, stmt, severity=Severity.LOW,
                    message=f"`{name}` is declared on line {line_of(stmt)} only to be returned on the next line.",
                    suggestion=f"Return the value directly: `return {_short(value, 77)}`.",
                    confidence=0.6, evidence=ctx.snippet(stmt, 1), symbol=info.qualified_name)


# --------------------------------------------------------------------------------------------- structure

@implements("CS004", *GO)
def excessive_nesting(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.max_nesting_depth
    for info in ctx.functions:
        body = syntax.body_of(info.node)
        depth, node = syntax.deepest_block(body) if body is not None else (0, None)
        if depth > limit and node is not None:
            line = line_of(node)
            yield ctx.finding(
                spec, node,
                severity=Severity.HIGH if depth > limit + 2 else Severity.MEDIUM,
                message=f"`{info.name}` nests blocks {depth} levels deep (limit {limit}).",
                suggestion="Return early (`if err != nil { return err }`, `continue`) to keep the happy path "
                           "left-aligned, or extract the inner block into a function.",
                confidence=1.0,
                evidence=f"deepest block starts on line {line}: {ctx.lines[line - 1].strip()}",
                symbol=info.qualified_name)


@implements("CS005", *GO)
def high_complexity(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.max_cyclomatic_complexity
    for info in ctx.functions:
        cc = syntax.cyclomatic_complexity(info.node)
        if cc > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.HIGH if cc > 2 * limit else Severity.MEDIUM,
                message=f"`{info.name}` has cyclomatic complexity {cc} (limit {limit}).",
                suggestion="Split the function by responsibility, replace condition chains with a map or a "
                           "table, or return early to remove branches.",
                confidence=1.0,
                evidence=f"{cc} independent paths through `{info.qualified_name}`",
                symbol=info.qualified_name)


@implements("CS015", *GO)
def long_function(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.long_function_lines
    for info in ctx.functions:
        start, end = line_of(info.node), syntax.end_line_of(info.node)
        length = end - start + 1
        if length > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.MEDIUM if length > 2 * limit else Severity.LOW,
                message=f"`{info.name}` is {length} lines long (limit {limit}).",
                suggestion="Extract cohesive steps into smaller, named functions.",
                confidence=1.0, evidence=f"lines {start}–{end}", symbol=info.qualified_name)


@implements("CS016", *GO)
def too_many_parameters(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.max_parameters
    for info in ctx.functions:
        params = syntax.parameters(info.node)
        if len(params) > limit:
            yield ctx.finding(
                spec, info.node, severity=Severity.LOW,
                message=f"`{info.name}` takes {len(params)} parameters (limit {limit}).",
                suggestion="Group related parameters into a struct (an options struct), or split the function.",
                confidence=0.9,
                evidence=f"{info.name}({', '.join(_short(p, 40) for p in params)})",
                symbol=info.qualified_name)


# --------------------------------------------------------------------------------------------- simplicity

def _returned_bool(block: Node | None) -> bool | None:
    if block is None or block.type != "block":
        return None
    stmts = syntax.statements(block)
    if len(stmts) != 1 or stmts[0].type != "return_statement":
        return None
    values = stmts[0].named_children
    value = values[0].named_children[0] if values and values[0].type == "expression_list" \
        and len(values[0].named_children) == 1 else values[0] if len(values) == 1 else None
    return value.type == "true" if value is not None and value.type in {"true", "false"} else None


def _negated(cond: Node) -> str:
    if cond.type == "binary_expression" and syntax.operator(cond) in {"==", "!=", "<", "<=", ">", ">="}:
        flipped = {"==": "!=", "!=": "==", "<": ">=", "<=": ">", ">": "<=", ">=": "<"}[syntax.operator(cond)]
        return f"{_short(cond.child_by_field_name('left'), 100)} {flipped} " \
               f"{_short(cond.child_by_field_name('right'), 100)}"
    if cond.type in {"identifier", "call_expression", "selector_expression", "parenthesized_expression"}:
        return f"!{_short(cond, 200)}"
    return f"!({_short(cond, 200)})"


@implements("CS012", *GO)
def redundant_boolean(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type == "if_statement" and node.child_by_field_name("initializer") is None:
            then = _returned_bool(node.child_by_field_name("consequence"))
            other = _returned_bool(node.child_by_field_name("alternative"))
            cond = node.child_by_field_name("condition")
            if then is None or other is None or then == other or cond is None:
                continue
            value = _short(cond, 200) if then else _negated(cond)
            yield ctx.finding(
                spec, node, severity=Severity.LOW,
                message="An if/else only returns true or false.",
                suggestion=f"Replace the whole statement with `return {value}`.",
                confidence=0.95, evidence=ctx.snippet(node, 5))
        elif node.type == "binary_expression" and syntax.operator(node) in {"==", "!="}:
            left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
            literal = left if left.type in {"true", "false"} else right if right.type in {"true", "false"} else None
            if literal is None or {left.type, right.type} <= {"true", "false"}:
                continue
            other = right if literal is left else left
            positive = (literal.type == "true") == (syntax.operator(node) == "==")
            value = _short(other) if positive else _negated(other)
            yield ctx.finding(
                spec, node, severity=Severity.LOW,
                message=f"`{_short(node)}` compares a boolean with a boolean literal.",
                suggestion=f"Use `{value}`.", confidence=0.9, evidence=_short(node))


# --------------------------------------------------------------------------------------------- efficiency

def _enclosing_loop(node: Node) -> Node | None:
    """The closest `for` whose body contains ``node`` within the same function (a `func` literal is a
    boundary: its body runs when it is called, not on each iteration)."""
    child, current = node, node.parent
    while current is not None:
        if current.type == "for_statement" and current.child_by_field_name("body") == child:
            return current
        if current.type in syntax.FUNCTION_TYPES:
            return None
        child, current = current, current.parent
    return None


def _string_vars(func: Node) -> dict[str, Node]:
    """Locals and parameters of ``func`` that are strings: declared `string` or initialised with a string
    literal."""
    out: dict[str, Node] = {}
    for name, type_node in syntax.parameter_types(func).items():
        if text(type_node) == "string":
            out[name] = type_node
    for node in syntax.walk_scope(func):
        if node.type == "var_spec":
            type_node = node.child_by_field_name("type")
            values = node.child_by_field_name("value")
            value_list = list(values.named_children) if values is not None else []
            for i, name in enumerate(node.children_by_field_name("name")):
                value = value_list[i] if i < len(value_list) else None
                if (type_node is not None and text(type_node) == "string") or (
                        type_node is None and value is not None and value.type in {"interpreted_string_literal",
                                                                                   "raw_string_literal"}):
                    out[text(name)] = node
        elif node.type == "short_var_declaration":
            left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
            names = list(left.named_children) if left is not None else []
            values = list(right.named_children) if right is not None else []
            if len(names) == len(values):
                for name, value in zip(names, values, strict=True):
                    if value.type in {"interpreted_string_literal", "raw_string_literal"}:
                        out[text(name)] = node
    return out


@implements("CS010", *GO)
def string_concat_in_loop(ctx: TreeRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        strings = _string_vars(info.node)
        if not strings:
            continue
        reported: set[str] = set()
        for node in syntax.walk_scope(info.node):
            if node.type != "assignment_statement":
                continue
            left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
            targets = [c for c in left.named_children] if left is not None else []
            values = [c for c in right.named_children] if right is not None else []
            if len(targets) != 1 or len(values) != 1 or targets[0].type != "identifier":
                continue
            name, op, value = text(targets[0]), syntax.operator(node), values[0]
            appends = op == "+=" or (op == "=" and value.type == "binary_expression" and syntax.operator(value) == "+"
                                     and text(value.child_by_field_name("left")) == name)
            if name not in strings or name in reported or not appends:
                continue
            loop = _enclosing_loop(node)
            if loop is None or syntax.is_descendant(strings[name], loop):
                continue
            reported.add(name)
            yield ctx.finding(
                spec, node, severity=Severity.MEDIUM,
                message=f"String `{name}` is grown with `{op}` inside the loop on line {line_of(loop)}.",
                suggestion="Write the pieces to a `strings.Builder` (`b.WriteString(…)`) and call `b.String()` once "
                           f"after the loop, or collect them and `strings.Join` them; each `{op}` copies everything "
                           "built so far.",
                confidence=0.85, evidence=ctx.snippet(node, 1), symbol=info.qualified_name)


def _index_loop(node: Node) -> tuple[str, str] | None:
    """(index, sequence) for `for i := 0; i < len(xs); i++`."""
    clause = next((c for c in node.named_children if c.type == "for_clause"), None)
    if clause is None:
        return None
    init, cond = clause.child_by_field_name("initializer"), clause.child_by_field_name("condition")
    update = clause.child_by_field_name("update")
    if init is None or cond is None or update is None or init.type != "short_var_declaration":
        return None
    left, right = init.child_by_field_name("left"), init.child_by_field_name("right")
    if left is None or right is None or text(right) != "0" or len(left.named_children) != 1:
        return None
    index = text(left)
    if cond.type != "binary_expression" or syntax.operator(cond) != "<" \
            or text(cond.child_by_field_name("left")) != index:
        return None
    bound = cond.child_by_field_name("right")
    if bound.type != "call_expression" or syntax.call_name(bound) != "len" or len(syntax.arguments(bound)) != 1:
        return None
    seq = syntax.arguments(bound)[0]
    if seq.type not in {"identifier", "selector_expression"} or update.type != "inc_statement":
        return None
    return index, text(seq)


def _is_element_read(use: Node, seq: str) -> bool:
    parent = use.parent
    if parent is None or parent.type != "index_expression" or parent.child_by_field_name("index") != use \
            or text(parent.child_by_field_name("operand")) != seq:
        return False
    outer = parent.parent
    if outer is not None and outer.type == "expression_list" and outer.parent is not None and \
            outer.parent.type in {"assignment_statement", "inc_statement", "dec_statement"} and \
            outer.parent.child_by_field_name("left") == outer:
        return False  # `xs[i] = …` writes the element; a range value is a copy
    if outer is not None and outer.type in {"inc_statement", "dec_statement"}:
        return False
    # `&xs[i]` and `xs[i].field = …` need the element itself, not a copy
    if outer is not None and outer.type == "unary_expression" and syntax.operator(outer) == "&":
        return False
    return not (outer is not None and outer.type == "selector_expression")


@implements("CS009", *GO)
def index_only_loop(ctx: TreeRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        yield from _index_only_loops(ctx, spec, info.node)


def _index_only_loops(ctx: TreeRuleContext, spec: RuleSpec, func: Node) -> Iterator:
    """Only over values declared as slices or arrays: ranging over a string yields runes, not the bytes
    `s[i]` reads, so the rewrite would change the result."""
    kinds = declared_kinds(func)
    for node in syntax.walk_scope(func):
        if node.type != "for_statement":
            continue
        match = _index_loop(node)
        if match is None or kinds.get(match[1]) != "slice":
            continue
        index, seq = match
        body = node.child_by_field_name("body")
        uses = [n for n in syntax.walk(body) if n.type == "identifier" and text(n) == index] if body else []
        if not uses or not all(_is_element_read(u, seq) for u in uses):
            continue
        yield ctx.finding(
            spec, node, severity=Severity.LOW,
            message=f"The loop uses `{index}` only to read `{seq}[{index}]`.",
            suggestion=f"Use `for _, v := range {seq}`; it states the intent and rules out off-by-one errors.",
            confidence=0.7, evidence=ctx.snippet(node, 1))


@implements("CS008", *GO)
def list_membership_in_loop(ctx: TreeRuleContext, spec: RuleSpec):
    """`slices.Contains(xs, v)` / `slices.Index(xs, v)` inside a loop over other data."""
    packages = syntax.imports(ctx.root)
    local = {name for name, path in packages.items() if path == "slices"}
    if not local:
        return
    for info in ctx.functions:
        kinds = declared_kinds(info.node)
        for node in syntax.walk_scope(info.node):
            if node.type != "call_expression":
                continue
            name = syntax.call_name(node) or ""
            pkg, _, func = name.partition(".")
            args = syntax.arguments(node)
            if pkg not in local or func not in {"Contains", "Index"} or len(args) != 2:
                continue
            target = args[0]
            if target.type != "identifier" or kinds.get(text(target)) != "slice":
                continue
            loop = _enclosing_loop(node)
            if loop is None or _assigned_in(loop, text(target)):
                continue
            yield ctx.finding(
                spec, node, severity=Severity.MEDIUM,
                message=f"`{name}` scans `{text(target)}` on every iteration of the loop on line {line_of(loop)} "
                        "(O(n) per lookup).",
                suggestion=f"Build a set once before the loop (`seen := make(map[T]struct{{}}, len({text(target)}))`) "
                           "and test `_, ok := seen[v]` (O(1) on average).",
                confidence=0.75, evidence=_short(node), symbol=info.qualified_name)


def _assigned_in(scope: Node, name: str) -> bool:
    for node in syntax.walk(scope):
        if node.type in {"assignment_statement", "short_var_declaration"}:
            left = node.child_by_field_name("left")
            if left is not None and name in [text(c) for c in left.named_children]:
                return True
    return False


# --------------------------------------------------------------------------------------------- patterns

def _unmergeable_if(node: Node) -> bool:
    return node.child_by_field_name("initializer") is not None


PATTERN_SYNTAX = shared.PatternSyntax(
    loop=LOOP_SYNTAX,
    block_types=frozenset({"block"}),
    function_types=syntax.FUNCTION_TYPES,
    pure_types=frozenset({"identifier", "selector_expression", "field_identifier", "index_expression", "int_literal",
                          "parenthesized_expression"}),
    literal_types=frozenset({"int_literal", "float_literal", "interpreted_string_literal", "raw_string_literal",
                             "rune_literal", "true", "false", "nil"}),
    definition_types=frozenset({"function_declaration", "method_declaration", "type_declaration"}),
    class_types=frozenset(),
    nan_checks=lambda expr, language: (f"math.IsNaN({expr})", f"!math.IsNaN({expr})"),
    local_declaration=lambda stmt: None,
    unmergeable_if=_unmergeable_if,
)


@implements("CS019", *GO)
def self_comparison(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.self_comparisons(ctx, spec, PATTERN_SYNTAX)


@implements("CS020", *GO)
def collapsible_if(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.collapsible_ifs(ctx, spec, PATTERN_SYNTAX)


@implements("CS021", *GO)
def banner_comments(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.banner_comments(ctx, spec, PATTERN_SYNTAX)


@implements("CS031", *GO)
def placeholder_code(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.placeholder_code(ctx, spec)


# --------------------------------------------------------------------------------------------- CS062

define("CS062", "defer-in-loop", Dimension.RELIABILITY,
       "A `defer` inside a loop body (Go).",
       rationale=("Deferred calls run when the function returns, not at the end of each iteration, so a loop that "
                  "opens a file or takes a lock and defers the release keeps every one open until the loop "
                  "finishes. With many iterations that exhausts file descriptors or deadlocks."))


@implements("CS062", *GO)
def defer_in_loop(ctx: TreeRuleContext, spec: RuleSpec) -> Iterator:
    for node in syntax.walk(ctx.root):
        if node.type != "defer_statement":
            continue
        loop = _loop_around(node)
        if loop is None or _leaves_after(node):
            continue  # `defer …; break` / `defer …; return` defers once
        call = node.named_children[0] if node.named_children else None
        shown = _short(call, 60) if call is not None else "…"
        yield ctx.finding(
            spec, node, severity=Severity.MEDIUM,
            message=f"`defer {shown}` inside the loop on line {line_of(loop)} runs only when the function returns, "
                    "not after each iteration.",
            suggestion="Move the loop body into its own function (or a `func() { … }()` literal) so the deferred call "
                       "runs at the end of each iteration, or release the resource explicitly at the end of the "
                       "body.",
            confidence=0.85, evidence=ctx.snippet(node, 1))


def _leaves_after(defer: Node) -> bool:
    """A `break` or `return` later in the same block: the loop does not come round again after this defer."""
    holder = defer.parent
    if holder is None:
        return False
    siblings = [c for c in holder.named_children if c.type not in syntax.COMMENT_TYPES]
    after = siblings[siblings.index(defer) + 1:] if defer in siblings else []
    return any(s.type in {"break_statement", "return_statement"} or _terminator(s) == "panic" for s in after)


def _loop_around(node: Node) -> Node | None:
    current = node.parent
    while current is not None:
        if current.type == "for_statement":
            return current
        if current.type in syntax.FUNCTION_TYPES:
            return None
        current = current.parent
    return None


# --------------------------------------------------------------------------------------------- CS063

define("CS063", "errors-new-sprintf", Dimension.SIMPLICITY,
       "`errors.New(fmt.Sprintf(…))` builds an error from a formatted string in two steps (Go).",
       rationale=("`fmt.Errorf` does the same in one call, and with `%w` it can also wrap the cause so callers can "
                  "test it with `errors.Is` / `errors.As`."))


@implements("CS063", *GO)
def errors_new_sprintf(ctx: TreeRuleContext, spec: RuleSpec) -> Iterator:
    packages = syntax.imports(ctx.root)
    errors_names = {name for name, path in packages.items() if path == "errors"}
    fmt_names = {name for name, path in packages.items() if path == "fmt"}
    if not errors_names or not fmt_names:
        return
    for node in syntax.walk(ctx.root):
        if node.type != "call_expression":
            continue
        pkg, _, func = (syntax.call_name(node) or "").partition(".")
        args = syntax.arguments(node)
        if pkg not in errors_names or func != "New" or len(args) != 1 or args[0].type != "call_expression":
            continue
        inner_pkg, _, inner = (syntax.call_name(args[0]) or "").partition(".")
        if inner_pkg not in fmt_names or inner != "Sprintf":
            continue
        inner_args = ", ".join(_short(a, 60) for a in syntax.arguments(args[0]))
        yield ctx.finding(
            spec, node, severity=Severity.LOW,
            message=f"`{_short(node, 60)}` formats a string and then wraps it in an error.",
            suggestion=f"Use `{inner_pkg}.Errorf({inner_args})`; use `%w` for an underlying error to keep it "
                       "inspectable with `errors.Is`.",
            confidence=0.95, evidence=_short(node))


@implements("CS064", *GO)
def elided_code(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.elided_code(ctx, spec)


@implements("CS065", *GO)
def placeholder_credential(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.placeholder_credential(ctx, spec)
