"""Good practices in C and C++ that can be verified from the file alone.

Every check is conservative: it reports a strength only when the evidence is visible (a buffer's declared
size, a NULL test that comes before any other use). When the evidence is not in the file, for example a
buffer that arrives as a pointer parameter, nothing is claimed either way.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..cfamily import syntax
from ..cfamily.syntax import Node, text
from ..models import Strength
from ..treesitter.nodes import line_of, location_of
from . import StrengthSpec, check

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

C_FAMILY = ("c", "cpp")

_SCANF_FORMAT_ARG = {"scanf": 0, "fscanf": 1, "sscanf": 1}
# %% | %[*][width][length](conversion or scanset)
_CONVERSION = re.compile(r"%(?:%|(\*)?(\d+)?(?:hh|h|ll|l|L|j|z|t|q)?(\[\^?\]?[^\]]*\]|[A-Za-z]))")
_SIZED_CALLS = {"fgets": (0, 1), "snprintf": (0, 1), "vsnprintf": (0, 1)}  # name -> (buffer arg, size arg)
_ALLOCATORS = {"malloc", "calloc", "realloc", "aligned_alloc", "strdup", "strndup", "fopen", "fdopen", "tmpfile"}
_NULLS = {"NULL", "0", "nullptr", "(void*)0", "(void *)0"}
_COMPARISONS = {"==", "!=", "<", "<=", ">", ">="}
_SIZEOF_NAME = re.compile(r"sizeof\s*\(?\s*([A-Za-z_]\w*)\s*\)?")
_SIZEOF_COUNT = re.compile(
    r"sizeof\s*\(?\s*([A-Za-z_]\w*)\s*\)?\s*/\s*sizeof\s*\(?\s*(?:\*\s*\1|\1\s*\[\s*0\s*\])\s*\)?")


@dataclass(frozen=True)
class ArraySize:
    text: str  # as written: `50`, `N`, `MAX_NAME + 1`
    value: int | None  # when it is a literal or a numeric #define


def _strength(ctx: TreeRuleContext, spec: StrengthSpec, node: Node, message: str) -> Strength:
    return Strength(check_id=spec.check_id, name=spec.name, message=message, location=location_of(node),
                    evidence=ctx.snippet(node, 1), symbol=ctx.enclosing_symbol(node))


# --------------------------------------------------------------------------------------------- helpers

def _calls(ctx: TreeRuleContext) -> Iterator[tuple[Node, str]]:
    for node in syntax.walk(ctx.root):
        if node.type == "call_expression" and not node.has_error:
            name = syntax.call_name(node)
            if name is not None:
                yield node, name.removeprefix("std::")


def _defines(root: Node) -> dict[str, int]:
    out: dict[str, int] = {}
    for node in syntax.walk(root):
        if node.type == "preproc_def":
            name, value = node.child_by_field_name("name"), node.child_by_field_name("value")
            if name is not None and value is not None:
                number = _int(text(value).strip())
                if number is not None:
                    out[text(name)] = number
    return out


def _int(raw: str) -> int | None:
    raw = raw.strip().strip("()").strip().rstrip("uUlL")
    try:
        return int(raw, 0)
    except ValueError:
        return None


def _value(node: Node | None, defines: dict[str, int]) -> int | None:
    if node is None:
        return None
    raw = text(node).strip().strip("()").strip()
    return defines.get(raw) if raw in defines else _int(raw)


def _enclosing_function(node: Node) -> Node | None:
    current = node.parent
    while current is not None and current.type != "function_definition":
        current = current.parent
    return current


def _array_declarations(scope: Node, *, top_level_only: bool) -> Iterator[tuple[str, Node]]:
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


def _array_size(ctx: TreeRuleContext, name: str, at: Node, defines: dict[str, int]) -> ArraySize | None:
    """The declared size of array `name` visible at `at`, when its declarations agree on one size."""
    func = _enclosing_function(at)
    for scope, top in ((func, False), (ctx.root, True)):
        if scope is None:
            continue
        found = [decl for found, decl in _array_declarations(scope, top_level_only=top) if found == name]
        if found:
            sizes = {(text(size), _value(size, defines)) if size is not None else None
                     for decl in found for size in [decl.child_by_field_name("size")]}
            if len(sizes) != 1 or None in sizes:
                return None  # `char s[]` or declarations that disagree: no claim
            raw, value = next(iter(sizes))
            return ArraySize(raw, value)
        if scope is func and (_is_parameter(func, name) or _declares(func, name)):
            return None  # a parameter or a non-array local shadows any global array of that name
    return None


def _declares(scope: Node, name: str) -> bool:
    for decl in syntax.walk(scope):
        if decl.type == "declaration":
            for declarator in decl.children_by_field_name("declarator"):
                ident = syntax.declared_name(declarator)
                if ident is not None and text(ident) == name:
                    return True
    return False


def _is_parameter(func: Node, name: str) -> bool:
    return any(syntax.parameter_name(p) == name for p in syntax.parameters(func))


def _unparen(node: Node) -> Node:
    """The outermost node of a chain of parentheses around `node` (the one whose parent is the context)."""
    while node.parent is not None and node.parent.type == "parenthesized_expression":
        node = node.parent
    return node


def _operator(node: Node) -> str | None:
    op = node.child_by_field_name("operator")
    return text(op) if op is not None else None


def _is_test(node: Node) -> bool:
    """`node` is used as a truth test: `!p`, `p == NULL`, `if (p)`, `p && ...`, `p ? a : b`."""
    outer = _unparen(node)
    parent = outer.parent
    if parent is None:
        return False
    if parent.type == "unary_expression" and _operator(parent) == "!":
        return True
    if parent.type == "binary_expression":
        op = _operator(parent)
        if op in {"&&", "||"}:
            return True
        if op in {"==", "!="}:
            other = parent.child_by_field_name("right" if parent.child_by_field_name("left") == outer else "left")
            return other is not None and text(other).replace(" ", "") in {n.replace(" ", "") for n in _NULLS}
    if parent.type in {"if_statement", "while_statement", "condition_clause", "do_statement"}:
        return True
    if parent.type == "conditional_expression" and parent.child_by_field_name("condition") == outer:
        return True
    return parent.type == "for_statement" and parent.child_by_field_name("condition") == outer


# --------------------------------------------------------------------------------------------- checks

@check("GP001", "bounded-scanf",
       "Every `%s` / `%[` conversion of a `scanf`-family call has a width, and the width leaves room for the "
       "terminating `\\0` in the declared buffer.", *C_FAMILY)
def bounded_scanf(ctx: TreeRuleContext, spec: StrengthSpec):
    defines = _defines(ctx.root)
    for call, name in _calls(ctx):
        if name not in _SCANF_FORMAT_ARG:
            continue
        args = syntax.arguments(call)
        index = _SCANF_FORMAT_ARG[name]
        if len(args) <= index or args[index].type != "string_literal" or not text(args[index]).startswith('"'):
            continue
        fmt = text(args[index])[1:-1]
        position, strings, ok = index + 1, [], True
        for match in _CONVERSION.finditer(fmt):
            suppressed, width, conversion = match.groups()
            if conversion is None:  # "%%"
                continue
            if suppressed:  # `%*s` reads and discards: nothing is written
                continue
            if conversion == "s" or conversion.startswith("["):
                if width is None:
                    ok = False  # one unbounded string conversion spoils the call
                    break
                dest = args[position] if position < len(args) else None
                size = (_array_size(ctx, text(dest), call, defines)
                        if dest is not None and dest.type == "identifier" else None)
                if size is not None and size.value is not None and int(width) > size.value - 1:
                    ok = False  # the width overflows the buffer
                    break
                strings.append((int(width), text(dest) if dest is not None else "?", size))
            position += 1
        if not ok or not strings:
            continue
        verified = [f"`{dest}[{size.text}]`" for width, dest, size in strings if size and size.value is not None]
        widths = ", ".join(f"%{w}s" for w, _, _ in strings)
        if len(verified) == len(strings):
            message = (f"`{name}` reads at most {_join(w for w, _, _ in strings)} characters into "
                       f"{_join(verified)}, leaving room for the terminating `\\0`: the input cannot overflow it.")
        else:
            message = (f"`{name}` limits every string it reads ({widths}), so long input cannot run past the "
                       "buffer as long as the buffer holds width + 1 bytes.")
        yield _strength(ctx, spec, call, message)


def _join(items) -> str:
    items = [str(i) for i in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


@check("GP002", "sized-buffer-call",
       "`fgets` / `snprintf` receive a size that matches the destination buffer (`sizeof buf` or a constant no "
       "larger than its declared size).", *C_FAMILY)
def sized_buffer_call(ctx: TreeRuleContext, spec: StrengthSpec):
    defines = _defines(ctx.root)
    for call, name in _calls(ctx):
        if name not in _SIZED_CALLS:
            continue
        buf_index, size_index = _SIZED_CALLS[name]
        args = syntax.arguments(call)
        if len(args) <= size_index or args[buf_index].type != "identifier":
            continue
        buf, size_arg = text(args[buf_index]), args[size_index]
        declared = _array_size(ctx, buf, call, defines)
        if declared is None:
            continue  # a pointer: `sizeof buf` would be the pointer's size, so nothing is claimed
        match = _SIZEOF_NAME.fullmatch(text(size_arg).strip())
        if size_arg.type == "sizeof_expression" and match and match.group(1) == buf:
            yield _strength(ctx, spec, call, f"`{name}` is given `{text(size_arg)}`, so the limit always matches "
                                             f"`{buf}[{declared.text}]`, even if the array is resized later.")
            continue
        limit = _value(size_arg, defines)
        if text(size_arg).strip() == declared.text or (
                limit is not None and declared.value is not None and limit <= declared.value):
            yield _strength(ctx, spec, call, f"`{name}` is limited to {text(size_arg)} bytes, which fits "
                                             f"`{buf}[{declared.text}]`.")


@check("GP003", "checked-result",
       "The result of an allocation, `fopen` or `scanf` is tested before it is used, so failure is handled.",
       *C_FAMILY)
def checked_result(ctx: TreeRuleContext, spec: StrengthSpec):
    for call, name in _calls(ctx):
        if name in _SCANF_FORMAT_ARG:
            outer = _unparen(call)
            parent = outer.parent
            if parent is not None and parent.type == "binary_expression" and _operator(parent) in _COMPARISONS:
                yield _strength(ctx, spec, call, f"The return value of `{name}` is checked "
                                                 f"(`{text(parent).replace(text(outer), name + '(...)')}`), so "
                                                 "invalid or missing input is detected.")
            elif _is_test(call):
                yield _strength(ctx, spec, call, f"The return value of `{name}` is tested, so invalid or "
                                                 "missing input is detected.")
            continue
        if name not in _ALLOCATORS:
            continue
        target, holder = _assigned_name(call)
        if target is None:
            continue
        if name == "realloc" and any(text(a) == target for a in syntax.arguments(call)):
            continue  # `p = realloc(p, n)` loses the old block on failure even when checked
        what = "a missing or unreadable file is handled" if "open" in name or name == "tmpfile" else \
            "an allocation failure is handled"
        if holder is not None and _is_test(holder):  # `if ((p = malloc(n)) == NULL)`
            yield _strength(ctx, spec, call, f"`{target}` from `{name}` is checked for NULL right where it is "
                                             f"assigned, so {what}.")
            continue
        func = _enclosing_function(call)
        if func is None:
            continue
        first_use = next((n for n in syntax.walk(func) if n.type == "identifier" and text(n) == target
                          and n.start_byte >= call.end_byte), None)
        if first_use is not None and _is_test(first_use):
            yield _strength(ctx, spec, call, f"`{target}` from `{name}` is checked for NULL on line "
                                             f"{line_of(first_use)} before it is used, so {what}.")


def _assigned_name(call: Node) -> tuple[str | None, Node | None]:
    """(`p`, None) for `T *p = call(...)`; (`p`, the assignment) for `p = call(...)`."""
    outer = _unparen(call)
    parent = outer.parent
    if parent is None:
        return None, None
    if parent.type == "init_declarator":
        name = syntax.declared_name(parent.child_by_field_name("declarator"))
        return (text(name) if name is not None else None), None
    if parent.type == "assignment_expression" and _operator(parent) in {"=", None}:
        left = parent.child_by_field_name("left")
        if left is not None and left.type == "identifier":
            return text(left), parent
    return None, None


@check("GP004", "const-pointer-parameter",
       "A pointer or reference parameter is declared `const`, so the function promises not to modify the "
       "caller's data.", *C_FAMILY)
def const_pointer_parameter(ctx: TreeRuleContext, spec: StrengthSpec):
    for info in ctx.functions:
        if info.node.type != "function_definition" or info.node.has_error:
            continue
        pointers, references = [], []
        first = None
        for param in syntax.parameters(info.node):
            if param.type != "parameter_declaration":
                continue
            const = any(c.type == "type_qualifier" and text(c) == "const" for c in param.children)
            declarator = param.child_by_field_name("declarator")
            name = syntax.parameter_name(param)
            if not const or declarator is None or name is None:
                continue
            if declarator.type == "pointer_declarator":
                pointers.append(name)
            elif declarator.type == "reference_declarator":
                references.append(name)
            else:
                continue
            first = first or param
        if first is None:
            continue
        parts = []
        if pointers:
            kind = "is a pointer" if len(pointers) == 1 else "are pointers"
            parts.append(f"{_join(f'`{n}`' for n in pointers)} {kind} to const")
        if references:
            parts.append(f"{_join(f'`{n}`' for n in references)} {'is' if len(references) == 1 else 'are'} "
                         "passed by const reference (no copy)")
        yield _strength(ctx, spec, first, f"{'; '.join(parts)}: `{info.name}` promises not to "
                                          "change the caller's data.")


@check("GP005", "bounded-index-loop",
       "A counting `for` loop stops at the declared size of every array it indexes with its counter.", *C_FAMILY)
def bounded_index_loop(ctx: TreeRuleContext, spec: StrengthSpec):
    defines = _defines(ctx.root)
    for loop in syntax.walk(ctx.root):
        if loop.type != "for_statement" or loop.has_error:
            continue
        counter = _counter(loop)
        condition = loop.child_by_field_name("condition")
        body = loop.child_by_field_name("body")
        if counter is None or condition is None or body is None:
            continue
        if condition.type != "binary_expression" or _operator(condition) != "<":
            continue
        left, bound = condition.child_by_field_name("left"), condition.child_by_field_name("right")
        if left is None or bound is None or text(left) != counter:
            continue
        if _writes(body, counter):
            continue
        arrays = sorted({text(arg) for node in syntax.walk(body) if node.type == "subscript_expression"
                         for arg, index in [_subscript(node)] if arg is not None and arg.type == "identifier"
                         and index is not None and text(index).strip() == counter})
        checked = []
        for array in arrays:
            size = _array_size(ctx, array, loop, defines)
            if size is None:
                continue
            if not _bound_fits(bound, array, size, defines):
                checked = []
                break
            checked.append((array, size))
        if checked:
            names = _join(f"`{a}[{counter}]`" for a, _ in checked)
            sizes = _join(f"`{a}[{s.text}]`" for a, s in checked)
            yield _strength(ctx, spec, condition, f"The loop stops before `{text(bound)}`, the size of {sizes}, so "
                                                  f"{names} stays in bounds.")


def _counter(loop: Node) -> str | None:
    """`i` for loops that start `i` at 0 and step it by one: `for (int i = 0; ...; i++)`."""
    init, update = loop.child_by_field_name("initializer"), loop.child_by_field_name("update")
    if init is None or update is None:
        return None
    name = None
    if init.type == "declaration":
        decls = init.children_by_field_name("declarator")
        if len(decls) == 1 and decls[0].type == "init_declarator":
            ident, value = decls[0].child_by_field_name("declarator"), decls[0].child_by_field_name("value")
            if ident is not None and ident.type == "identifier" and value is not None and text(value) == "0":
                name = text(ident)
    elif init.type == "assignment_expression":
        left, right = init.child_by_field_name("left"), init.child_by_field_name("right")
        if left is not None and left.type == "identifier" and right is not None and text(right) == "0":
            name = text(left)
    if name is None:
        return None
    step = text(update).replace(" ", "")
    return name if step in {f"{name}++", f"++{name}", f"{name}+=1", f"{name}={name}+1"} else None


def _writes(body: Node, name: str) -> bool:
    for node in syntax.walk(body):
        if node.type in {"assignment_expression", "update_expression"}:
            target = node.child_by_field_name("left") or node.child_by_field_name("argument")
            if target is not None and text(target) == name:
                return True
        if node.type == "pointer_expression" and _operator(node) == "&":
            arg = node.child_by_field_name("argument")
            if arg is not None and text(arg) == name:
                return True  # its address escapes
    return False


def _subscript(node: Node) -> tuple[Node | None, Node | None]:
    arg = node.child_by_field_name("argument")
    index = node.child_by_field_name("index")
    if index is None:  # C++ grammar: `subscript_argument_list`
        indices = node.child_by_field_name("indices")
        if indices is not None and len(indices.named_children) == 1:
            index = indices.named_children[0]
    return arg, index


def _bound_fits(bound: Node, array: str, size: ArraySize, defines: dict[str, int]) -> bool:
    raw = text(bound).strip()
    if raw == size.text:
        return True
    count = _SIZEOF_COUNT.fullmatch(raw)
    if count and count.group(1) == array:
        return True
    limit = _value(bound, defines)
    return limit is not None and size.value is not None and limit <= size.value
