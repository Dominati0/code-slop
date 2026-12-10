"""Tree-sitter node helpers for JavaScript and TypeScript, shared by the JS metrics and rules.

Node type names are the ones used by tree-sitter-javascript and tree-sitter-typescript (a superset).
"""

from __future__ import annotations

import textwrap
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from ..models import Location

Node = Any  # tree_sitter.Node; typed loosely so this module imports without the optional dependency

FUNCTION_TYPES = frozenset({
    "function_declaration", "generator_function_declaration", "function_expression", "function",
    "generator_function", "arrow_function", "method_definition",
})
CLASS_TYPES = frozenset({"class_declaration", "class", "abstract_class_declaration"})
SCOPE_TYPES = FUNCTION_TYPES | CLASS_TYPES
LOOP_TYPES = frozenset({"for_statement", "for_in_statement", "while_statement", "do_statement"})
BLOCK_TYPES = LOOP_TYPES | frozenset({"if_statement", "try_statement", "switch_statement", "with_statement"})
TERMINATOR_TYPES = frozenset({"return_statement", "throw_statement", "break_statement", "continue_statement"})
#: Statements that still take effect, or have no runtime effect, when written after a terminator.
HOISTED_OR_TYPE_ONLY = frozenset({
    "function_declaration", "generator_function_declaration", "type_alias_declaration", "interface_declaration",
    "ambient_declaration", "empty_statement", "comment",
})
LOGICAL_OPERATORS = frozenset({"&&", "||", "??"})
LOGICAL_ASSIGNMENTS = frozenset({"&&=", "||=", "??="})
#: Array methods whose callback runs once per element, so the callback body is a loop body.
ITERATING_METHODS = frozenset({
    "map", "filter", "forEach", "some", "every", "find", "findIndex", "findLast", "findLastIndex", "reduce",
    "reduceRight", "flatMap", "sort",
})


def text(node: Node) -> str:
    return node.text.decode("utf-8", "replace")


def location_of(node: Node) -> Location:
    """1-based lines; columns count UTF-8 bytes from 1, like the Python side (``ast`` col_offset is bytes)."""
    (row, col), (end_row, end_col) = node.start_point, node.end_point
    return Location(line=row + 1, column=col + 1, end_line=end_row + 1, end_column=end_col + 1)


def line_of(node: Node) -> int:
    return node.start_point[0] + 1


def end_line_of(node: Node) -> int:
    return node.end_point[0] + 1


def snippet(lines: list[str], node: Node, max_lines: int = 3) -> str:
    start, end = node.start_point[0], node.end_point[0] + 1
    chosen = lines[start:min(end, start + max_lines)]
    out = textwrap.dedent("\n".join(line.rstrip() for line in chosen))
    if end - start > max_lines:
        out += "\n..."
    return out


def walk(node: Node) -> Iterator[Node]:
    """Every named descendant of ``node`` (pre-order), excluding ``node`` itself."""
    stack = list(reversed(node.named_children))
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(current.named_children))


def walk_scope(node: Node) -> Iterator[Node]:
    """Like :func:`walk` but does not descend into nested functions or classes (it still yields them)."""
    stack = list(reversed(node.named_children))
    while stack:
        current = stack.pop()
        yield current
        if current.type not in SCOPE_TYPES:
            stack.extend(reversed(current.named_children))


def statements(block: Node) -> list[Node]:
    """The statements of a block, program or switch case, without comments."""
    if block.type == "switch_case" or block.type == "switch_default":
        return [c for c in block.children_by_field_name("body") if c.type != "comment"]
    return [c for c in block.named_children if c.type != "comment"]


def body_of(func: Node) -> Node | None:
    return func.child_by_field_name("body")


def has_block_body(func: Node) -> bool:
    body = body_of(func)
    return body is not None and body.type == "statement_block"


def is_async(func: Node) -> bool:
    return any(c.type == "async" for c in func.children)


def is_generator(func: Node) -> bool:
    return "generator" in func.type or any(c.type == "*" for c in func.children)


def parameters(func: Node) -> list[Node]:
    """Declared parameters, excluding comments and a TypeScript ``this`` parameter."""
    single = func.child_by_field_name("parameter")  # `x => ...`
    if single is not None:
        return [single]
    params = func.child_by_field_name("parameters")
    if params is None:
        return []
    out = []
    for p in params.named_children:
        if p.type == "comment":
            continue
        pattern = p.child_by_field_name("pattern")
        if pattern is not None and pattern.type == "this":
            continue
        out.append(p)
    return out


def plain_parameter_name(param: Node) -> str | None:
    """The name of a parameter that is a bare identifier (optionally type-annotated), else None."""
    if param.type == "identifier":
        return text(param)
    if param.type == "required_parameter":
        pattern = param.child_by_field_name("pattern")
        has_extra = param.child_by_field_name("value") is not None or any(
            c.type in {"accessibility_modifier", "override_modifier", "readonly"} for c in param.children
        )
        if pattern is not None and pattern.type == "identifier" and not has_extra:
            return text(pattern)
    return None


def has_type_annotation(param: Node) -> bool:
    return param.child_by_field_name("type") is not None


@dataclass(frozen=True)
class JsFunction:
    node: Node
    name: str
    qualified_name: str
    class_name: str | None

    @property
    def is_method(self) -> bool:
        return self.node.type == "method_definition"


