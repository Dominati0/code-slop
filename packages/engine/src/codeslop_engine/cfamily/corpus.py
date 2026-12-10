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


# --------------------------------------------------------------------------------------------- CS037

define("CS037", "needless-copy", Dimension.EFFICIENCY,
       "A `std::string` or standard container taken by value (a parameter, or a range-for variable) and only "
       "read: every call or iteration copies it for nothing.",
       rationale=("Copying a string or a container allocates and copies all its elements. When the copy is only "
                  "read, a `const&` gives the same behaviour without the allocation (clang-tidy's "
                  "performance-unnecessary-value-param and performance-for-range-copy)."))

_HEAVY = {"string", "wstring", "u8string", "u16string", "u32string", "basic_string", "vector", "map",
          "unordered_map", "multimap", "set", "unordered_set", "multiset", "list", "deque"}
_MAPS = {"map", "unordered_map", "multimap"}
_CONST_METHODS = {"size", "length", "empty", "find", "count", "at", "begin", "end", "cbegin", "cend", "rbegin",
                  "rend", "c_str", "data", "front", "back", "contains", "substr", "compare", "starts_with",
                  "ends_with", "find_first_of", "find_last_of", "rfind", "lower_bound", "upper_bound",
                  "equal_range", "capacity"}
_READ_OPERATORS = {"==", "!=", "<", ">", "<=", ">=", "+", "<<"}


def _container_kind(type_node: Node | None, uses_std: bool) -> str | None:
    """'string', 'vector', 'map', … for a by-value standard string or container type, else None."""
    if type_node is None:
        return None
    node = type_node
    if node.type == "qualified_identifier":
        scope = node.child_by_field_name("scope")
        if scope is None or text(scope) != "std":
            return None
        node = node.child_by_field_name("name")
    elif not uses_std:
        return None
    if node is None:
        return None
    if node.type == "template_type":
        node = node.child_by_field_name("name")
    if node is None or node.type != "type_identifier":
        return None
    return text(node) if text(node) in _HEAVY else None


def _element_kind(type_node: Node | None, uses_std: bool) -> str | None:
    """The kind of a container's first template argument (`std::vector<std::string>` → 'string')."""
    if type_node is None:
        return None
    for n in [type_node, *walk(type_node)]:
        if n.type == "template_argument_list":
            first = next((c for c in n.named_children if c.type == "type_descriptor"), None)
            if first is None:
                return None
            inner = first.child_by_field_name("type")
            return _container_kind(inner, uses_std)
    return None


def _is_read(use: Node, kind: str) -> bool:
    """Whether this mention of a by-value string/container only reads it."""
    parent = use.parent
    if parent is None:
        return False
    if parent.type == "field_expression" and parent.child_by_field_name("argument") == use:
        grand = parent.parent
        field = parent.child_by_field_name("field")
        if grand is not None and grand.type == "call_expression" and grand.child_by_field_name("function") == parent:
            return field is not None and text(field) in _CONST_METHODS
        return False
    if parent.type == "subscript_expression" and parent.child_by_field_name("argument") == use:
        if kind in _MAPS:
            return False  # operator[] inserts
        return _is_value_read(parent)
    if parent.type == "for_range_loop" and parent.child_by_field_name("right") == use:
        declarator = parent.child_by_field_name("declarator")
        if declarator is not None and declarator.type in {"reference_declarator", "rvalue_reference_declarator"}:
            return any(c.type == "type_qualifier" and text(c) == "const" for c in parent.named_children)
        return True
    if parent.type == "binary_expression":
        op = parent.child_by_field_name("operator")
        return op is not None and text(op) in _READ_OPERATORS
    if parent.type == "argument_list":
        call = parent.parent
        callee = call.child_by_field_name("function") if call is not None else None
        if callee is not None and callee.type == "field_expression":
            field = callee.child_by_field_name("field")
            return field is not None and text(field) in _CONST_METHODS  # e.g. `table.find(key)`
    return False


def _is_value_read(node: Node) -> bool:
    parent = node.parent
    if parent is None:
        return False
    if parent.type == "assignment_expression" and parent.child_by_field_name("left") == node:
        return False
    return parent.type not in {"update_expression", "pointer_expression"}  # x[i]++ or &x[i]


def _mentions_of(scope: Node, name: str, skip: Node | None = None) -> list[Node]:
    return [n for n in walk(scope) if n.type == "identifier" and text(n) == name and n is not skip]


def _read_only(scope: Node, name: str, kind: str) -> bool:
    mentions = _mentions_of(scope, name)
    return bool(mentions) and all(_is_read(m, kind) for m in mentions)


