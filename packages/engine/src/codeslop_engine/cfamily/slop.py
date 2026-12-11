"""C and C++ rules for code that does nothing or does it the long way: assignments of the value a variable
already holds, temporaries that only relay a value, loops without an effect, unused includes and definitions,
buffers that only relay a string, and unbounded string writes.

These rules are defined here because their premise is specific to C and C++ (headers, the preprocessor,
value semantics of scalars, fixed-size buffers). Like the other C/C++ rules they read one file without the
preprocessor and stay silent where a macro, a pointer or another file could change the answer.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from itertools import pairwise
from pathlib import PurePath
from typing import TYPE_CHECKING

from ..models import Dimension, Severity
from ..rules.base import RuleSpec, define, implements
from ..treesitter import loops
from . import buffers, headers, syntax
from .complexity import LOOP_SYNTAX
from .patterns import address_taken
from .syntax import Node, line_of, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

C_FAMILY = ("c", "cpp")
HEADER_SUFFIXES = {".h", ".hh", ".hpp", ".hxx", ".h++", ".ipp", ".inc"}
_LITERALS = {"number_literal", "char_literal", "true", "false", "null", "nullptr"}
_IDENT = re.compile(r"[A-Za-z_]\w*")

define("CS022", "redundant-assignment", Dimension.REDUNDANCY,
       "A variable is assigned the constant it already holds on every path to that assignment.",
       rationale=("An assignment that cannot change anything (`is_valid = 0;` in an `else` when `is_valid` was "
                  "initialised to 0) makes the reader trace every branch to learn that it is a no-op."))
define("CS023", "redundant-temporary", Dimension.REDUNDANCY,
       "A local only relays a value: a copy of a variable that never changes, or a value assigned and returned "
       "on the next line.",
       rationale="Every extra name is one more thing to track; a temporary that only relays a value adds a name "
                 "and a line without adding meaning.")
define("CS024", "loop-without-effect", Dimension.REDUNDANCY,
       "A loop whose only writes are to variables nobody reads afterwards, and that calls nothing with side "
       "effects.",
       rationale="A loop that computes a value nobody reads is dead code that still costs run time and "
                 "reading time.")
define("CS025", "unused-include", Dimension.REDUNDANCY,
       "A standard C header is included but nothing it declares is used in the file.",
       rationale="Unused includes slow compilation, suggest dependencies that do not exist and hide which "
                 "headers a file really needs.")
define("CS026", "unused-definition", Dimension.REDUNDANCY,
       "A macro, type or function defined in a source file is never used in it.",
       rationale="Definitions nobody uses are dead code: they cost reading time and suggest features or "
                 "configuration that do not exist.")
define("CS027", "intermediate-buffer", Dimension.SIMPLICITY,
       "A local buffer is written once and then only copied into another buffer.",
       rationale="Formatting into a temporary buffer and copying it out doubles the work and the overflow risk; "
                 "writing to the destination directly says the same thing once.")
define("CS028", "unbounded-string-write", Dimension.RELIABILITY,
       "`gets`, `sprintf` / `vsprintf`, `strcpy` / `strcat` from a non-literal source, or a `scanf`-family `%s` / "
       "`%[` without a width: none of them can limit the write to the destination's size.",
       rationale=("These functions write until the source ends, whatever the destination's size, so a long input "
                  "overflows the buffer (CERT STR31-C). Bounded versions take the size."))


# --------------------------------------------------------------------------------------------- helpers

@dataclass(frozen=True)
class Local:
    name: str
    type_text: str
    node: Node  # the declaration or parameter
    is_param: bool


def _is_header(ctx: TreeRuleContext) -> bool:
    return bool(ctx.filename) and PurePath(ctx.filename).suffix.lower() in HEADER_SUFFIXES


def _scalars(func: Node) -> dict[str, Local]:
    """Parameters and locals of ``func`` declared as plain scalars (`double x`, `int n = 0`): no pointer, array
    or reference declarator, no `static` / `extern` / `volatile`, and never the operand of `&`."""
    out: dict[str, Local] = {}
    candidates = [(p, True) for p in syntax.parameters(func)]
    candidates += [(n, False) for n in syntax.walk_scope(func) if n.type == "declaration"]
    for node, is_param in candidates:
        type_node = node.child_by_field_name("type")
        if type_node is None or type_node.type not in syntax.PRIMITIVE_TYPES:
            continue
        if any(c.type in {"storage_class_specifier", "type_qualifier"} and text(c) in {"static", "extern",
                                                                                        "volatile", "thread_local"}
               for c in node.children):
            continue
        declarators = node.children_by_field_name("declarator")
        for decl in declarators:
            name = decl.child_by_field_name("declarator") if decl.type == "init_declarator" else decl
            if name is None or name.type != "identifier":
                continue
            key = text(name)
            if key in out:  # shadowed or redeclared: the names are ambiguous
                out[key] = Local(key, "?", node, is_param)
                continue
            out[key] = Local(key, " ".join(text(type_node).split()), node, is_param)
    return {k: v for k, v in out.items() if v.type_text != "?" and not address_taken(func, k)}


def _write_target(node: Node) -> Node | None:
    if node.type == "assignment_expression":
        return node.child_by_field_name("left")
    if node.type == "update_expression":
        return node.child_by_field_name("argument")
    return None


def _writes(node: Node) -> list[Node]:
    """Assignment and increment nodes anywhere under ``node`` (inclusive)."""
    return [n for n in [node, *syntax.walk(node)] if _write_target(n) is not None]


def _written_names(node: Node) -> set[str]:
    out = set()
    for w in _writes(node):
        target = _write_target(w)
        if target is not None and target.type == "identifier":
            out.add(text(target))
    return out


def _unparenthesized(node: Node | None) -> Node | None:
    while node is not None and node.type == "parenthesized_expression" and node.named_children:
        node = node.named_children[0]
    return node


def _plain_function(func: Node, ctx: TreeRuleContext) -> bool:
    """A function the flow rules can follow: readable, no `goto`, no inline assembly, and in C++ no lambdas
    (which may capture locals by reference)."""
    if func.type != "function_definition" or func.has_error or syntax.body_of(func) is None:
        return False
    for node in syntax.walk(func):
        if node.type in {"goto_statement", "labeled_statement", "gnu_asm_expression", "asm_statement"}:
            return False
        if node.type == "lambda_expression":
            return False
    return True


def _cpp_reference_args(func: Node, names: set[str]) -> set[str]:
    """In C++, a variable passed by name to a call may bind to a `T&` parameter and be changed by it."""
    out = set()
    for node in syntax.walk(func):
        if node.type == "call_expression":
            for arg in syntax.arguments(node):
                if arg.type == "identifier" and text(arg) in names:
                    out.add(text(arg))
        elif node.type == "reference_declarator":
            parent = node.parent
            value = parent.child_by_field_name("value") if parent is not None else None
            if value is not None:
                out |= {text(n) for n in [value, *syntax.walk(value)] if n.type == "identifier"}
    return out


def _tracked(func: Node, ctx: TreeRuleContext) -> dict[str, Local]:
    scalars = _scalars(func)
    if ctx.language == "cpp":
        for name in _cpp_reference_args(func, set(scalars)):
            scalars.pop(name, None)
    return scalars


def _code_tokens(root: Node, source: str) -> list[str]:
    """Identifiers in the file outside comments, string and character literals and `#include` lines."""
    data = source.encode("utf-8")
    skip = sorted((n.start_byte, n.end_byte) for n in syntax.walk(root)
                  if n.type in {"comment", "string_literal", "char_literal", "raw_string_literal",
                                "concatenated_string", "system_lib_string", "preproc_include"})
    parts, pos = [], 0
    for start, end in skip:
        if start >= pos:
            parts.append(data[pos:start])
            pos = end
        elif end > pos:
            pos = end
    parts.append(data[pos:])
    return _IDENT.findall(b" ".join(parts).decode("utf-8", "replace"))


# --------------------------------------------------------------------------------------------- CS022

class _ConstantFlow:
    """Forward constant propagation over structured statements for the tracked scalars of one function.

    The state maps a variable to the literal it provably holds. Branches are joined by intersection; a loop
    or `switch` forgets every variable it writes before its body is followed, so facts inside a loop hold on
    every iteration. Anything the walk does not understand forgets what it writes.
    """

    def __init__(self, tracked: set[str]):
        self.tracked = tracked
        self.redundant: dict[str, list[tuple[Node, str]]] = {}

    def forget(self, state: dict[str, str], node: Node | None) -> dict[str, str]:
        if node is None:
            return state
        written = _written_names(node)
        return {k: v for k, v in state.items() if k not in written}

    def run(self, stmt: Node | None, state: dict[str, str]) -> dict[str, str]:
        if stmt is None:
            return state
        kind = stmt.type
        if kind == "compound_statement":
            for child in syntax.statements(stmt):
                state = self.run(child, state)
            return state
        if kind == "declaration":
            state = self.forget(state, stmt)
            for decl in stmt.children_by_field_name("declarator"):
                name = syntax.declared_name(decl)
                if name is None or text(name) not in self.tracked:
                    continue
                value = _unparenthesized(decl.child_by_field_name("value")) if decl.type == "init_declarator" \
                    else None
                state = {k: v for k, v in state.items() if k != text(name)}
                if value is not None and value.type in _LITERALS:
                    state[text(name)] = text(value)
            return state
        if kind == "expression_statement":
            expr = next((c for c in stmt.named_children if c.type != "comment"), None)
            if expr is not None and expr.type == "assignment_expression" and syntax.operator(expr) == "=":
                left = expr.child_by_field_name("left")
                right = _unparenthesized(expr.child_by_field_name("right"))
                if left is not None and left.type == "identifier" and text(left) in self.tracked \
                        and right is not None and right.type in _LITERALS:
                    name, value = text(left), text(right)
                    if state.get(name) == value:
                        self.redundant.setdefault(name, []).append((stmt, value))
                    return {**{k: v for k, v in state.items() if k != name}, name: value}
            return self.forget(state, stmt)
        if kind == "if_statement":
            state = self.forget(state, stmt.child_by_field_name("condition"))
            then = self.run(stmt.child_by_field_name("consequence"), dict(state))
            alternative = stmt.child_by_field_name("alternative")
            branch = next((c for c in alternative.named_children if c.type != "comment"), None) \
                if alternative is not None else None
            other = self.run(branch, dict(state)) if branch is not None else state
            return {k: v for k, v in then.items() if other.get(k) == v}
        if kind in syntax.LOOP_TYPES:
            state = self.forget(state, stmt)
            self.run(stmt.child_by_field_name("body"), dict(state))
            return state
        return self.forget(state, stmt)


@implements("CS022", *C_FAMILY)
def redundant_assignment(ctx: TreeRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        if not _plain_function(info.node, ctx):
            continue
        tracked = {name for name, local in _tracked(info.node, ctx).items() if not local.is_param}
        if not tracked:
            continue
        flow = _ConstantFlow(tracked)
        flow.run(syntax.body_of(info.node), {})
        for name, hits in flow.redundant.items():
            lines = ", ".join(str(line_of(stmt)) for stmt, _ in hits)
            value = hits[0][1]
            yield ctx.finding(
                spec, hits[0][0],
                severity=Severity.LOW,
                message=f"`{name} = {value};` on line(s) {lines}: `{name}` already holds {value} there on every "
                        "path.",
                suggestion=f"Delete the assignment(s); `{name}` keeps {value} without them. If a branch is left "
                           "empty, drop the `else` too.",
                confidence=0.95,
                evidence="\n".join(f"line {line_of(stmt)}: {' '.join(text(stmt).split())}" for stmt, _ in hits),
                symbol=info.qualified_name,
            )


# --------------------------------------------------------------------------------------------- CS023

def _return_type(func: Node) -> str | None:
    declarator = func.child_by_field_name("declarator")
    type_node = func.child_by_field_name("type")
    if declarator is None or type_node is None or declarator.type != "function_declarator":
        return None  # a pointer or reference return type
    return " ".join(text(type_node).split())


def _returns_name(stmt: Node, name: str) -> bool:
    if stmt.type != "return_statement":
        return False
    value = _unparenthesized(next((c for c in stmt.named_children if c.type != "comment"), None))
    return value is not None and value.type == "identifier" and text(value) == name


def _relayed_return(stmt: Node, tracked: dict[str, Local]) -> tuple[str, Node] | None:
    """(name, value) for `name = value;` or `T name = value;` whose name is a tracked scalar."""
    if stmt.type == "expression_statement":
        expr = next((c for c in stmt.named_children if c.type != "comment"), None)
        if expr is None or expr.type != "assignment_expression" or syntax.operator(expr) != "=":
            return None
        left, right = expr.child_by_field_name("left"), expr.child_by_field_name("right")
        if left is not None and left.type == "identifier" and text(left) in tracked and right is not None:
            return text(left), right
    elif stmt.type == "declaration":
        declarators = stmt.children_by_field_name("declarator")
        if len(declarators) == 1 and declarators[0].type == "init_declarator":
            name = declarators[0].child_by_field_name("declarator")
            value = declarators[0].child_by_field_name("value")
            if name is not None and text(name) in tracked and value is not None \
                    and value.type != "initializer_list":
                return text(name), value
    return None


@implements("CS023", *C_FAMILY)
def redundant_temporary(ctx: TreeRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        func = info.node
        if not _plain_function(func, ctx):
            continue
        tracked = _tracked(func, ctx)
        writes = [(w, _write_target(w)) for w in _writes(func)]
        written_at: dict[str, list[int]] = {}
        for w, target in writes:
            if target is not None and target.type == "identifier":
                written_at.setdefault(text(target), []).append(w.start_byte)

        # A copy of a variable when neither of them changes afterwards.
        for node in syntax.walk_scope(func):
            if node.type != "declaration":
                continue
            relay = _relayed_return(node, tracked)
            if relay is None:
                continue
            name, value = relay
            source = _unparenthesized(value)
            if source is None or source.type != "identifier" or text(source) not in tracked:
                continue
            original = text(source)
            if tracked[name].is_param or tracked[name].type_text != tracked[original].type_text:
                continue  # a different type converts the value: the copy may be the point
            if written_at.get(name) or any(at > node.end_byte for at in written_at.get(original, [])):
                continue
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"`{name}` is a copy of `{original}`, and neither changes afterwards.",
                suggestion=f"Use `{original}` directly and drop `{name}`.",
                confidence=0.85,
                evidence=ctx.snippet(node, 1),
                symbol=info.qualified_name,
            )

        # A value stored in a local only to be returned by the next statement.
        return_type = _return_type(func)
        if return_type is None:
            continue
        blocks = {b.id: b for b in [syntax.body_of(func), *syntax.walk_scope(func)] if b.type == "compound_statement"}
        for block in blocks.values():
            stmts = syntax.statements(block)
            for stmt, following in pairwise(stmts):
                relay = _relayed_return(stmt, tracked)
                if relay is None or not _returns_name(following, relay[0]):
                    continue
                name, value = relay
                if tracked[name].is_param or tracked[name].type_text != return_type:
                    continue
                shown = " ".join(text(value).split())
                yield ctx.finding(
                    spec, stmt,
                    severity=Severity.LOW,
                    message=f"`{name}` is set on line {line_of(stmt)} only to be returned on the next line.",
                    suggestion=f"Return the value directly: `return {shown};`.",
                    confidence=0.8,
                    evidence=f"{' '.join(text(stmt).split())}\n{' '.join(text(following).split())}",
                    symbol=info.qualified_name,
                )


# --------------------------------------------------------------------------------------------- CS024

#: C library functions without side effects (they read their arguments and return a value).
PURE_LIBRARY = frozenset({
    "abs", "labs", "llabs", "fabs", "fabsf", "fabsl", "sqrt", "sqrtf", "cbrt", "pow", "powf", "exp", "exp2", "log",
    "log2", "log10", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh", "floor",
    "ceil", "round", "trunc", "fmod", "fmin", "fmax", "hypot", "isnan", "isinf", "isfinite", "signbit",
    "strlen", "strnlen", "strcmp", "strncmp", "strchr", "strrchr", "strstr", "strspn", "strcspn", "strpbrk",
    "memcmp", "memchr", "isalpha", "isdigit", "isalnum", "isspace", "isupper", "islower", "ispunct", "isxdigit",
    "isprint", "iscntrl", "isgraph", "toupper", "tolower",
})


def _calls(node: Node) -> list[Node]:
    return [n for n in [node, *syntax.walk(node)] if n.type == "call_expression"]


def pure_functions(root: Node) -> set[str]:
    """Names of file-level C functions that only read their arguments and write their own locals: no writes
    through pointers or to globals, no `static` locals, and calls only to the library's pure functions or to
    other pure functions of the file. Overloaded names (C++) are left out."""
    defs: dict[str, Node] = {}
    seen: Counter[str] = Counter()
    for node in root.named_children:
        if node.type == "function_definition" and syntax.body_of(node) is not None and not node.has_error:
            name, scope = syntax.function_name(node)
            if name and not scope:
                defs[name] = node
                seen[name] += 1
    candidates = {name for name, count in seen.items() if count == 1}
    candidates = {name for name in candidates if _locally_writing(defs[name])}
    changed = True
    while changed:
        changed = False
        for name in sorted(candidates):
            for call in _calls(defs[name]):
                callee = syntax.call_name(call)
                if callee is None or (callee not in PURE_LIBRARY and callee not in candidates):
                    candidates.discard(name)
                    changed = True
                    break
    return candidates


def _locally_writing(func: Node) -> bool:
    own = {text(n) for n in syntax.walk_scope(func) if n.type == "identifier"
           and n.parent is not None and n.parent.type in {"init_declarator", "declaration"}}
    own |= {name for p in syntax.parameters(func) if (name := syntax.parameter_name(p))}
    body = syntax.body_of(func)
    for node in syntax.walk(body) if body is not None else []:
        if node.type == "storage_class_specifier" and text(node) == "static":
            return False
        if node.type in {"gnu_asm_expression", "asm_statement", "lambda_expression"}:
            return False
        target = _write_target(node)
        if target is not None and (target.type != "identifier" or text(target) not in own):
            return False
    return True


def _counted_for(loop: Node) -> bool:
    init = loop.child_by_field_name("initializer")
    update = loop.child_by_field_name("update")
    if init is None or update is None:
        return False
    index, _ = loops.loop_start(init, LOOP_SYNTAX)
    if index is None or loops.step_direction(update, index, LOOP_SYNTAX) is None:
        return False
    return not loops.assigns(loop.child_by_field_name("body"), index, LOOP_SYNTAX)


def _overwrites(stmt: Node, name: str) -> bool:
    """True when ``stmt`` starts by assigning ``name`` a value computed without it."""
    if stmt.type == "for_statement":
        target = stmt.child_by_field_name("initializer")
    elif stmt.type == "expression_statement":
        target = next((c for c in stmt.named_children if c.type != "comment"), None)
    else:
        return False
    if target is None or target.type != "assignment_expression" or syntax.operator(target) != "=":
        return False
    left, right = target.child_by_field_name("left"), target.child_by_field_name("right")
    return left is not None and text(left) == name and right is not None \
        and not any(n.type == "identifier" and text(n) == name for n in [right, *syntax.walk(right)])


def _dead_after(loop: Node, name: str, func: Node, siblings: list[Node]) -> bool:
    """No read of ``name`` can see a value the loop wrote."""
    after = siblings[siblings.index(loop) + 1:]
    for stmt in after:
        mentions = [n for n in [stmt, *syntax.walk(stmt)] if n.type == "identifier" and text(n) == name]
        if not mentions:
            continue
        return _overwrites(stmt, name)
    return True


def _no_effect_loop(loop: Node, func: Node, tracked: dict[str, Local], pure: set[str],
                    siblings: list[Node]) -> list[str] | None:
    """The variables a loop writes, when nothing it does is observable afterwards; else None."""
    for node in [loop, *syntax.walk(loop)]:
        if node.type in {"return_statement", "goto_statement", "switch_statement", "while_statement",
                         "do_statement", "for_range_loop", "throw_statement", "co_return_statement"}:
            return None
        if node.type == "for_statement" and not _counted_for(node):
            return None
        if node.type == "call_expression":
            callee = syntax.call_name(node)
            if callee is None or (callee not in pure and callee not in PURE_LIBRARY):
                return None
    inner = {text(n) for n in syntax.walk(loop) if n.type == "identifier"
             and n.parent is not None and n.parent.type in {"init_declarator", "declaration"}}
    written: list[str] = []
    for w in _writes(loop):
        target = _write_target(w)
        if target is None or target.type != "identifier":
            return None  # writes through a pointer, a field or an array element
        name = text(target)
        if name in inner:
            continue
        if name not in tracked or tracked[name].is_param or not _dead_after(loop, name, func, siblings):
            return None
        if name not in written:
            written.append(name)
    return written


@implements("CS024", *C_FAMILY)
def loop_without_effect(ctx: TreeRuleContext, spec: RuleSpec):
    pure = pure_functions(ctx.root) if ctx.language == "c" else set()
    for info in ctx.functions:
        func = info.node
        if not _plain_function(func, ctx):
            continue
        body = syntax.body_of(func)
        tracked = _tracked(func, ctx)
        siblings = syntax.statements(body)
        for loop in siblings:
            if loop.type != "for_statement":
                continue
            written = _no_effect_loop(loop, func, tracked, pure, siblings)
            if written is None:
                continue
            counters = {loops.loop_start(f.child_by_field_name("initializer"), LOOP_SYNTAX)[0]
                        for f in [loop, *syntax.walk(loop)] if f.type == "for_statement"}
            values = [w for w in written if w not in counters]
            what = (f"only writes {', '.join(f'`{v}`' for v in values)}, which nothing reads afterwards, and its "
                    "own counters" if values else "only updates its own counters")
            yield ctx.finding(
                spec, loop,
                severity=Severity.MEDIUM,
                message=f"The loop on lines {line_of(loop)}–{syntax.end_line_of(loop)} has no effect: it {what}, "
                        "and calls nothing with side effects.",
                suggestion="Delete the loop (and the variables only it writes), or use the value it computes if "
                           "that was the intent.",
                confidence=0.85,
                evidence=f"line {line_of(loop)}: {loops.header_text(loop)}",
                symbol=info.qualified_name,
            )


# --------------------------------------------------------------------------------------------- CS025

@implements("CS025", "c")
def unused_include(ctx: TreeRuleContext, spec: RuleSpec):
    if _is_header(ctx):
        return
    includes: list[tuple[str, Node]] = []
    local_seen_after: dict[int, bool] = {}
    nodes = [n for n in syntax.walk(ctx.root) if n.type == "preproc_include"]
    for index, node in enumerate(nodes):
        path = node.child_by_field_name("path")
        if path is None:
            continue
        local_seen_after[node.id] = any(
            p.child_by_field_name("path") is not None and p.child_by_field_name("path").type == "string_literal"
            for p in nodes[index + 1:])
        if path.type == "system_lib_string":
            includes.append((text(path).strip("<>").strip(), node))
    known = [(name, node) for name, node in includes if name in headers.SYMBOLS]
    if not known:
        return
    used = set(_code_tokens(ctx.root, ctx.source))
    provided = {name: headers.SYMBOLS[name] for name, _ in known}
    needed = set()
    for name, _ in known:
        others = set().union(*(provided[o] for o in provided if o != name))
        if (used & provided[name]) - others:
            needed.add(name)
    for name, node in known:
        if name in needed or local_seen_after[node.id]:
            continue  # a later local header may rely on this one
        shared = sorted(used & provided[name])
        if not shared:
            message = f"`#include <{name}>` is unused: nothing it declares appears in this file."
            confidence = 0.85
        else:
            if any(headers.CANONICAL.get(s) == name for s in shared):
                continue  # it is where those names belong ("include what you use")
            covering = sorted(o for o in needed if set(shared) <= provided[o])
            if not covering:
                continue  # each of its names might be the reason it is included
            names = ", ".join(f"`{s}`" for s in shared[:3])
            message = (f"`#include <{name}>` is not needed: the only names from it used here ({names}) also "
                       f"come from <{covering[0]}>.")
            confidence = 0.7
        yield ctx.finding(
            spec, node,
            severity=Severity.LOW,
            message=message,
            suggestion=f"Remove `#include <{name}>`.",
            confidence=confidence,
            evidence=text(node).strip(),
        )


# --------------------------------------------------------------------------------------------- CS026

_ATTRIBUTES = {"attribute_specifier", "attribute_declaration", "ms_declspec_modifier"}


def _has_attribute(node: Node) -> bool:
    """`__attribute__((constructor))`, `[[gnu::used]]` and the like may make the compiler or linker call it."""
    return any(n.type in _ATTRIBUTES for n in syntax.walk(node))


def _function_declarations(root: Node) -> tuple[Counter[str], set[str]]:
    """How often each name is declared as a function prototype at file level, and the names whose prototype
    carries an attribute."""
    out: Counter[str] = Counter()
    attributed: set[str] = set()
    for node in root.named_children:
        if node.type != "declaration":
            continue
        for decl in node.children_by_field_name("declarator"):
            current = decl
            while current is not None and current.type != "function_declarator":
                current = current.child_by_field_name("declarator")
            if current is not None:
                name = current.child_by_field_name("declarator")
                if name is not None and name.type == "identifier":
                    out[text(name)] += 1
                    if _has_attribute(node):
                        attributed.add(text(name))
    return out, attributed


def _type_names(node: Node) -> list[Node]:
    """The names a file-level type definition introduces: typedef names, the struct / enum tag and
    enumerators."""
    names: list[Node] = []
    if node.type == "type_definition":
        names += [d for d in node.children_by_field_name("declarator") if d.type == "type_identifier"]
        spec = node.child_by_field_name("type")
    else:
        spec = node
    if spec is not None and spec.type in {"struct_specifier", "union_specifier", "enum_specifier",
                                          "class_specifier"}:
        tag = spec.child_by_field_name("name")
        if tag is not None:
            names.append(tag)
        body = spec.child_by_field_name("body")
        if body is not None and spec.type == "enum_specifier":
            names += [e.child_by_field_name("name") for e in body.named_children if e.type == "enumerator"]
    return [n for n in names if n is not None]


@implements("CS026", *C_FAMILY)
def unused_definition(ctx: TreeRuleContext, spec: RuleSpec):
    if _is_header(ctx):
        return  # a header's definitions are for the files that include it
    counts = Counter(_code_tokens(ctx.root, ctx.source))
    prototypes, attributed = _function_declarations(ctx.root)
    includes = [n.start_byte for n in syntax.walk(ctx.root) if n.type == "preproc_include"]
    has_main = any(n.type == "function_definition" and syntax.function_name(n)[0] == "main"
                   for n in ctx.root.named_children)

    for node in syntax.walk(ctx.root):
        if node.type not in {"preproc_def", "preproc_function_def"}:
            continue
        name_node = node.child_by_field_name("name")
        if name_node is None:
            continue
        name = text(name_node)
        if name.startswith("_") or any(start > node.start_byte for start in includes):
            continue  # feature-test macros and macros that configure a later header
        if counts[name] == 1:
            yield ctx.finding(spec, node, severity=Severity.LOW,
                              message=f"Macro `{name}` is defined but never used in this file.",
                              suggestion=f"Remove `#define {name}`.", confidence=0.85,
                              evidence=" ".join(text(node).split()))

    for node in ctx.root.named_children:
        if node.type in {"type_definition", "struct_specifier", "union_specifier", "enum_specifier",
                         "class_specifier"} or (node.type == "declaration" and node.child_by_field_name("type")
                                                is not None and not node.children_by_field_name("declarator")):
            target = node.child_by_field_name("type") if node.type == "declaration" else node
            names = _type_names(target) if target is not None else []
            if names and all(counts[text(n)] == 1 for n in names):
                shown = text(names[0]) if node.type != "type_definition" else text(names[-1] if names[0].type
                                                                                   != "type_identifier" else
                                                                                   names[0])
                yield ctx.finding(spec, node, severity=Severity.LOW,
                                  message=f"Type `{shown}` is defined but never used in this file.",
                                  suggestion=f"Remove the definition of `{shown}`.", confidence=0.85,
                                  evidence=ctx.snippet(node, 1))
        elif node.type == "function_definition" and syntax.body_of(node) is not None:
            name, scope = syntax.function_name(node)
            if not name or scope or name == "main" or not re.fullmatch(r"[A-Za-z_]\w*", name):
                continue
            if counts[name] - prototypes[name] != 1 or name in attributed:
                continue
            signature = node.child_by_field_name("body")
            if any(c.type in _ATTRIBUTES for c in node.children if c != signature) or any(
                    n.type in _ATTRIBUTES for n in syntax.walk(node.child_by_field_name("declarator"))):
                continue
            static = any(c.type == "storage_class_specifier" and text(c) == "static" for c in node.children)
            if not static and not has_main:
                continue  # another file may call it
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"Function `{name}` is defined but never called in this file"
                        + ("." if static else ", which defines `main`."),
                suggestion=f"Remove `{name}`" + ("." if static else
                                                 ", unless another file of the program calls it."),
                confidence=0.9 if static else 0.6,
                evidence=ctx.snippet(node, 1),
                symbol=name,
            )


# --------------------------------------------------------------------------------------------- CS027

_WRITERS = {"sprintf": 0, "snprintf": 0, "strcpy": 0, "strncpy": 0, "memcpy": 0, "strcat": 0, "vsprintf": 0,
            "vsnprintf": 0}
_COPIERS = {"strcpy": 1, "strncpy": 1, "memcpy": 1, "memmove": 1, "strcat": 1, "strncat": 1}


def _char_arrays(func: Node) -> dict[str, Node]:
    out = {}
    for node in syntax.walk_scope(func):
        if node.type != "declaration":
            continue
        type_node = node.child_by_field_name("type")
        if type_node is None or text(type_node) != "char":
            continue
        for decl in node.children_by_field_name("declarator"):
            if decl.type == "array_declarator":
                name = decl.child_by_field_name("declarator")
                if name is not None and name.type == "identifier":
                    out[text(name)] = node
    return out


def _argument_index(ident: Node) -> tuple[Node, int] | None:
    parent = ident.parent
    if parent is None or parent.type != "argument_list" or parent.parent is None:
        return None
    args = syntax.arguments_of(parent)
    return parent.parent, next(i for i, a in enumerate(args) if a == ident)


@implements("CS027", *C_FAMILY)
def intermediate_buffer(ctx: TreeRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        func = info.node
        if func.has_error:
            continue
        for name in _char_arrays(func):
            uses = [n for n in syntax.walk(func) if n.type == "identifier" and text(n) == name
                    and n.parent.type != "array_declarator"]
            if len(uses) != 2:
                continue
            first, second = (_argument_index(u) for u in uses)
            if first is None or second is None:
                continue
            (writer, wi), (copier, ci) = first, second
            wname, cname = syntax.call_name(writer), syntax.call_name(copier)
            if _WRITERS.get(wname or "") != wi or _COPIERS.get(cname or "") != ci:
                continue
            target = " ".join(text(syntax.arguments(copier)[0]).split())
            fix = (f"`snprintf({target}, size, …)` formats straight into `{target}`"
                   if wname in {"sprintf", "snprintf", "vsprintf", "vsnprintf"} else f"write into `{target}` directly")
            yield ctx.finding(
                spec, writer,
                severity=Severity.LOW,
                message=f"`{name}` is filled by `{wname}` and then only copied into `{target}` by `{cname}`.",
                suggestion=f"Drop `{name}`: {fix}, given the destination's size.",
                confidence=0.85,
                evidence=f"{' '.join(text(writer).split())};\n{' '.join(text(copier).split())};",
                symbol=info.qualified_name,
            )


# --------------------------------------------------------------------------------------------- CS028

_SCANF_FORMAT_ARG = {"scanf": 0, "fscanf": 1, "sscanf": 1}
#: A conversion that stores a string: `%s` or `%[...]` with no field width (`%*s` stores nothing).
_UNBOUNDED_CONVERSION = re.compile(r"%(?!%)(?!\*)(?:hh|h|ll|l|L)?(s|\[)")


def _unbounded_scanf(call: Node, name: str) -> str | None:
    """The first `%s` / `%[` conversion without a width in a scanf-family literal format, else None."""
    index = _SCANF_FORMAT_ARG.get(name)
    args = syntax.arguments(call)
    if index is None or len(args) <= index or args[index].type != "string_literal":
        return None
    match = _UNBOUNDED_CONVERSION.search(text(args[index]).replace("%%", ""))
    return match.group(0) if match else None


def _scanf_width_hint(ctx: TreeRuleContext, call: Node, name: str, defines: dict[str, int]) -> str | None:
    """`%49s` and why, for the first unbounded string conversion, when its buffer's size is known in this file
    (declared, or passed by every caller of the enclosing function)."""
    args = syntax.arguments(call)
    index = _SCANF_FORMAT_ARG[name]
    position = index + 1
    for match in buffers.CONVERSION.finditer(text(args[index])[1:-1]):
        suppressed, width, conversion = match.groups()
        if conversion is None or suppressed:
            continue
        dest = args[position] if position < len(args) else None
        position += 1
        if width is not None or not (conversion == "s" or conversion.startswith("[")):
            continue
        if dest is None or dest.type != "identifier":
            return None
        spelled = "s" if conversion == "s" else conversion
        size = buffers.array_size(ctx, text(dest), call, defines)
        if size is not None and size.value is not None and size.value > 1:
            return f"Use `%{size.value - 1}{spelled}` for `{text(dest)}[{size.text}]` (one byte stays for `\\0`)."
        via = buffers.caller_size(ctx, text(dest), call, defines) if size is None else None
        if via is not None and via.value > 1:
            return (f"`{text(dest)}` is a pointer, but {via.describe()}: use `%{via.value - 1}{spelled}`, or pass "
                    "the size to the function.")
        return None
    return None


def _source_fits(ctx: TreeRuleContext, call: Node, dest: Node, src: Node, defines: dict[str, int]) -> bool:
    """`strcpy(dest, src)` cannot overflow: `src` is an array (or a parameter every caller fills with arrays) no
    larger than the array `dest`."""
    if dest.type != "identifier" or src.type != "identifier":
        return False
    declared = buffers.array_size(ctx, text(dest), call, defines)
    if declared is not None:
        room = declared.value
    else:
        smallest = buffers.caller_size(ctx, text(dest), call, defines)
        room = smallest.value if smallest is not None else None
    if room is None:
        return False
    size = buffers.array_size(ctx, text(src), call, defines)
    if size is not None:
        return size.value is not None and size.value <= room
    via = buffers.caller_size(ctx, text(src), call, defines)
    return via is not None and via.largest <= room


@implements("CS028", *C_FAMILY)
def unbounded_string_write(ctx: TreeRuleContext, spec: RuleSpec):
    defines = buffers.numeric_defines(ctx.root)
    for node in syntax.walk(ctx.root):
        if node.type != "call_expression" or node.has_error:
            continue
        name = syntax.call_name(node)
        name = name.removeprefix("std::") if name else None
        args = syntax.arguments(node)
        conversion = _unbounded_scanf(node, name) if name else None
        if conversion is not None:
            yield ctx.finding(
                spec, node,
                severity=Severity.MEDIUM,
                message=f"`{name}` reads `{conversion}` without a width, so a long word overflows the buffer.",
                suggestion=_scanf_width_hint(ctx, node, name, defines) or (
                    "Give the conversion a width one less than the buffer's size, e.g. `%49s` for `char s[50]`, "
                    "or read the line with `fgets` and parse it."),
                confidence=0.9,
                evidence=" ".join(text(node).split()),
            )
        elif name == "gets":
            yield ctx.finding(spec, node, severity=Severity.HIGH,
                              message="`gets` reads a line of any length into a fixed buffer; C11 removed it.",
                              suggestion="Use `fgets(buf, sizeof buf, stdin)`.", confidence=1.0,
                              evidence=" ".join(text(node).split()))
        elif name in {"sprintf", "vsprintf"} and args:
            dest = " ".join(text(args[0]).split())
            yield ctx.finding(
                spec, node,
                severity=Severity.MEDIUM,
                message=f"`{name}` writes as many characters as the format produces, whatever the size of "
                        f"`{dest}`.",
                suggestion=f"Use `{'snprintf' if name == 'sprintf' else 'vsnprintf'}` with the size of `{dest}` "
                           "and check the result for truncation.",
                confidence=0.6,  # the arguments may be known to fit
                evidence=" ".join(text(node).split()),
            )
        elif name in {"strcpy", "strcat"} and len(args) == 2 and args[1].type not in {"string_literal",
                                                                                         "concatenated_string"} \
                and not (name == "strcpy" and _source_fits(ctx, node, args[0], args[1], defines)):
            dest, src = (" ".join(text(a).split()) for a in args)
            yield ctx.finding(
                spec, node,
                severity=Severity.MEDIUM,
                message=f"`{name}` copies `{src}` into `{dest}` without a size limit.",
                suggestion=f"Check that `{src}` fits before copying, or use `snprintf({dest}, size, \"%s\", {src})`"
                           + (" / `strncat` with the space left." if name == "strcat" else "."),
                confidence=0.6,  # the caller may already guarantee the length
                evidence=" ".join(text(node).split()),
            )

