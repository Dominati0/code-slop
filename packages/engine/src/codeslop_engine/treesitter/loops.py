"""Counted-loop analysis shared by the Tree-sitter complexity estimators (JavaScript/TypeScript, C/C++).

A `for (init; i < bound; i++)` loop is bounded only when the index has a constant step (or constant scaling,
which gives O(log n)), the condition bounds it in the step's direction by a size the estimator can relate to
n, nothing in the bound depends on an outer loop, and the body does not change the index. Anything else is
reported as unknown with the reason.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass, field

from ..complexity import CONST, LINEAR, Order
from .nodes import Node, line_of, operator, text, walk

LOG: Order = (0, 1)


class LoopUnknown(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class LoopSyntax:
    """Where one grammar keeps the parts of a counted loop."""

    update_field: str  # "increment" (JavaScript) / "update" (C, C++)
    declaration_types: frozenset[str]
    declarator_type: str
    declarator_name_field: str
    compound_assignment_types: frozenset[str]  # nodes holding `i += 1` (the operator is a field)
    number_types: frozenset[str]
    member_types: frozenset[str]  # `xs.length` / `s.n`
    member_property_field: str
    size_properties: frozenset[str]  # properties that are a collection's size (`length`, `size`)
    plain_member_parts: frozenset[str]  # node types allowed in a call-free property read
    #: Calls whose value is a size, e.g. `v.size()` or `strlen(s)`; returns True for such a call node.
    size_call: Callable[[Node], bool] = field(default=lambda node: False)
    #: Expressions whose value never depends on n, e.g. `sizeof(int)` or a character literal.
    constant_types: frozenset[str] = frozenset()
    #: Wrappers whose ``value`` field holds the size, e.g. a C cast `(int)v.size()`.
    cast_types: frozenset[str] = frozenset()
    #: Field holding the loop's initialiser: "initializer" (JavaScript, C, Go) / "init" (Java).
    init_field: str = "initializer"
    #: Call nodes: "call_expression" (JavaScript, C, Go) / "method_invocation" (Java).
    call_types: frozenset[str] = frozenset({"call_expression"})
    #: `i++` / `i--` nodes: "update_expression" (JavaScript, C, Java) / "inc_statement", "dec_statement" (Go).
    update_types: frozenset[str] = frozenset({"update_expression"})
    #: Child of the loop holding its header fields (Go's `for_clause`); None when the loop holds them itself.
    clause_type: str | None = None
    #: Reads (index name, start value) from an initialiser this module does not know (Go's `i := 0`).
    start_of: Callable[[Node], tuple[str | None, Node | None]] | None = None


def header_of(loop: Node, syn: LoopSyntax) -> Node | None:
    """The node holding a counted loop's initialiser, condition and update (the loop, or Go's `for_clause`)."""
    if syn.clause_type is None:
        return loop
    return next((c for c in loop.named_children if c.type == syn.clause_type), None)


def single(node: Node | None) -> Node | None:
    """The only expression of a one-element `expression_list` (Go's `i += 2`), else the node itself."""
    if node is not None and node.type == "expression_list":
        named = [c for c in node.named_children if c.type != "comment"]
        return named[0] if len(named) == 1 else node
    return node


def update_target(node: Node) -> Node | None:
    """The operand of `i++` / `i--`: an "argument" field in JavaScript and C, the only named child elsewhere."""
    target = node.child_by_field_name("argument")
    return target if target is not None else next((c for c in node.named_children if c.type != "comment"), None)


def assignment_targets(left: Node | None) -> list[str]:
    """Names written by an assignment's left side (each element of Go's `a, b = …`)."""
    if left is None:
        return []
    if left.type == "expression_list":
        return [text(c) for c in left.named_children]
    return [text(left)]


def header_text(loop: Node) -> str:
    """The loop's source up to its body, e.g. `for (int i = 0; i < n; i++)`, on one line."""
    body = loop.child_by_field_name("body")
    end = body.start_byte if body is not None else loop.end_byte
    raw = loop.text[: end - loop.start_byte].decode("utf-8", "replace")
    out = " ".join(raw.split())
    return out if len(out) <= 60 else out[:59] + "…"


def counted_loop(loop: Node, syn: LoopSyntax, loop_vars: Iterable[str], bounded: Iterable[str] = (),
                 constants: Collection[str] = ()) -> tuple[str, Order, str | None]:
    """(index name, iteration factor, note) for a counted `for` loop; raises :class:`LoopUnknown`.

    ``loop_vars`` are names whose value changes with an enclosing loop. Those in ``bounded`` are indexes of
    enclosing counted loops: they stay within O(n), so a start or bound such as `i + 1` still gives at most
    O(n) iterations (an upper bound, e.g. the triangular `for (j = i + 1; j < n; j++)`). Names in
    ``constants`` are compile-time constants of the file (`#define N 64`, `const int kSize = 8;`, enumerators).
    """
    header = f"line {line_of(loop)}: `{header_text(loop)}`"
    parts = header_of(loop, syn)
    if parts is None:
        raise LoopUnknown(f"{header}: a loop without a counted header cannot be bounded statically.")
    init = parts.child_by_field_name(syn.init_field)
    cond = next((c for c in parts.children_by_field_name("condition")
                 if c.is_named and c.type not in {"empty_statement", "comment"}), None)
    update = parts.child_by_field_name(syn.update_field)
    if init is None or cond is None or update is None:
        raise LoopUnknown(f"{header}: a counted loop without a full header cannot be bounded statically.")
    index, start = loop_start(init, syn)
    if index is None:
        raise LoopUnknown(f"{header}: the loop index cannot be identified.")
    step = step_direction(update, index, syn)
    if step is None:
        raise LoopUnknown(f"{header}: the loop step is not a constant increment, decrement or scaling.")
    if cond.type != "binary_expression" or text(cond.child_by_field_name("left")) != index:
        raise LoopUnknown(f"{header}: the loop condition is not a plain bound on `{index}`.")
    op = operator(cond)
    bound = cond.child_by_field_name("right")
    growing = step in {"add", "mul"}
    if (growing and op not in {"<", "<=", "!="}) or (not growing and op not in {">", ">="}):
        raise LoopUnknown(f"{header}: the loop condition does not bound the step's direction.")
    size_expr = bound if growing else start
    safe = set(bounded)
    outer = set(loop_vars) - safe
    uses_index: list[str] = []
    for expr in (size_expr, start if growing else bound):
        names = identifiers(expr)
        derived = sorted(names & outer)
        if derived:
            raise LoopUnknown(f"{header}: the bound depends on the outer loop variable `{derived[0]}`; total work "
                              "depends on the data's shape.")
        uses_index += sorted(names & safe)
    if assigns(loop.child_by_field_name("body"), index, syn):
        raise LoopUnknown(f"{header}: `{index}` is also changed inside the loop body.")
    size = size_order(size_expr, syn, constants)
    if size is None:
        shown = " ".join(text(size_expr).split()) if size_expr is not None else "?"
        raise LoopUnknown(f"{header}: the bound `{shown}` cannot be related to the input size.")
    if size == CONST and not uses_index:
        return index, CONST, None
    if step in {"mul", "div"}:
        return index, LOG, f"{header}: the index is scaled by a constant each step, so it runs O(log n) times."
    if uses_index:
        return index, LINEAR, (f"{header}: the range follows the outer index `{uses_index[0]}`, which stays within "
                               "O(n), so it runs at most O(n) times per outer iteration (upper bound).")
    return index, LINEAR, None


def identifiers(expr: Node | None) -> set[str]:
    if expr is None:
        return set()
    return {text(n) for n in [expr, *walk(expr)] if n.type == "identifier"}


def loop_start(init: Node, syn: LoopSyntax) -> tuple[str | None, Node | None]:
    if syn.start_of is not None:
        return syn.start_of(init)
    if init.type in syn.declaration_types:
        decls = [c for c in init.named_children if c.type == syn.declarator_type]
        if len(decls) == 1:
            name = decls[0].child_by_field_name(syn.declarator_name_field)
            if name is not None and name.type == "identifier":
                return text(name), decls[0].child_by_field_name("value")
        return None, None
    expr = init.named_children[0] if init.type == "expression_statement" and init.named_children else init
    if expr.type == "assignment_expression" and expr.child_by_field_name("left").type == "identifier" \
            and operator(expr) in {None, "="}:
        return text(expr.child_by_field_name("left")), expr.child_by_field_name("right")
    return None, None


def _number(node: Node, syn: LoopSyntax) -> float | None:
    if node.type not in syn.number_types:
        return None
    raw = text(node).replace("_", "").replace("'", "").rstrip("uUlLzZ")
    if raw[:2].lower() not in {"0x", "0b", "0o"}:
        raw = raw.rstrip("fF")
    try:
        return float(int(raw, 0)) if raw[:2].lower() in {"0x", "0b", "0o"} else float(raw)
    except ValueError:
        return None


def step_direction(update: Node, index: str, syn: LoopSyntax) -> str | None:
    """'add' / 'sub' for constant steps, 'mul' / 'div' for constant scaling, else None."""
    if update.type in syn.update_types:
        target = update_target(update)
        if target is None or text(target) != index:
            return None
        return "add" if "++" in text(update) else "sub"
    if update.type in syn.compound_assignment_types and text(update.child_by_field_name("left")) == index:
        value = _number(single(update.child_by_field_name("right")), syn)
        if value is None or value <= 0:
            return None
        op = operator(update)
        if op == "+=":
            return "add"
        if op == "-=":
            return "sub"
        if (op == "*=" and value >= 2) or (op == "<<=" and value >= 1):
            return "mul"
        if (op == "/=" and value >= 2) or (op in {">>=", ">>>="} and value >= 1):
            return "div"
    return None


def size_order(expr: Node | None, syn: LoopSyntax, constants: Collection[str] = ()) -> Order | None:
    """CONST for numeric literals; LINEAR for sizes built from names, size properties, size calls and
    constants with + − / (e.g. `n`, `xs.length - 1`, `n / 2`); None for anything else (other calls,
    products of two variables)."""
    if expr is None:
        return None
    kind = expr.type
    if kind in syn.number_types or kind in syn.constant_types:
        return CONST
    if kind in syn.cast_types:
        return size_order(expr.child_by_field_name("value"), syn, constants)
    if kind == "identifier":
        return CONST if text(expr) in constants else LINEAR
    if kind in syn.member_types:
        prop = expr.child_by_field_name(syn.member_property_field)
        if prop is not None and text(prop) in syn.size_properties:
            return LINEAR
        return LINEAR if all(n.type in syn.plain_member_parts for n in [expr, *walk(expr)]) else None
    if kind in syn.call_types:
        return LINEAR if syn.size_call(expr) else None
    if kind == "parenthesized_expression" and expr.named_children:
        return size_order(expr.named_children[0], syn, constants)
    if kind == "binary_expression":
        op = operator(expr)
        left = size_order(expr.child_by_field_name("left"), syn, constants)
        right = size_order(expr.child_by_field_name("right"), syn, constants)
        if left is None or right is None:
            return None
        if op in {"+", "-"}:
            return max(left, right)
        if op in {"/", ">>"} and right == CONST:
            return left
        if op in {"*", "<<"} and CONST in (left, right):
            return max(left, right)
    return None


def assigns(body: Node | None, name: str, syn: LoopSyntax) -> bool:
    """True when ``body`` assigns, compound-assigns or increments ``name``."""
    if body is None:
        return False
    for node in walk(body):
        if node.type in syn.compound_assignment_types or node.type == "assignment_expression":
            if name in assignment_targets(node.child_by_field_name("left")):
                return True
        elif node.type in syn.update_types:
            target = update_target(node)
            if target is not None and text(target) == name:
                return True
    return False