def _by_value_declarator(decl: Node) -> Node | None:
    """The identifier of a plain `T name` declarator (no &, *, [])."""
    declarator = decl.child_by_field_name("declarator")
    return declarator if declarator is not None and declarator.type == "identifier" else None


@implements("CS037", "cpp")
def needless_copy(ctx: TreeRuleContext, spec: RuleSpec):
    uses_std = "using namespace std" in ctx.source
    for info in ctx.functions:
        func = info.node
        if func.type != "function_definition" or func.has_error:
            continue
        body = syntax.body_of(func)
        declarator = syntax.function_declarator(func)
        if body is None or declarator is None:
            continue
        signature = text(func)[: body.start_byte - func.start_byte]
        virtual = "virtual" in signature.split() or any(c.type == "virtual_specifier" for c in walk(declarator))
        declared_types: dict[str, Node] = {}
        for param in syntax.parameters(func):
            name = syntax.parameter_name(param)
            if name and param.child_by_field_name("type") is not None:
                declared_types[name] = param.child_by_field_name("type")
        if not virtual and info.name != "main":
            for param in syntax.parameters(func):
                if param.type != "parameter_declaration":
                    continue
                ident = _by_value_declarator(param)
                kind = _container_kind(param.child_by_field_name("type"), uses_std)
                if ident is None or kind is None or not _read_only(body, text(ident), kind):
                    continue
                shown = " ".join(text(param.child_by_field_name("type")).split())
                yield ctx.finding(
                    spec, param, severity=Severity.MEDIUM,
                    message=(f"`{text(ident)}` is a `{shown}` taken by value and only read: every call to "
                             f"`{info.qualified_name}` copies it."),
                    suggestion=(f"Take it as `const {shown}& {text(ident)}`. (If the function keeps a copy, take it "
                                "by value and `std::move` it into place instead.)"),
                    confidence=0.8, evidence=" ".join(text(param).split()), symbol=info.qualified_name)
        for n in walk(body):
            if n.type == "declaration":
                for d in n.named_children:
                    target = d.child_by_field_name("declarator") if d.type == "init_declarator" else d
                    if target is not None and target.type == "identifier":
                        declared_types[text(target)] = n.child_by_field_name("type")
        for loop in walk(body):
            if loop.type != "for_range_loop":
                continue
            var = loop.child_by_field_name("declarator")
            right = loop.child_by_field_name("right")
            loop_body = loop.child_by_field_name("body")
            if var is None or var.type != "identifier" or right is None or loop_body is None:
                continue
            type_node = loop.child_by_field_name("type")
            kind = _container_kind(type_node, uses_std)
            if kind is None and type_node is not None and text(type_node) == "auto" and right.type == "identifier":
                kind = _element_kind(declared_types.get(text(right)), uses_std)
            if kind is None or not _read_only(loop_body, text(var), kind):
                continue
            const = any(c.type == "type_qualifier" and text(c) == "const" for c in loop.named_children)
            spelled = text(type_node) if type_node is not None else "auto"
            suggestion = f"Iterate by reference: `for (const {spelled}& {text(var)} : ...)`"
            suggestion += " (the `const` copy is still a copy)." if const else "."
            yield ctx.finding(
                spec, var, severity=Severity.MEDIUM,
                message=(f"`{text(var)}` copies each element of `{' '.join(text(right).split())}` (a "
                         f"`{kind}`), but the loop only reads it."),
                suggestion=suggestion,
                confidence=0.8, evidence=" ".join(text(loop).split())[:100], symbol=info.qualified_name)


# --------------------------------------------------------------------------------------------- CS038

define("CS038", "endl-in-loop", Dimension.EFFICIENCY,
       "`std::endl` written inside a loop: it ends the line and flushes the stream on every iteration.",
       rationale=("`std::endl` is `'\\n'` plus a flush. On a file, a pipe or a redirected `std::cout`, each flush "
                  "is a system call, so a loop writing n lines makes n of them instead of a few."))

_LOOPS = {"for_statement", "for_range_loop", "while_statement", "do_statement"}


