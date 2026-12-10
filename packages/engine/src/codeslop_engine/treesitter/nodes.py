"""Language-independent helpers over Tree-sitter nodes."""

from __future__ import annotations

import textwrap
from collections.abc import Callable, Iterable, Iterator
from typing import Any

from ..models import Location, SyntaxErrorInfo

Node = Any  # tree_sitter.Node; typed loosely so this module imports without the optional dependency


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


def walk_scope(node: Node, scope_types: Iterable[str]) -> Iterator[Node]:
    """Like :func:`walk` but does not descend into nodes of ``scope_types`` (it still yields them)."""
    stack = list(reversed(node.named_children))
    while stack:
        current = stack.pop()
        yield current
        if current.type not in scope_types:
            stack.extend(reversed(current.named_children))


def operator(node: Node) -> str | None:
    op = node.child_by_field_name("operator")
    return text(op) if op is not None else None


def enclosing(node: Node, types: Iterable[str]) -> Node | None:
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


def deepest_block(node: Node, *, block_types: Iterable[str], scope_types: Iterable[str],
                  child_blocks: Callable[[Node], list[Node]]) -> tuple[int, Node | None]:
    """(depth, the innermost block statement at that depth) within the scope of ``node``."""

    def scan(nodes: list[Node], depth: int) -> tuple[int, Node | None]:
        best: tuple[int, Node | None] = (depth, None)
        for child in nodes:
            if child.type in scope_types:
                continue
            if child.type in block_types:
                if depth + 1 > best[0]:
                    best = (depth + 1, child)
                for block in child_blocks(child):
                    inner = scan([block], depth + 1)
                    if inner[0] > best[0]:
                        best = inner
            else:
                inner = scan(child.named_children, depth)
                if inner[0] > best[0]:
                    best = inner
        return best

    return scan(node.named_children, 0)


def syntax_error(root: Node, source: str) -> SyntaxErrorInfo:
    """The first ERROR or MISSING node, as the engine's structured syntax error."""
    node = first_problem(root) or root
    row, col = node.start_point
    lines = source.splitlines()
    line_text = lines[row] if row < len(lines) else None
    if node.is_missing:
        message = f"expected `{node.type}`"
    else:
        first = text(node).strip().splitlines()
        shown = first[0][:30] if first else ""
        message = f"unexpected `{shown}`" if shown else "invalid syntax"
    return SyntaxErrorInfo(message=message, line=row + 1, column=col + 1, text=line_text)


def first_problem(root: Node) -> Node | None:
    """The first ERROR or MISSING node under ``root`` (in source order), or None."""
    problems = iter_problems(root)
    return next(problems, None)


def iter_problems(root: Node):
    """Every ERROR or MISSING node under ``root``, in source order (an ERROR's children are not searched)."""
    stack = [root]
    while stack:
        node = stack.pop()
        if node.is_error or node.is_missing:
            yield node
        elif node.has_error:
            stack.extend(reversed(node.children))


def parse_with(parsers: list[Any], source: str) -> tuple[Any | None, SyntaxErrorInfo | None]:
    """Try each parser in turn; return the first error-free tree, or the first parser's syntax error.
    Tree-sitter always recovers, but a tree with ERROR or MISSING nodes is never analysed."""
    data = source.encode("utf-8")
    first_error: SyntaxErrorInfo | None = None
    for parser in parsers:
        tree = parser.parse(data)
        if not tree.root_node.has_error:
            return tree, None
        if first_error is None:
            first_error = syntax_error(tree.root_node, source)
    return None, first_error
