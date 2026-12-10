"""Small AST helpers shared by the metrics engine and the rules."""

from __future__ import annotations

import ast
import textwrap
from collections.abc import Iterator
from dataclasses import dataclass

from .models import Location

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef
SCOPE_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
BLOCK_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.With,
    ast.AsyncWith,
    ast.Try,
    ast.TryStar,
    ast.Match,
)
LOOP_NODES = (ast.For, ast.AsyncFor, ast.While)


@dataclass(frozen=True)
class FunctionInfo:
    node: FunctionNode
    qualified_name: str
    class_name: str | None


def iter_functions(tree: ast.AST) -> Iterator[FunctionInfo]:
    """Yield every function, including methods and nested functions."""

    def walk(node: ast.AST, prefix: str, class_name: str | None) -> Iterator[FunctionInfo]:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qname = f"{prefix}{child.name}"
                yield FunctionInfo(child, qname, class_name)
                yield from walk(child, f"{qname}.<locals>.", None)
            elif isinstance(child, ast.ClassDef):
                yield from walk(child, f"{prefix}{child.name}.", child.name)
            else:
                yield from walk(child, prefix, class_name)

    yield from walk(tree, "", None)


def walk_scope(node: ast.AST) -> Iterator[ast.AST]:
    """Like ``ast.walk`` but does not descend into nested functions, classes or lambdas."""
    stack = list(ast.iter_child_nodes(node))
    while stack:
        current = stack.pop()
        yield current
        if not isinstance(current, SCOPE_NODES):
            stack.extend(ast.iter_child_nodes(current))


def cyclomatic_complexity(node: ast.AST) -> int:
    """McCabe complexity: 1 + number of decision points in this scope."""
    complexity = 1
    for child in walk_scope(node):
        if isinstance(child, (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler)):
            complexity += 1
        elif isinstance(child, ast.BoolOp):
            complexity += len(child.values) - 1
        elif isinstance(child, ast.comprehension):
            complexity += 1 + len(child.ifs)
        elif isinstance(child, ast.match_case):
            complexity += 1
    return complexity


def max_nesting_depth(body: list[ast.stmt]) -> int:
    """Deepest block nesting inside a statement list. ``elif`` does not add depth."""

    def depth_of(stmts: list[ast.stmt], depth: int) -> int:
        best = depth
        for stmt in stmts:
            if isinstance(stmt, SCOPE_NODES):
                continue
            if isinstance(stmt, BLOCK_NODES):
                best = max(best, max(depth_of(b, depth + 1) for b in child_blocks(stmt)))
        return best

    return depth_of(body, 0)


def child_blocks(stmt: ast.stmt) -> list[list[ast.stmt]]:
    """Statement lists nested directly under a block statement (elif flattened)."""
    if isinstance(stmt, ast.If):
        blocks = [stmt.body]
        orelse = stmt.orelse
        # Treat `elif` as a sibling branch, not a deeper level.
        while len(orelse) == 1 and isinstance(orelse[0], ast.If):
            blocks.append(orelse[0].body)
            orelse = orelse[0].orelse
        if orelse:
            blocks.append(orelse)
        return blocks
    if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
        return [stmt.body, stmt.orelse] if stmt.orelse else [stmt.body]
    if isinstance(stmt, (ast.With, ast.AsyncWith)):
        return [stmt.body]
    if isinstance(stmt, (ast.Try, ast.TryStar)):
        blocks = [stmt.body, *(h.body for h in stmt.handlers)]
        return blocks + [b for b in (stmt.orelse, stmt.finalbody) if b]
    if isinstance(stmt, ast.Match):
        return [case.body for case in stmt.cases]
    return []


def node_size(node: ast.AST) -> int:
    return sum(1 for _ in ast.walk(node))


def location_of(node: ast.AST) -> Location:
    return Location(
        line=getattr(node, "lineno", 1),
        column=getattr(node, "col_offset", 0) + 1,
        end_line=getattr(node, "end_lineno", None),
        end_column=(node.end_col_offset + 1) if getattr(node, "end_col_offset", None) is not None else None,
    )


def snippet(source_lines: list[str], node: ast.AST, max_lines: int = 3) -> str:
    """The source text of ``node``, trimmed to ``max_lines`` lines."""
    start = getattr(node, "lineno", 1) - 1
    end = getattr(node, "end_lineno", start + 1)
    lines = source_lines[start:min(end, start + max_lines)]
    text = textwrap.dedent("\n".join(line.rstrip() for line in lines))
    if end - start > max_lines:
        text += "\n..."
    return text


def stored_names(nodes) -> set[str]:
    """Names bound (assigned, deleted, loop targets) anywhere in ``nodes``."""
    names: set[str] = set()
    for node in nodes:
        for child in ast.walk(node):
            if isinstance(child, ast.Name) and isinstance(child.ctx, (ast.Store, ast.Del)):
                names.add(child.id)
    return names


def mutated_names(nodes, *, include_rebinding: bool = True) -> set[str]:
    """Names that are reassigned or whose methods / items / attributes are written in ``nodes``.

    Conservative: any method call on a name counts as a possible mutation. With ``include_rebinding=False``,
    only in-place changes count (method calls, item / attribute writes, augmented assignment).
    """
    names = stored_names(nodes) if include_rebinding else set()
    for node in nodes:
        for child in ast.walk(node):
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute):
                base = root_name(child.func.value)
                if base:
                    names.add(base)
            elif isinstance(child, (ast.Subscript, ast.Attribute)) and isinstance(child.ctx, (ast.Store, ast.Del)):
                base = root_name(child.value)
                if base:
                    names.add(base)
            elif isinstance(child, ast.AugAssign):
                base = root_name(child.target)
                if base:
                    names.add(base)
    return names


def root_name(node: ast.AST) -> str | None:
    while isinstance(node, (ast.Attribute, ast.Subscript)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None