@implements("CS038", "cpp")
def endl_in_loop(ctx: TreeRuleContext, spec: RuleSpec):
    uses_std = "using namespace std" in ctx.source
    reported: set[int] = set()
    for node in walk(ctx.root):
        spelled = text(node)
        if not ((node.type == "qualified_identifier" and spelled.replace(" ", "") == "std::endl")
                or (node.type == "identifier" and spelled == "endl" and uses_std
                    and (node.parent is None or node.parent.type != "qualified_identifier"))):
            continue
        loop = node.parent
        while loop is not None and loop.type not in _LOOPS and loop.type not in {"function_definition",
                                                                                   "lambda_expression"}:
            loop = loop.parent
        if loop is None or loop.type not in _LOOPS or loop.id in reported:
            continue
        reported.add(loop.id)
        yield ctx.finding(
            spec, node, severity=Severity.LOW,
            message=f"`{spelled}` flushes the stream on every iteration of the loop on line {line_of(loop)}.",
            suggestion=("Write `'\\n'` instead, and flush once after the loop if the output must appear at that "
                        "point (`std::cout << std::flush`). Keep `std::endl` only where each line must be visible "
                        "immediately, such as progress output."),
            confidence=0.7, evidence=" ".join(text(node.parent or node).split())[:100])


# --------------------------------------------------------------------------------------------- CS039

define("CS039", "redundant-null-check", Dimension.REDUNDANCY,
       "`if (p) free(p);` or `if (p != nullptr) delete p;`: a NULL test before an operation that already "
       "accepts NULL.",
       rationale=("`free(NULL)` does nothing (C89 onwards) and so does `delete` of a null pointer (C++98 "
                  "onwards). The test adds a branch and a nesting level, and suggests the call would be unsafe "
                  "without it."))

_NULLS = {"NULL", "nullptr", "0"}


def _tested_pointer(condition: Node) -> str | None:
    """`p`, `p != NULL`, `NULL != p`, `p != nullptr`, `p != 0` → the text of p."""
    node = _strip(condition)
    if node.type == "condition_clause":
        inner = node.child_by_field_name("value")
        if inner is None or node.child_by_field_name("initializer") is not None:
            return None
        node = _strip(inner)
    if node.type in {"identifier", "field_expression"}:
        return " ".join(text(node).split())
    if node.type == "binary_expression":
        op = node.child_by_field_name("operator")
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        if op is None or text(op) != "!=" or left is None or right is None:
            return None
        for a, b in ((left, right), (right, left)):
            if text(_strip(b)) in _NULLS and _strip(a).type in {"identifier", "field_expression"}:
                return " ".join(text(_strip(a)).split())
    return None


def _releases(stmt: Node, pointer: str) -> str | None:
    """'free' / 'delete' when the statement is `free(pointer);` or `delete pointer;` / `delete[] pointer;`."""
    if stmt.type != "expression_statement" or not stmt.named_children:
        return None
    expr = stmt.named_children[0]
    if expr.type == "call_expression" and syntax.call_name(expr) in {"free", "std::free"}:
        args = syntax.arguments(expr)
        if len(args) == 1 and " ".join(text(_strip(args[0])).split()) == pointer:
            return "free"
    if expr.type == "delete_expression":
        target = expr.named_children[-1] if expr.named_children else None
        if target is not None and " ".join(text(_strip(target)).split()) == pointer:
            return "delete"
    return None


def _resets(stmt: Node, pointer: str) -> bool:
    if stmt.type != "expression_statement" or not stmt.named_children:
        return False
    expr = stmt.named_children[0]
    if expr.type != "assignment_expression":
        return False
    left, right = expr.child_by_field_name("left"), expr.child_by_field_name("right")
    return (left is not None and right is not None and " ".join(text(left).split()) == pointer
            and text(_strip(right)) in _NULLS)


@implements("CS039", *C_FAMILY)
def redundant_null_check(ctx: TreeRuleContext, spec: RuleSpec):
    for node in walk(ctx.root):
        if node.type != "if_statement" or node.child_by_field_name("alternative") is not None:
            continue
        if any(c.type == "constexpr" or text(c) == "constexpr" for c in node.children[:3]):
            continue
        condition = node.child_by_field_name("condition")
        pointer = _tested_pointer(condition) if condition is not None else None
        if pointer is None:
            continue
        consequence = node.child_by_field_name("consequence")
        if consequence is None:
            continue
        stmts = _body_statements(consequence) if consequence.type == "compound_statement" else [consequence]
        if not stmts or len(stmts) > 2:
            continue
        kind = _releases(stmts[0], pointer)
        if kind is None or (len(stmts) == 2 and not _resets(stmts[1], pointer)):
            continue
        call = "free" if kind == "free" else "delete"
        rest = " ".join(" ".join(text(s).split()) for s in stmts)
        yield ctx.finding(
            spec, node, severity=Severity.LOW,
            message=(f"`{call}` already does nothing when `{pointer}` is null, so the test on line {line_of(node)} "
                     "is redundant."),
            suggestion=f"Drop the `if` and keep the body unconditionally: `{rest}`",
            confidence=0.9, evidence=" ".join(text(node).split())[:120])