def function_name(func: Node) -> str | None:
    """The name a function is known by: its own name, or the variable / property / field it is assigned to."""
    own = func.child_by_field_name("name")
    if own is not None:
        return text(own)
    parent = func.parent
    if parent is None:
        return None
    if parent.type == "variable_declarator" and parent.child_by_field_name("name").type == "identifier":
        return text(parent.child_by_field_name("name"))
    if parent.type == "assignment_expression":
        left = parent.child_by_field_name("left")
        if left.type == "identifier":
            return text(left)
        if left.type == "member_expression":
            return text(left.child_by_field_name("property"))
    if parent.type == "pair":
        key = parent.child_by_field_name("key")
        if key.type in {"property_identifier", "identifier", "private_property_identifier"}:
            return text(key)
    if parent.type in {"public_field_definition", "field_definition"}:
        prop = parent.child_by_field_name("name") or parent.child_by_field_name("property")
        if prop is not None:
            return text(prop)
    return None


def iter_functions(root: Node) -> Iterator[JsFunction]:
    """Every function with a body that counts as its own unit: named functions, methods and functions bound to
    a name, plus anonymous functions with a block body (callbacks). Expression-bodied anonymous arrows such as
    ``x => x + 1`` are treated like Python lambdas: part of the enclosing function."""

    def visit(node: Node, prefix: str, class_name: str | None) -> Iterator[JsFunction]:
        for child in node.named_children:
            if child.type in FUNCTION_TYPES and body_of(child) is not None:
                name = function_name(child)
                if name is None and not has_block_body(child):
                    yield from visit(child, prefix, class_name)
                    continue
                label = name or f"<anonymous@{line_of(child)}>"
                qname = f"{prefix}{label}"
                yield JsFunction(child, label, qname, class_name if child.type == "method_definition" else None)
                yield from visit(child, f"{qname}.<locals>.", None)
            elif child.type in CLASS_TYPES:
                name_node = child.child_by_field_name("name")
                cname = text(name_node) if name_node is not None else (function_name(child) or "<class>")
                yield from visit(child, f"{prefix}{cname}.", cname)
            else:
                yield from visit(child, prefix, class_name)

    yield from visit(root, "", None)


def cyclomatic_complexity(node: Node) -> int:
    """McCabe complexity: 1 + decision points in this scope (the points ESLint's `complexity` rule counts)."""
    return 1 + sum(1 for child in walk_scope(node) if _is_decision(child))


_DECISION_TYPES = LOOP_TYPES | {"if_statement", "ternary_expression", "conditional_expression", "catch_clause",
                                "switch_case"}  # `default:` is a separate node type (switch_default): no path


def _is_decision(node: Node) -> bool:
    if node.type in _DECISION_TYPES:
        return True
    if node.type == "binary_expression":
        return _operator(node) in LOGICAL_OPERATORS
    if node.type == "augmented_assignment_expression":
        return _operator(node) in LOGICAL_ASSIGNMENTS
    return False


def _operator(node: Node) -> str | None:
    op = node.child_by_field_name("operator")
    return text(op) if op is not None else None


def operator(node: Node) -> str | None:
    return _operator(node)


def child_blocks(stmt: Node) -> list[Node]:
    """Nodes nested one level under a block statement. ``else if`` is a sibling branch, not a deeper level."""
    kind = stmt.type
    if kind == "if_statement":
        blocks = [stmt.child_by_field_name("consequence")]
        alternative = stmt.child_by_field_name("alternative")
        while alternative is not None:
            inner = next((c for c in alternative.named_children if c.type != "comment"), None)
            if inner is not None and inner.type == "if_statement":
                blocks.append(inner.child_by_field_name("consequence"))
                alternative = inner.child_by_field_name("alternative")
            else:
                blocks.extend(c for c in alternative.named_children if c.type != "comment")
                alternative = None
        return [b for b in blocks if b is not None]
    if kind in LOOP_TYPES or kind == "with_statement":
        body = stmt.child_by_field_name("body")
        return [body] if body is not None else []
    if kind == "try_statement":
        out = [stmt.child_by_field_name("body")]
        handler = stmt.child_by_field_name("handler")
        if handler is not None:
            out.append(handler.child_by_field_name("body"))
        finalizer = stmt.child_by_field_name("finalizer")
        if finalizer is not None:
            out.append(finalizer.child_by_field_name("body") or finalizer)
        return [b for b in out if b is not None]
    if kind == "switch_statement":
        body = stmt.child_by_field_name("body")
        return [body] if body is not None else []
    return []


def deepest_block(node: Node, depth: int = 0) -> tuple[int, Node | None]:
    """(depth, the innermost block statement at that depth) within the scope of ``node``."""
    return _scan(node.named_children, depth)


def _scan(nodes: list[Node], depth: int) -> tuple[int, Node | None]:
    best: tuple[int, Node | None] = (depth, None)
    for child in nodes:
        if child.type in SCOPE_TYPES:
            continue
        if child.type in BLOCK_TYPES:
            if depth + 1 > best[0]:
                best = (depth + 1, child)
            for block in child_blocks(child):
                inner = _scan([block], depth + 1)
                if inner[0] > best[0]:
                    best = inner
        else:
            inner = _scan(child.named_children, depth)
            if inner[0] > best[0]:
                best = inner
    return best


def max_nesting_depth(node: Node) -> int:
    return deepest_block(node)[0]


def enclosing(node: Node, types: frozenset[str] | set[str]) -> Node | None:
    current = node.parent
    while current is not None:
        if current.type in types:
            return current
        current = current.parent
    return None


def is_descendant(node: Node, ancestor: Node) -> bool:
    current = node
    while current is not None:
        if current == ancestor:
            return True
        current = current.parent
    return False
