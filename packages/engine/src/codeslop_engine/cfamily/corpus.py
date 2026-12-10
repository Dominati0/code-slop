"""C and C++ implementations of the rules taught by the slop corpus (tests/fixtures/slop-corpus)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..models import Dimension, Severity
from ..rules.base import RuleSpec, define, implements
from ..treesitter.nodes import Node, line_of, text, walk
from . import syntax
from .slop import PURE_LIBRARY

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

C_FAMILY = ("c", "cpp")


def _body_statements(block: Node | None) -> list[Node]:
    if block is None:
        return []
    return [c for c in block.named_children if c.type != "comment"]


def _catch_name(clause: Node) -> str | None:
    params = clause.child_by_field_name("parameters")
    if params is None:
        return None
    for decl in params.named_children:
        for n in [decl, *walk(decl)]:
            if n.type == "identifier" and n.parent is not None and n.parent.type in {
                    "reference_declarator", "parameter_declaration", "pointer_declarator"}:
                return text(n)
    return None


def _rethrow(clause: Node) -> str | None:
    """'bare' for `throw;`, 'copy' for `throw e;` (e being the caught object), else None."""
    stmts = _body_statements(clause.child_by_field_name("body"))
    if len(stmts) != 1 or stmts[0].type != "throw_statement":
        return None
    thrown = [c for c in stmts[0].named_children if c.type != "comment"]
    if not thrown:
        return "bare"
    name = _catch_name(clause)
    if len(thrown) == 1 and thrown[0].type == "identifier" and name is not None and text(thrown[0]) == name:
        return "copy"
    return None


@implements("CS032", "cpp")
def useless_catch(ctx: TreeRuleContext, spec: RuleSpec):
    for node in walk(ctx.root):
        if node.type != "try_statement":
            continue
        clauses = [c for c in node.named_children if c.type == "catch_clause"]
        kinds = [_rethrow(c) for c in clauses]
        if not clauses or None in kinds:
            continue
        suggestion = "Remove the `try`/`catch` and let the exception propagate; catch only where you can handle it."
        if "copy" in kinds:
            suggestion += (" `throw e;` is worse than useless: it throws a copy of the static type of `e`, so an "
                           "exception caught as `std::exception&` loses its real type (slicing). Use `throw;` when "
                           "a rethrow is really needed.")
        yield ctx.finding(spec, clauses[0], severity=Severity.MEDIUM if "copy" in kinds else Severity.LOW,
                          message=f"The `try` on line {line_of(node)} only rethrows what it catches.",
                          suggestion=suggestion, confidence=0.9, evidence=ctx.snippet(clauses[0], 2))


# --------------------------------------------------------------------------------------------- CS033

_LENGTH_FUNCTIONS = {"strlen", "wcslen", "std::strlen", "std::wcslen", "::strlen"}
#: Library functions that only read their string arguments (on top of slop.PURE_LIBRARY).
_READ_ONLY = {"printf", "fprintf", "puts", "fputs", "putchar", "putc", "fputc", "fwrite", "snprintf", "sprintf",
              "strcmp", "strncmp", "strcasecmp", "strncasecmp", "atoi", "atol", "atof", "strtol", "strtoul",
              "strtod", "isalpha", "isdigit", "isalnum", "isspace", "isupper", "islower", "ispunct", "isxdigit",
              "toupper", "tolower", "memcmp", "strchr", "strrchr", "strstr", "strspn", "strcspn", "strlen", "wcslen"}

define("CS033", "strlen-in-loop-condition", Dimension.EFFICIENCY,
       "`strlen(s)` in a loop condition, re-walking the whole string on every iteration, when the loop does not "
       "change `s`'s length.",
       rationale=("A loop condition runs once per iteration and strlen walks the string to its end each time, so "
                  "a loop over the string is O(n²) in its length. Compilers hoist the call only when the loop "
                  "writes no memory and calls nothing opaque: a loop that uppercases a 100,000-character string "
                  "this way took 71 ms instead of 0.06 ms with GCC 13 -O2 (Clang 18 alike)."))


def _strip(node: Node) -> Node:
    while node.type in {"parenthesized_expression", "cast_expression"}:
        inner = node.child_by_field_name("value") if node.type == "cast_expression" else node.named_children[0]
        if inner is None:
            break
        node = inner
    return node


def _length_calls(condition: Node) -> list[tuple[Node, str]]:
    found = []
    for n in [condition, *walk(condition)]:
        if n.type != "call_expression" or syntax.call_name(n) not in _LENGTH_FUNCTIONS:
            continue
        args = syntax.arguments(n)
        if len(args) == 1 and _strip(args[0]).type in {"identifier", "field_expression"}:
            found.append((n, " ".join(text(_strip(args[0])).split())))
    return found


def _may_point_into(node: Node, key: str) -> bool:
    """An argument that may be a pointer into `key`'s characters: `key`, `key + i`, `&key[i]`, `key->f`."""
    shown = " ".join(text(_strip(node)).split())
    if shown.startswith("&"):
        return True
    return shown == key or shown.startswith((key + "->", key + ".", key + " +", key + "+", key + " -", key + "-"))


