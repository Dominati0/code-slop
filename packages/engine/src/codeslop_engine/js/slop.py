"""JavaScript / TypeScript implementations of the rules taught by the slop corpus, and of C rules that carry over."""

from __future__ import annotations

from itertools import pairwise
from typing import TYPE_CHECKING

from ..models import Dimension, Severity
from ..rules.base import RuleSpec, define, implements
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


# --------------------------------------------------------------------------------------------- CS036

define("CS036", "spread-accumulator", Dimension.EFFICIENCY,
       "A `reduce` callback that returns a copy of its accumulator: `({ ...acc, [k]: v })` or `[...acc, x]`.",
       rationale=("Spreading the accumulator copies everything gathered so far on every step, so building an "
                  "object or array of n items this way is O(n²) time and leaves n discarded copies for the garbage "
                  "collector."))


def _returned_values(func: Node) -> list[Node]:
    body = func.child_by_field_name("body")
    if body is None:
        return []
    if body.type != "statement_block":
        return [body]
    values = []
    for n in syntax.walk_scope(body):
        if n.type == "return_statement":
            values += [c for c in n.named_children if c.type != "comment"]
    return values


def _unwrap(node: Node) -> Node:
    while node.type in {"parenthesized_expression", "as_expression", "satisfies_expression"} and node.named_children:
        node = node.named_children[0]
    return node


def _spreads(value: Node, acc: str) -> Node | None:
    value = _unwrap(value)
    if value.type in {"object", "array"}:
        for child in value.named_children:
            inner = _unwrap(child.named_children[0]) if child.named_children else None
            if child.type == "spread_element" and inner is not None and inner.type == "identifier" \
                    and text(inner) == acc:
                return child
    if value.type == "call_expression" and text(value.child_by_field_name("function") or value) == "Object.assign":
        args = [a for a in (value.child_by_field_name("arguments") or value).named_children if a.type != "comment"]
        if len(args) >= 2 and _unwrap(args[0]).type == "object" and not _unwrap(args[0]).named_children and any(
                _unwrap(a).type == "identifier" and text(_unwrap(a)) == acc for a in args[1:]):
            return value
    return None


@implements("CS036", *JS)
def spread_accumulator(ctx: TreeRuleContext, spec: RuleSpec):
    for call in syntax.walk(ctx.root):
        if call.type != "call_expression":
            continue
        callee = call.child_by_field_name("function")
        if callee is None or callee.type != "member_expression":
            continue
        prop = callee.child_by_field_name("property")
        if prop is None or text(prop) not in {"reduce", "reduceRight"}:
            continue
        args = [a for a in (call.child_by_field_name("arguments") or call).named_children if a.type != "comment"]
        if len(args) != 2 or args[0].type not in {"arrow_function", "function_expression", "function"}:
            continue
        params = syntax.parameters(args[0])
        acc = syntax.plain_parameter_name(params[0]) if params else None
        if acc is None:
            continue
        for value in _returned_values(args[0]):
            spread = _spreads(value, acc)
            if spread is None:
                continue
            kind = "array" if _unwrap(value).type == "array" else "object"
            fix = ("`arr.map(...)` / `arr.filter(...)`, or push into the accumulator and return it "
                   f"(`{acc}.push(x); return {acc};`)" if kind == "array" else
                   "`Object.fromEntries(arr.map(x => [key, value]))`, or assign into the accumulator and return it "
                   f"(`{acc}[key] = value; return {acc};`)")
            fresh = _unwrap(args[1]).type in {"object", "array"}
            safety = (f" The accumulator starts as a fresh literal in the `{text(prop)}` call, so mutating it is safe."
                      if fresh else " Mutate it only if the initial value is not shared elsewhere.")
            yield ctx.finding(
                spec, spread, severity=Severity.MEDIUM,
                message=(f"This `{text(prop)}` callback copies its accumulator `{acc}` on every step: O(n²) time and "
                         f"a discarded {kind} per element."),
                suggestion=f"Build the result in one pass: {fix}.{safety}",
                confidence=0.85, evidence=" ".join(text(value).split())[:120])
            break


# --------------------------------------------------------------------------------------------- CS042

define("CS042", "async-callback-not-awaited", Dimension.RELIABILITY,
       "An `async` function passed where its promise is ignored: `xs.forEach(async x => …)` or "
       "`new Promise(async (resolve, reject) => …)`.",
       rationale=("`forEach` discards what its callback returns, so the loop finishes before any of the awaited "
                  "work does, the steps run concurrently in no guaranteed order, and a failure becomes an "
                  "unhandled rejection. An async Promise executor loses errors thrown after its first `await` "
                  "(ESLint: no-async-promise-executor)."))

_ASYNC_FUNCTIONS = {"arrow_function", "function_expression", "function"}


def _is_async(node: Node) -> bool:
    return node.type in _ASYNC_FUNCTIONS and any(c.type == "async" for c in node.children)


