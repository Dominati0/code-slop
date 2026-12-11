"""Shared facts about C buffers, calls and NULL tests, used by the buffer rules and the strength checks.

Everything here reads one file without the preprocessor: an array's size is known only when it is declared
in the file, and only `#define NAME <number>` macros of the same file are evaluated.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from . import syntax
from .syntax import Node, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

SCANF_FORMAT_ARG = {"scanf": 0, "fscanf": 1, "sscanf": 1}
# %% | %[*][width][length](conversion or scanset)
CONVERSION = re.compile(r"%(?:%|(\*)?(\d+)?(?:hh|h|ll|l|L|j|z|t|q)?(\[\^?\]?[^\]]*\]|[A-Za-z]))")
SIZED_CALLS = {"fgets": (0, 1), "snprintf": (0, 1), "vsnprintf": (0, 1)}  # name -> (buffer arg, size arg)
ALLOCATORS = {"malloc", "calloc", "realloc", "aligned_alloc", "strdup", "strndup", "fopen", "fdopen", "tmpfile"}
NULLS = {"NULL", "0", "nullptr", "(void*)0", "(void *)0"}
COMPARISONS = {"==", "!=", "<", "<=", ">", ">="}
SIZEOF_NAME = re.compile(r"sizeof\s*\(?\s*([A-Za-z_]\w*)\s*\)?")
SIZEOF_COUNT = re.compile(
    r"sizeof\s*\(?\s*([A-Za-z_]\w*)\s*\)?\s*/\s*sizeof\s*\(?\s*(?:\*\s*\1|\1\s*\[\s*0\s*\])\s*\)?")


@dataclass(frozen=True)
class ArraySize:
    text: str  # as written: `50`, `N`, `MAX_NAME + 1`
    value: int | None  # when it is a literal or a numeric #define


def named_calls(ctx: TreeRuleContext) -> Iterator[tuple[Node, str]]:
    for node in syntax.walk(ctx.root):
        if node.type == "call_expression" and not node.has_error:
            name = syntax.call_name(node)
            if name is not None:
                yield node, name.removeprefix("std::")


def numeric_defines(root: Node) -> dict[str, int]:
    out: dict[str, int] = {}
    for node in syntax.walk(root):
        if node.type == "preproc_def":
            name, value = node.child_by_field_name("name"), node.child_by_field_name("value")
            if name is not None and value is not None:
                number = parse_int(text(value).strip())
                if number is not None:
                    out[text(name)] = number
    return out


def parse_int(raw: str) -> int | None:
    raw = raw.strip().strip("()").strip().rstrip("uUlL")
    try:
        return int(raw, 0)
    except ValueError:
        return None


def const_value(node: Node | None, defines: dict[str, int]) -> int | None:
    if node is None:
        return None
    raw = text(node).strip().strip("()").strip()
    return defines.get(raw) if raw in defines else parse_int(raw)


def enclosing_function(node: Node) -> Node | None:
    current = node.parent
    while current is not None and current.type != "function_definition":
        current = current.parent
    return current


def array_declarations(scope: Node, *, top_level_only: bool) -> Iterator[tuple[str, Node]]:
    nodes = scope.named_children if top_level_only else syntax.walk(scope)
    for decl in nodes:
        if decl.type != "declaration":
            continue
        for declarator in decl.children_by_field_name("declarator"):
            if declarator.type == "init_declarator":
                declarator = declarator.child_by_field_name("declarator")
            if declarator is None or declarator.type != "array_declarator":
                continue
            name = declarator.child_by_field_name("declarator")
            if name is not None and name.type == "identifier":  # one dimension, plain name
                yield text(name), declarator


def array_size(ctx: TreeRuleContext, name: str, at: Node, defines: dict[str, int]) -> ArraySize | None:
    """The declared size of array `name` visible at `at`, when its declarations agree on one size."""
    func = enclosing_function(at)
    for scope, top in ((func, False), (ctx.root, True)):
        if scope is None:
            continue
        found = [decl for found, decl in array_declarations(scope, top_level_only=top) if found == name]
        if found:
            sizes = {(text(size), const_value(size, defines)) if size is not None else None
                     for decl in found for size in [decl.child_by_field_name("size")]}
            if len(sizes) != 1 or None in sizes:
                return None  # `char s[]` or declarations that disagree: no claim
            raw, value = next(iter(sizes))
            return ArraySize(raw, value)
        if scope is func and (is_parameter(func, name) or declares(func, name)):
            return None  # a parameter or a non-array local shadows any global array of that name
    return None


def declares(scope: Node, name: str) -> bool:
    for decl in syntax.walk(scope):
        if decl.type == "declaration":
            for declarator in decl.children_by_field_name("declarator"):
                ident = syntax.declared_name(declarator)
                if ident is not None and text(ident) == name:
                    return True
    return False


def is_parameter(func: Node, name: str) -> bool:
    return any(syntax.parameter_name(p) == name for p in syntax.parameters(func))


def unparen(node: Node) -> Node:
    """The outermost node of a chain of parentheses around `node` (the one whose parent is the context)."""
    while node.parent is not None and node.parent.type == "parenthesized_expression":
        node = node.parent
    return node


def operator_of(node: Node) -> str | None:
    op = node.child_by_field_name("operator")
    return text(op) if op is not None else None


def is_test(node: Node) -> bool:
    """`node` is used as a truth test: `!p`, `p == NULL`, `if (p)`, `p && ...`, `p ? a : b`."""
    outer = unparen(node)
    parent = outer.parent
    if parent is None:
        return False
    if parent.type == "unary_expression" and operator_of(parent) == "!":
        return True
    if parent.type == "binary_expression":
        op = operator_of(parent)
        if op in {"&&", "||"}:
            return True
        if op in {"==", "!="}:
            other = parent.child_by_field_name("right" if parent.child_by_field_name("left") == outer else "left")
            return other is not None and text(other).replace(" ", "") in {n.replace(" ", "") for n in NULLS}
    if parent.type in {"if_statement", "while_statement", "condition_clause", "do_statement"}:
        return True
    if parent.type == "conditional_expression" and parent.child_by_field_name("condition") == outer:
        return True
    return parent.type == "for_statement" and parent.child_by_field_name("condition") == outer


def assigned_name(call: Node) -> tuple[str | None, Node | None]:
    """(`p`, None) for `T *p = call(...)`; (`p`, the assignment) for `p = call(...)`. Casts are looked
    through: `int *p = (int *)malloc(n)`."""
    outer = unparen(call)
    while outer.parent is not None and outer.parent.type == "cast_expression":
        outer = unparen(outer.parent)
    parent = outer.parent
    if parent is None:
        return None, None
    if parent.type == "init_declarator":
        name = syntax.declared_name(parent.child_by_field_name("declarator"))
        return (text(name) if name is not None else None), None
    if parent.type == "assignment_expression" and operator_of(parent) in {"=", None}:
        left = parent.child_by_field_name("left")
        if left is not None and left.type == "identifier":
            return text(left), parent
    return None, None




# ── Across functions ──────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class CallerSize:
    """What every call in the file passes for a pointer parameter: arrays whose sizes are declared."""

    value: int  # the smallest of them
    largest: int
    callers: tuple[tuple[int, str], ...]  # (line of the call, `name[50]`) for each call

    def describe(self) -> str:
        """"the call on line 12 passes `name[50]`" or "the 3 calls (lines …) pass arrays of at least 20 bytes"."""
        if len(self.callers) == 1:
            line, shown = self.callers[0]
            return f"the call on line {line} passes {shown}"
        lines = ", ".join(str(line) for line, _ in self.callers[:5]) + (" …" if len(self.callers) > 5 else "")
        return f"the {len(self.callers)} calls (lines {lines}) pass arrays of at least {self.value} bytes"


MAX_CALL_DEPTH = 3


def caller_size(ctx: TreeRuleContext, name: str, at: Node, defines: dict[str, int],
                _depth: int = 0) -> CallerSize | None:
    """For a parameter `name` of the function around `at`: the smallest declared array size that the calls in this
    file pass for it, when every call passes one (directly, or through the same parameter of another function in
    the file, up to three levels).

    No claim when the function is never called here, when its address is taken (it may be called through a
    pointer), when it has several definitions (overloads), or when the parameter is reassigned in its body."""
    func = enclosing_function(at)
    if func is None or _depth > MAX_CALL_DEPTH:
        return None
    params = [syntax.parameter_name(p) for p in syntax.parameters(func)]
    if name not in params or _reassigned(func, name):
        return None
    index = params.index(name)
    fname, scope = syntax.function_name(func)
    if not fname or scope:
        return None
    calls, definitions = [], 0
    for node in syntax.walk(ctx.root):
        if node.type == "function_definition" and syntax.function_name(node)[0] == fname:
            definitions += 1
        if node.type != "identifier" or text(node) != fname:
            continue
        parent = node.parent
        if parent is not None and parent.type == "call_expression" and parent.child_by_field_name("function") == node:
            calls.append(parent)
        elif parent is None or parent.type != "function_declarator":
            return None  # its address is taken, or it is shadowed: calls may come from anywhere
    if definitions != 1 or not calls:
        return None
    found: list[tuple[int, str, int]] = []
    for call in calls:
        args = syntax.arguments(call)
        if len(args) <= index or args[index].type != "identifier":
            return None
        arg = text(args[index])
        size = array_size(ctx, arg, call, defines)
        if size is not None and size.value is not None:
            found.append((syntax.line_of(call), f"`{arg}[{size.text}]`", size.value))
            continue
        through = caller_size(ctx, arg, call, defines, _depth + 1)
        if through is None:
            return None
        if through.value != through.largest:
            return None  # sizes that differ along the way: keep the claim simple
        found.append((syntax.line_of(call), f"`{arg}` ({through.value} bytes from its own callers)",
                      through.value))
    values = [v for _, _, v in found]
    return CallerSize(min(values), max(values), tuple((line, shown) for line, shown, _ in found))


def _reassigned(func: Node, name: str) -> bool:
    for node in syntax.walk(func):
        if node.type == "assignment_expression":
            left = node.child_by_field_name("left")
            if left is not None and left.type == "identifier" and text(left) == name:
                return True
        elif node.type == "update_expression":
            arg = node.child_by_field_name("argument")
            if arg is not None and arg.type == "identifier" and text(arg) == name:
                return True
    return False
