"""C and C++ rules about buffer sizes and unchecked results (the weak side of strengths GP001–GP003).

CS029 reports a size that is larger than the buffer it guards, when both are visible in the file. CS030
reports an allocation or `fopen` result that is dereferenced before any NULL test. Both use the same
conservative facts as the strength checks (``cfamily.buffers``): no visible evidence, no finding.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..models import Dimension, Severity
from ..rules.base import RuleSpec, define, implements
from . import buffers, syntax
from .syntax import Node, line_of, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

C_FAMILY = ("c", "cpp")

define("CS029", "buffer-size-mismatch", Dimension.RELIABILITY,
       "A `scanf` width, or the size given to `fgets` / `snprintf`, is larger than the buffer declared in the "
       "file, or is `sizeof` of a pointer.",
       rationale="The size argument is the only thing that stops these calls at the end of the buffer; when it "
                 "is larger than the buffer, long input writes past it (CERT ARR38-C).")
define("CS030", "unchecked-result", Dimension.RELIABILITY,
       "The result of `malloc`, `calloc`, `realloc`, `strdup` or `fopen` is dereferenced before it is tested "
       "for NULL, or `p = realloc(p, n)` overwrites the only pointer to the block.",
       rationale="These functions return NULL on failure; using the result without a test turns an out-of-memory "
                 "or missing-file condition into a crash (CERT ERR33-C, MEM32-C).")

#: Library calls that dereference their pointer arguments (passing NULL is undefined behaviour).
_DEREFERENCING_CALLS = {
    "fprintf", "fputs", "fgets", "fscanf", "fread", "fwrite", "fclose", "fseek", "ftell", "rewind", "fgetc",
    "getc", "fputc", "putc", "fflush", "strcpy", "strncpy", "strcat", "strncat", "strlen", "strcmp", "strncmp",
    "memcpy", "memmove", "memset", "memcmp", "sprintf", "snprintf", "vsnprintf", "sscanf", "puts", "printf",
}


def _evidence(node: Node) -> str:
    return " ".join(text(node).split())


def _pointer_names(func: Node | None) -> set[str]:
    """Parameters and locals of `func` that are pointers (array parameters decay to pointers)."""
    if func is None:
        return set()
    names = set()
    for param in syntax.parameters(func):
        declarator = param.child_by_field_name("declarator")
        name = syntax.parameter_name(param)
        if name and declarator is not None and declarator.type in {"pointer_declarator", "array_declarator"}:
            names.add(name)
    for decl in syntax.walk(func):
        if decl.type != "declaration":
            continue
        for declarator in decl.children_by_field_name("declarator"):
            if declarator.type == "init_declarator":
                declarator = declarator.child_by_field_name("declarator")
            if declarator is not None and declarator.type == "pointer_declarator":
                ident = syntax.declared_name(declarator)
                if ident is not None:
                    names.add(text(ident))
    return names


@implements("CS029", *C_FAMILY)
def buffer_size_mismatch(ctx: TreeRuleContext, spec: RuleSpec):
    defines = buffers.numeric_defines(ctx.root)
    for call, name in buffers.named_calls(ctx):
        if name in buffers.SCANF_FORMAT_ARG:
            yield from _scanf_widths(ctx, spec, call, name, defines)
        elif name in buffers.SIZED_CALLS:
            yield from _sized_call(ctx, spec, call, name, defines)


def _scanf_widths(ctx, spec, call: Node, name: str, defines: dict[str, int]):
    args = syntax.arguments(call)
    index = buffers.SCANF_FORMAT_ARG[name]
    if len(args) <= index or args[index].type != "string_literal" or not text(args[index]).startswith('"'):
        return
    position = index + 1
    for match in buffers.CONVERSION.finditer(text(args[index])[1:-1]):
        suppressed, width, conversion = match.groups()
        if conversion is None or suppressed:
            continue
        dest = args[position] if position < len(args) else None
        position += 1
        if width is None or not (conversion == "s" or conversion.startswith("[")):
            continue
        if dest is None or dest.type != "identifier":
            continue
        size = buffers.array_size(ctx, text(dest), call, defines)
        if size is None:
            via = buffers.caller_size(ctx, text(dest), call, defines)
            if via is not None and int(width) > via.value - 1:
                yield ctx.finding(
                    spec, call,
                    severity=Severity.HIGH,
                    message=f"`{name}` may store {int(width) + 1} bytes ({width} characters and `\\0`) through "
                            f"`{text(dest)}`, but {via.describe()}.",
                    suggestion=f"Use a width of at most {via.value - 1}: `%{via.value - 1}"
                               f"{'s' if conversion == 's' else conversion}`, or pass the buffer's size to "
                               "the function.",
                    confidence=0.9,
                    evidence=_evidence(call),
                )
            continue
        if size.value is None or int(width) <= size.value - 1:
            continue
        yield ctx.finding(
            spec, call,
            severity=Severity.HIGH,
            message=f"`{name}` may store {int(width) + 1} bytes ({width} characters and `\\0`) in "
                    f"`{text(dest)}[{size.text}]`, which holds {size.value}.",
            suggestion=f"Use a width of at most {size.value - 1}: `%{size.value - 1}"
                       f"{'s' if conversion == 's' else conversion}`.",
            confidence=0.95,
            evidence=_evidence(call),
        )


def _sized_call(ctx, spec, call: Node, name: str, defines: dict[str, int]):
    buf_index, size_index = buffers.SIZED_CALLS[name]
    args = syntax.arguments(call)
    if len(args) <= size_index or args[buf_index].type != "identifier":
        return
    buf, size_arg = text(args[buf_index]), args[size_index]
    declared = buffers.array_size(ctx, buf, call, defines)
    sizeof = buffers.SIZEOF_NAME.fullmatch(text(size_arg).strip()) if size_arg.type == "sizeof_expression" else None
    if sizeof is not None:
        target = sizeof.group(1)
        if target == buf and declared is None and buf in _pointer_names(buffers.enclosing_function(call)):
            yield ctx.finding(
                spec, call,
                severity=Severity.MEDIUM,
                message=f"`{text(size_arg)}` is the size of the pointer `{buf}` (usually 8 bytes), not of the "
                        "buffer it points to.",
                suggestion=f"Pass the buffer's real size to `{name}` (for example as a parameter next to `{buf}`).",
                confidence=0.85,
                evidence=_evidence(call),
            )
            return
        other = buffers.array_size(ctx, target, call, defines) if target != buf else None
        if other is not None and declared is not None and other.value is not None and declared.value is not None \
                and other.value > declared.value:
            yield _too_large(ctx, spec, call, name, f"`{text(size_arg)}` ({other.value})", buf, declared)
        return
    limit = buffers.const_value(size_arg, defines)
    if declared is None and limit is not None:
        via = buffers.caller_size(ctx, buf, call, defines)
        if via is not None and limit > via.value:
            yield ctx.finding(
                spec, call,
                severity=Severity.HIGH,
                message=f"`{name}` is told `{buf}` holds {limit} bytes, but {via.describe()}.",
                suggestion=f"Pass the buffer's real size to the function (`sizeof` of the array at the call), "
                           f"or use at most {via.value} here.",
                confidence=0.9,
                evidence=_evidence(call),
            )
        return
    if declared is not None and declared.value is not None and limit is not None and limit > declared.value:
        yield _too_large(ctx, spec, call, name, f"`{text(size_arg)}`" + (f" ({limit})" if text(size_arg).strip()
                                                                        != str(limit) else ""), buf, declared)


def _too_large(ctx, spec, call: Node, name: str, size: str, buf: str, declared: buffers.ArraySize):
    return ctx.finding(
        spec, call,
        severity=Severity.HIGH,
        message=f"`{name}` is told the buffer holds {size} bytes, but `{buf}[{declared.text}]` holds "
                f"{declared.value}.",
        suggestion=f"Pass `sizeof {buf}` so the limit always matches the buffer.",
        confidence=0.95,
        evidence=_evidence(call),
    )


@implements("CS030", *C_FAMILY)
def unchecked_result(ctx: TreeRuleContext, spec: RuleSpec):
    for call, name in buffers.named_calls(ctx):
        if name not in buffers.ALLOCATORS:
            continue
        target, holder = buffers.assigned_name(call)
        if target is None:
            continue
        if name == "realloc" and holder is not None and any(text(a) == target for a in syntax.arguments(call)):
            yield ctx.finding(
                spec, call,
                severity=Severity.MEDIUM,
                message=f"`{target} = realloc({target}, ...)`: if `realloc` fails, `{target}` becomes NULL and the "
                        "old block can no longer be freed.",
                suggestion=f"Assign to a temporary, check it, then `{target} = tmp;`.",
                confidence=0.9,
                evidence=_evidence(holder),
            )
            continue
        if holder is not None and buffers.is_test(holder):
            continue
        func = buffers.enclosing_function(call)
        if func is None:
            continue
        first_use = next((n for n in syntax.walk(func) if n.type == "identifier" and text(n) == target
                          and n.start_byte >= call.end_byte), None)
        if first_use is None or buffers.is_test(first_use):
            continue
        how = _dereference(first_use)
        if how is None:
            continue  # returned, stored or passed on: the check may happen elsewhere
        what = "a missing file" if "open" in name or name == "tmpfile" else "an allocation failure"
        yield ctx.finding(
            spec, call,
            severity=Severity.MEDIUM,
            message=f"`{target}` from `{name}` is used on line {line_of(first_use)} ({how}) without a NULL check, "
                    f"so {what} crashes the program.",
            suggestion=f"Test it first: `if ({target} == NULL) {{ /* report and stop */ }}`.",
            confidence=0.75,
            evidence=_evidence(call),
        )


def _dereference(use: Node) -> str | None:
    """How the first use of a pointer dereferences it, or None when it does not (visibly)."""
    outer = buffers.unparen(use)
    parent = outer.parent
    if parent is None:
        return None
    if parent.type == "subscript_expression" and parent.child_by_field_name("argument") == outer:
        return f"`{_evidence(parent)}`"
    if parent.type == "field_expression" and parent.child_by_field_name("argument") == outer:
        return f"`{_evidence(parent)}`"
    if parent.type == "pointer_expression" and buffers.operator_of(parent) == "*":
        return f"`{_evidence(parent)}`"
    if parent.type == "argument_list" and parent.parent is not None and parent.parent.type == "call_expression":
        callee = syntax.call_name(parent.parent)
        callee = callee.removeprefix("std::") if callee else None
        if callee in _DEREFERENCING_CALLS:
            return f"passed to `{callee}`"
    return None