def _is_zero(node: Node | None) -> bool:
    return node is not None and text(_strip(node)).strip() in {"0", "'\\0'", "NULL", "L'\\0'", "u8'\\0'"}


def _points_to_const(loop: Node, key: str) -> bool:
    """`key` is a parameter or local declared as a pointer to const characters (`const char *s`)."""
    scope = loop.parent
    while scope is not None and scope.type != "function_definition":
        scope = scope.parent
    if scope is None or not key.isidentifier():
        return False
    for n in walk(scope):
        if n.type not in {"parameter_declaration", "declaration"}:
            continue
        for d in walk(n):
            if d.type == "identifier" and text(d) == key and d.parent is not None and d.parent.type in {
                    "pointer_declarator", "init_declarator"}:
                head = text(n)[: d.start_byte - n.start_byte]
                return "const" in head.split("*")[0]
    return False


def _loop_effect(loop: Node, key: str) -> str | None:
    """None if the loop may change the length of `key`; 'reads' if the loop only reads memory and calls the
    C library's pure functions (an optimizing compiler can then hoist the call); 'opaque' if it also calls
    functions the compiler cannot see into; 'writes' if it stores non-zero characters (into the string or
    through a pointer that may alias it). In the last two cases the compiler must call strlen every time."""
    effect = "reads"
    base = key.split("->")[0].split(".")[0]
    const = _points_to_const(loop, key)
    for n in walk(loop):
        if n.type == "assignment_expression":
            left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
            if left is None:
                return None
            target = " ".join(text(_strip(left)).split())
            if target in {key, base} or key.startswith(target + "->") or key.startswith(target + "."):
                return None  # the string (or the object holding it) is replaced
            if left.type in {"subscript_expression", "pointer_expression"}:
                if _is_zero(right):
                    return None  # may truncate the string
                effect = "writes"  # into the string, or through another pointer that may alias it
        elif n.type == "update_expression":
            arg = n.child_by_field_name("argument")
            if arg is not None and " ".join(text(_strip(arg)).split()) in {key, base}:
                return None
        elif n.type == "call_expression":
            name = syntax.call_name(n)
            bare = name.split("::")[-1] if name else None
            if bare in PURE_LIBRARY:
                continue
            if bare in _READ_ONLY or const:  # a pointer to const characters cannot be written through
                if effect == "reads":
                    effect = "opaque"
                continue
            if any(_may_point_into(a, key) or _may_point_into(a, base) for a in syntax.arguments(n)):
                return None  # passed to a function that may write it
            if "->" in key or "." in key:
                return None  # any call may change a field reachable from elsewhere
            if effect == "reads":
                effect = "opaque"
    return effect


@implements("CS033", *C_FAMILY)
def strlen_in_loop_condition(ctx: TreeRuleContext, spec: RuleSpec):
    for loop in walk(ctx.root):
        if loop.type not in {"for_statement", "while_statement", "do_statement"}:
            continue
        condition = loop.child_by_field_name("condition")
        if condition is None:
            continue
        for call, key in _length_calls(condition):
            effect = _loop_effect(loop, key)
            if effect is None:
                continue
            shown = " ".join(text(call).split())
            if effect == "reads":
                why = ("Optimizing compilers usually hoist it here, because the loop writes no memory, but "
                       "unoptimized builds pay O(n²).")
            elif effect == "writes":
                why = ("The loop writes characters, so the compiler cannot hoist it: this is O(n²) in optimized "
                       "builds too.")
            else:
                why = ("The loop calls functions the compiler cannot see into, so it cannot hoist it: this is O(n²) "
                       "in optimized builds too.")
            yield ctx.finding(
                spec, call, severity=Severity.LOW if effect == "reads" else Severity.MEDIUM,
                message=(f"`{shown}` is evaluated on every iteration of the loop on line {line_of(loop)} and walks "
                         f"the whole string each time. {why}"),
                suggestion=(f"Compute the length once before the loop (`size_t len = {shown};`), or loop until the "
                            f"terminator: `for (size_t i = 0; {key}[i] != '\\0'; i++)`."),
                confidence=0.6 if effect == "reads" else 0.9,
                evidence=" ".join(text(condition).split()))