@implements("CS042", *JS)
def async_callback_not_awaited(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type == "call_expression":
            callee = node.child_by_field_name("function")
            prop = callee.child_by_field_name("property") if callee is not None and \
                callee.type == "member_expression" else None
            args = [a for a in (node.child_by_field_name("arguments") or node).named_children if a.type != "comment"]
            if prop is None or text(prop) != "forEach" or not args or not _is_async(args[0]):
                continue
            target = " ".join(text(callee.child_by_field_name("object") or callee).split())
            if len(target) > 40:
                target = "xs"
            yield ctx.finding(
                spec, args[0], severity=Severity.MEDIUM,
                message=(f"`{target}.forEach` ignores the promises its async callback returns: the loop ends before "
                         "the awaited work does, and errors become unhandled rejections."),
                suggestion=(f"Run the steps in order with `for (const x of {target}) {{ await … }}`, or together "
                            f"with `await Promise.all({target}.map(async (x) => …))` (Map and Set: iterate "
                            "`.values()` or `.entries()`)."),
                confidence=0.8, evidence=" ".join(text(node).split())[:100])
        elif node.type == "new_expression":
            ctor = node.child_by_field_name("constructor")
            args = node.child_by_field_name("arguments")
            first = next((a for a in args.named_children if a.type != "comment"), None) if args is not None else None
            if ctor is None or text(ctor) != "Promise" or first is None or not _is_async(first):
                continue
            yield ctx.finding(
                spec, first, severity=Severity.MEDIUM,
                message=("An async Promise executor: an error thrown after its first `await` rejects nothing and is "
                         "lost, and the wrapper is usually unnecessary."),
                suggestion=("Make the enclosing function `async` and `await` the work directly, or keep a plain "
                            "(non-async) executor that calls `resolve` / `reject` from callbacks."),
                confidence=0.85, evidence=" ".join(text(node).split())[:100])


# --------------------------------------------------------------------------------------------- CS066

def _plain_reference(node: Node) -> bool:
    while node.type == "member_expression":
        node = node.child_by_field_name("object")
    return node.type in {"identifier", "this"}


def _length_of(node: Node) -> str | None:
    """`xs` in `xs.length`, when `xs` is a name or a property chain."""
    if node.type != "member_expression":
        return None
    prop, obj = node.child_by_field_name("property"), node.child_by_field_name("object")
    if prop is None or obj is None or text(prop) != "length" or not _plain_reference(obj) or "?." in text(node):
        return None  # `xs?.length` also guards against a missing `xs`, which the loop would not survive
    return text(obj)


def _length_guarded(test: Node) -> str | None:
    """The collection in `xs.length > 0`, `xs.length !== 0`, `xs.length >= 1`, `0 < xs.length` or `xs.length`."""
    while test.type == "parenthesized_expression" and test.named_child_count == 1:
        test = test.named_children[0]
    if (name := _length_of(test)) is not None:
        return name
    if test.type != "binary_expression":
        return None
    left, right = test.child_by_field_name("left"), test.child_by_field_name("right")
    op = test.child_by_field_name("operator")
    if left is None or right is None or op is None:
        return None
    op_text = text(op)
    if (name := _length_of(left)) is not None and (
            (op_text in {">", "!==", "!="} and text(right) == "0") or (op_text == ">=" and text(right) == "1")):
        return name
    if (name := _length_of(right)) is not None and (
            (op_text in {"<", "!==", "!="} and text(left) == "0") or (op_text == "<=" and text(left) == "1")):
        return name
    return None


def _loops_over(stmt: Node, name: str) -> bool:
    """`for (const x of xs)`, `xs.forEach(…)`, or `for (let i = 0; i < xs.length; i++)`."""
    if stmt.type == "for_in_statement":
        kind = next((c for c in stmt.children if c.type in {"of", "in"}), None)
        right = stmt.child_by_field_name("right")
        return kind is not None and kind.type == "of" and right is not None and text(right) == name
    if stmt.type == "expression_statement" and stmt.named_child_count == 1:
        call = stmt.named_children[0]
        func = call.child_by_field_name("function") if call.type == "call_expression" else None
        if func is not None and func.type == "member_expression":
            obj, prop = func.child_by_field_name("object"), func.child_by_field_name("property")
            return obj is not None and prop is not None and text(obj) == name and text(prop) == "forEach"
        return False
    if stmt.type == "for_statement":
        init = stmt.child_by_field_name("initializer")
        cond = stmt.child_by_field_name("condition")
        if init is None or cond is None or "0" not in text(init):
            return False
        cond = cond.named_children[0] if cond.type == "expression_statement" and cond.named_child_count else cond
        right = cond.child_by_field_name("right") if cond.type == "binary_expression" else None
        op = cond.child_by_field_name("operator") if cond.type == "binary_expression" else None
        return right is not None and op is not None and text(op) == "<" and _length_of(right) == name
    return False


@implements("CS066", *JS)
def redundant_length_guard(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type != "if_statement" or node.child_by_field_name("alternative") is not None:
            continue
        condition, body = node.child_by_field_name("condition"), node.child_by_field_name("consequence")
        if condition is None or body is None:
            continue
        stmts = syntax.statements(body) if body.type == "statement_block" else [body]
        if len(stmts) != 1:
            continue
        name = _length_guarded(condition)
        if name is None or not _loops_over(stmts[0], name):
            continue
        yield ctx.finding(
            spec, node, severity=Severity.LOW,
            message=f"`if {text(condition)}` only guards a loop over `{name}`, which runs zero times when it is "
                    "empty anyway.",
            suggestion="Remove the `if` and keep the loop.", confidence=0.9, evidence=ctx.snippet(node, 2))
