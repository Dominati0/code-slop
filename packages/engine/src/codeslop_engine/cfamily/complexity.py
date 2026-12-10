"""Conservative static estimation of time and space complexity for C and C++.

The same contract as the Python and JavaScript estimators: it answers "unknown" whenever static evidence is
insufficient — `while` / `do` loops, `goto`, counted loops whose bound or step it cannot read, recursion,
calls to functions or macros it cannot see, calls through pointers, methods on values whose type it cannot
tell, and iteration over data derived from an outer loop variable. Every estimate carries the assumptions it
relied on. Orders use the Python estimator's ``(degree, log_power)`` representation.

Costs of the C library and the C++ standard library follow their specified complexity: C string and memory
functions (`strlen`, `memcpy`, …) walk their buffer (O(n)); `std::vector` / `std::deque` / `std::string`
append and index in O(1) but insert or erase in the middle in O(n); `std::unordered_*` operations are O(1) on
average; `std::set` / `std::map` operations are O(log n); `std::sort` / `qsort` are O(n log n) and
`std::lower_bound` / `bsearch` are O(log n). An iterator range passed to an algorithm is assumed to cover up
to n elements. Files are read without the preprocessor, so a macro call is an unknown call.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..complexity import BASE_ASSUMPTION, CONST, LINEAR, NLOGN, SPACE_ASSUMPTION, Order, _add, format_order
from ..models import ComplexityEstimate, ValueKind
from ..treesitter import loops
from ..treesitter.metrics import TsFunction
from ..treesitter.nodes import first_problem
from . import syntax
from .syntax import Node, text

LOG = loops.LOG

# Value kinds tracked for variables, parameters and class fields.
_SEQ, _LIST, _HASH, _TREE, _HEAP, _ADAPTER, _FIXED, _STRING = (
    "seq", "list", "hash", "tree", "heap", "adapter", "fixed", "string")
_CONTAINER_TYPES = {
    "vector": _SEQ, "deque": _SEQ, "string": _STRING, "wstring": _STRING, "basic_string": _STRING,
    "u8string": _STRING, "u16string": _STRING, "u32string": _STRING,
    "list": _LIST, "forward_list": _LIST,
    "unordered_set": _HASH, "unordered_map": _HASH, "unordered_multiset": _HASH, "unordered_multimap": _HASH,
    "set": _TREE, "map": _TREE, "multiset": _TREE, "multimap": _TREE,
    "priority_queue": _HEAP, "stack": _ADAPTER, "queue": _ADAPTER, "array": _FIXED,
}
#: Standard value types whose construction does not depend on n.
_CONSTANT_STD_TYPES = {"pair", "tuple", "optional", "unique_ptr", "shared_ptr", "weak_ptr", "mutex",
                       "lock_guard", "unique_lock", "scoped_lock", "string_view", "function", "atomic", "size_t",
                       "ptrdiff_t", "int8_t", "int16_t", "int32_t", "int64_t", "uint8_t", "uint16_t", "uint32_t",
                       "uint64_t", "intptr_t", "uintptr_t", "FILE", "bool"}

_SEQUENCE_METHODS = {
    # O(1)
    "push_back": CONST, "emplace_back": CONST, "pop_back": CONST, "push_front": CONST, "emplace_front": CONST,
    "pop_front": CONST, "size": CONST, "length": CONST, "empty": CONST, "back": CONST, "front": CONST,
    "at": CONST, "begin": CONST, "end": CONST, "cbegin": CONST, "cend": CONST, "rbegin": CONST, "rend": CONST,
    "data": CONST, "c_str": CONST, "capacity": CONST, "swap": CONST, "max_size": CONST,
    # O(n)
    "insert": LINEAR, "emplace": LINEAR, "erase": LINEAR, "clear": LINEAR, "resize": LINEAR, "reserve": LINEAR,
    "assign": LINEAR, "shrink_to_fit": LINEAR, "find": LINEAR, "rfind": LINEAR, "find_first_of": LINEAR,
    "find_last_of": LINEAR, "find_first_not_of": LINEAR, "find_last_not_of": LINEAR, "substr": LINEAR,
    "compare": LINEAR, "append": CONST, "replace": LINEAR, "starts_with": LINEAR, "ends_with": LINEAR,
    "contains": LINEAR,
}
_LIST_METHODS = {
    "push_back": CONST, "emplace_back": CONST, "pop_back": CONST, "push_front": CONST, "emplace_front": CONST,
    "pop_front": CONST, "size": CONST, "empty": CONST, "back": CONST, "front": CONST, "begin": CONST,
    "end": CONST, "insert": CONST, "emplace": CONST, "erase": CONST, "splice": CONST, "swap": CONST,
    "insert_after": CONST, "erase_after": CONST, "emplace_after": CONST,
    "clear": LINEAR, "remove": LINEAR, "remove_if": LINEAR, "reverse": LINEAR, "unique": LINEAR,
    "merge": LINEAR, "resize": LINEAR, "assign": LINEAR, "sort": NLOGN,
}
_LOOKUP_METHODS = {"insert", "emplace", "emplace_hint", "try_emplace", "insert_or_assign", "erase", "find",
                   "count", "contains", "at", "lower_bound", "upper_bound", "equal_range", "extract"}
_ALWAYS_CONSTANT_METHODS = {"size", "empty", "begin", "end", "cbegin", "cend", "rbegin", "rend", "swap",
                            "max_size"}
_HEAP_METHODS = {"push": LOG, "emplace": LOG, "pop": LOG, "top": CONST, "size": CONST, "empty": CONST}
_ADAPTER_METHODS = {"push": CONST, "emplace": CONST, "pop": CONST, "top": CONST, "front": CONST, "back": CONST,
                    "size": CONST, "empty": CONST}
_FIXED_METHODS = {name: CONST for name in ("size", "empty", "at", "front", "back", "data", "begin", "end",
                                           "fill", "max_size")}
#: Methods that add an element (space grows when called in a loop).
_GROWING_METHODS = {"push_back", "emplace_back", "push_front", "emplace_front", "insert", "emplace", "push",
                    "emplace_hint", "try_emplace", "insert_or_assign", "insert_after", "emplace_after", "append"}

#: C library and `std::` free functions that are O(1) in n.
_CONSTANT_FUNCTIONS = {
    "abs", "labs", "llabs", "fabs", "fabsf", "sqrt", "sqrtf", "cbrt", "pow", "powf", "exp", "exp2", "log", "log2",
    "log10", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh", "floor", "ceil",
    "round", "trunc", "fmod", "fmin", "fmax", "hypot", "isnan", "isinf", "isfinite", "signbit", "copysign",
    "isdigit", "isalpha", "isalnum", "isspace", "isupper", "islower", "ispunct", "isxdigit", "isprint",
    "toupper", "tolower", "malloc", "realloc", "free", "rand", "srand", "time", "clock", "exit", "abort",
    "assert", "atoi", "atol", "atoll", "atof", "strtol", "strtoul", "strtoll", "strtoull", "strtod", "putchar",
    "getchar", "fclose", "fopen", "fflush", "feof", "ferror", "fgetc", "fputc", "getc", "putc",
    "swap", "min", "max", "clamp", "move", "forward", "make_pair", "make_tuple", "get", "tie", "make_unique",
    "make_shared", "to_string", "stoi", "stol", "stoll", "stoul", "stod", "stof", "begin", "end", "size",
    "empty", "data", "distance", "advance", "next", "prev", "gcd", "lcm", "addressof", "declval", "ref",
    "cref", "back_inserter", "inserter", "static_cast", "numeric_limits",
}
_IO_FUNCTIONS = {"printf", "fprintf", "sprintf", "snprintf", "puts", "fputs", "scanf", "fscanf", "sscanf",
                 "fgets", "fread", "fwrite", "perror", "getline"}
#: C string / memory functions: they walk their buffer.
_BUFFER_FUNCTIONS = {"strlen", "strnlen", "wcslen", "strcmp", "strncmp", "strcpy", "strncpy", "strcat", "strncat",
                     "strchr", "strrchr", "strstr", "strspn", "strcspn", "strpbrk", "strtok", "memcpy", "memmove",
                     "memset", "memcmp", "memchr", "strdup", "strndup", "calloc"}
#: `std::` algorithms by cost over their range.
_LINEAR_ALGORITHMS = {
    "find", "find_if", "find_if_not", "find_end", "find_first_of", "adjacent_find", "count", "count_if",
    "accumulate", "reduce", "transform_reduce", "inner_product", "partial_sum", "inclusive_scan",
    "exclusive_scan", "adjacent_difference", "copy", "copy_if", "copy_n", "copy_backward", "move_backward",
    "fill", "fill_n", "generate", "generate_n", "reverse", "reverse_copy", "rotate", "transform", "for_each",
    "for_each_n", "all_of", "any_of", "none_of", "max_element", "min_element", "minmax_element", "equal",
    "mismatch", "remove", "remove_if", "remove_copy", "unique", "unique_copy", "iota", "replace", "replace_if",
    "partition", "stable_partition", "is_sorted", "is_sorted_until", "is_partitioned", "merge", "set_union",
    "set_intersection", "set_difference", "set_symmetric_difference", "includes", "search", "search_n",
    "nth_element", "make_heap", "next_permutation", "prev_permutation", "lexicographical_compare", "shuffle",
    "is_heap", "is_permutation", "uninitialized_copy", "uninitialized_fill", "destroy",
}
_NLOGN_ALGORITHMS = {"sort", "stable_sort", "partial_sort", "sort_heap", "qsort", "inplace_merge"}
_LOG_ALGORITHMS = {"lower_bound", "upper_bound", "binary_search", "equal_range", "bsearch", "push_heap",
                   "pop_heap"}
_ALGORITHMS = _LINEAR_ALGORITHMS | _NLOGN_ALGORITHMS | _LOG_ALGORITHMS
#: Algorithms that write a new range the size of their input (space).
_COPYING_ALGORITHMS = {"copy", "copy_if", "transform", "remove_copy", "unique_copy", "reverse_copy", "merge",
                       "set_union", "set_intersection", "set_difference", "set_symmetric_difference"}
_ALLOCATORS = {"malloc", "calloc", "realloc"}


def _size_call(call: Node) -> bool:
    callee = call.child_by_field_name("function")
    if callee is None:
        return False
    if callee.type == "field_expression":
        return text(callee.child_by_field_name("field")) in {"size", "length"} and not syntax.arguments(call)
    name = syntax.call_name(call)
    return name is not None and _bare(name) in {"strlen", "wcslen", "size", "strnlen"}


LOOP_SYNTAX = loops.LoopSyntax(
    update_field="update",
    declaration_types=frozenset({"declaration"}),
    declarator_type="init_declarator",
    declarator_name_field="declarator",
    compound_assignment_types=frozenset({"assignment_expression"}),
    number_types=frozenset({"number_literal"}),
    member_types=frozenset({"field_expression"}),
    member_property_field="field",
    size_properties=frozenset(),
    plain_member_parts=frozenset({"identifier", "field_identifier", "field_expression", "this"}),
    size_call=_size_call,
    constant_types=frozenset({"sizeof_expression", "char_literal", "true", "false", "alignof_expression"}),
    cast_types=frozenset({"cast_expression"}),
)


class _Unknown(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class _Context:
    function: Node
    class_name: str | None
    kinds: dict[str, str] = field(default_factory=dict)
    lambdas: dict[str, Node] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    loop_vars: list[str] = field(default_factory=list)
    bounded: list[str] = field(default_factory=list)  # indexes of the enclosing counted loops

    def note(self, line: str) -> None:
        if line not in self.notes:
            self.notes.append(line)


def _line(node: Node) -> int:
    return syntax.line_of(node)


def _short(node: Node | str, limit: int = 60) -> str:
    out = " ".join((node if isinstance(node, str) else text(node)).split())
    return out if len(out) <= limit else out[: limit - 1] + "…"


def _factor_label(order: Order) -> str:
    return format_order(order)[2:-1]


def _bare(name: str) -> str:
    """`std::sort` → `sort`, `::strlen` → `strlen`, `std::ranges::find` → `find`; other scopes are kept."""
    name = name.lstrip(":")
    for prefix in ("std::ranges::", "std::"):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def _is_std(name: str) -> bool:
    return "::" not in name.lstrip(":") or name.lstrip(":").startswith("std::")


class CComplexityEstimator:
    """Estimates complexity for the functions of one C/C++ file, resolving calls to functions it can see."""

    def __init__(self, root: Node):
        self._functions: dict[str, list[Node]] = {}
        self._methods: dict[tuple[str, str], list[Node]] = {}
        self._classes: set[str] = set()
        self._fields: dict[str, dict[str, str]] = {}
        self._owner: dict[int, str | None] = {}
        for node in [root, *syntax.walk(root)]:
            if node.type in syntax.CLASS_TYPES and node.child_by_field_name("body") is not None:
                name = node.child_by_field_name("name")
                if name is not None:
                    self._classes.add(text(name).split("::")[-1])
        for info in syntax.iter_functions(root):
            if info.node.type != "function_definition":
                continue
            self._owner[info.node.id] = info.class_name
            if info.class_name:
                self._methods.setdefault((info.class_name, info.name), []).append(info.node)
            if ".<locals>." not in info.qualified_name and (not info.class_name or "::" not in info.qualified_name):
                self._functions.setdefault(info.name, []).append(info.node)
            if "::" in info.qualified_name:
                self._functions.setdefault(info.qualified_name, []).append(info.node)
        for node in [root, *syntax.walk(root)]:
            if node.type in syntax.CLASS_TYPES and node.child_by_field_name("body") is not None:
                name = node.child_by_field_name("name")
                if name is None:
                    continue
                fields: dict[str, str] = {}
                for member in node.child_by_field_name("body").named_children:
                    if member.type == "field_declaration":
                        kind = self._type_kind(member.child_by_field_name("type"))
                        for decl in member.children_by_field_name("declarator"):
                            ident = _declared_identifier(decl)
                            if ident is not None:
                                _merge_kind(fields, ident, kind)
                self._fields[text(name).split("::")[-1]] = fields
        self._constants = _constants(root)
        self._time_cache: dict[int, tuple[Order | None, list[str]]] = {}
        self._space_cache: dict[int, tuple[Order | None, list[str]]] = {}
        self._in_progress: set[tuple[str, int]] = set()

    # ------------------------------------------------------------------ public

    def estimate(self, info: TsFunction) -> tuple[ComplexityEstimate, ComplexityEstimate]:
        return (_to_estimate(*self._time_of(info.node, info.class_name)),
                _to_estimate(*self._space_of(info.node, info.class_name)))

    # ------------------------------------------------------------- plumbing

    def _type_kind(self, type_node: Node | None) -> str | None:
        """Kind of a declared type: a standard container, a class of this file (``class:Name``) or None."""
        node = type_node
        std = True
        while node is not None and node.type == "qualified_identifier":
            scope = node.child_by_field_name("scope")
            std = std and scope is not None and text(scope) == "std"
            node = node.child_by_field_name("name")
        if node is None:
            return None
        if node.type == "template_type":
            base = text(node.child_by_field_name("name"))
        elif node.type == "type_identifier":
            base = text(node)
        else:
            return None
        if base in self._classes and not (std and type_node is not node):
            return f"class:{base}"
        if std and base in _CONTAINER_TYPES:
            return _CONTAINER_TYPES[base]
        return None

    def _new_context(self, func: Node, class_name: str | None) -> _Context:
        owner = class_name or self._owner.get(func.id)
        ctx = _Context(function=func, class_name=owner)
        if owner:
            ctx.kinds.update(self._fields.get(owner, {}))
        for param in syntax.parameters(func):
            name = syntax.parameter_name(param)
            if name:
                ctx.kinds.pop(name, None)
                _merge_kind(ctx.kinds, name, self._type_kind(param.child_by_field_name("type")))
        for node in syntax.walk_scope(func):
            if node.type == "declaration":
                kind = self._type_kind(node.child_by_field_name("type"))
                for decl in node.children_by_field_name("declarator"):
                    ident = _declared_identifier(decl)
                    if ident is None:
                        continue
                    if decl.type == "array_declarator" and \
                            loops.size_order(decl.child_by_field_name("size"), LOOP_SYNTAX, self._constants) == CONST:
                        _merge_kind(ctx.kinds, ident, _FIXED)
                        continue
                    value = decl.child_by_field_name("value") if decl.type == "init_declarator" else None
                    if value is not None and value.type == "lambda_expression":
                        ctx.lambdas[ident] = value
                    _merge_kind(ctx.kinds, ident, kind)
        return ctx

    def _run(self, cache, mode: str, func: Node, class_name: str | None, work, extra: list[str]):
        key = func.id
        if key in cache:
            return cache[key]
        if (mode, key) in self._in_progress:
            name = syntax.function_name(func)[0] or "function"
            raise _Unknown(f"`{name}` is (mutually) recursive; "
                           + ("its recurrence is not solved statically." if mode == "time"
                              else "stack depth is not bounded statically."))
        if func.has_error:
            problem = first_problem(func)
            result = (None, [f"line {_line(problem or func)}: the parser could not read part of this function "
                             "without the preprocessor (usually a macro), so its cost is unknown."])
            cache[key] = result
            return result
        ctx = self._new_context(func, class_name)
        self._in_progress.add((mode, key))
        try:
            order = work(func, ctx)
            result: tuple[Order | None, list[str]] = (order, [BASE_ASSUMPTION, *extra, *ctx.notes])
        except _Unknown as exc:
            result = (None, [exc.reason])
        finally:
            self._in_progress.discard((mode, key))
        cache[key] = result
        return result

    def _resolve(self, call: Node, ctx: _Context) -> tuple[list[Node], str, str | None] | None:
        """Same-file functions a call may reach: (candidates, label, class of the callee); None if none."""
        callee = call.child_by_field_name("function")
        name = syntax.call_name(call)
        if name is not None:
            if name in ctx.lambdas:
                return [ctx.lambdas[name]], name, None
            if ctx.class_name and (ctx.class_name, name) in self._methods:
                return self._methods[(ctx.class_name, name)], name, ctx.class_name
            if name.lstrip(":") in self._functions:
                targets = self._functions[name.lstrip(":")]
                return targets, name, self._owner.get(targets[0].id)
            return None
        if callee is not None and callee.type == "field_expression":
            obj, method = callee.child_by_field_name("argument"), text(callee.child_by_field_name("field"))
            cls = ctx.class_name if obj.type == "this" else None
            kind = self._receiver_kind(obj, ctx)
            if kind and kind.startswith("class:"):
                cls = kind[6:]
            if cls and (cls, method) in self._methods:
                return self._methods[(cls, method)], f"{cls}::{method}", cls
        return None

    def _receiver_kind(self, obj: Node, ctx: _Context) -> str | None:
        kind = obj.type
        if kind == "identifier":
            found = ctx.kinds.get(text(obj))
            return None if found == "mixed" else found
        if kind in {"parenthesized_expression", "pointer_expression"} and obj.named_children:
            return self._receiver_kind(obj.named_children[-1], ctx)
        if kind == "field_expression":
            inner = obj.child_by_field_name("argument")
            name = text(obj.child_by_field_name("field"))
            owner = ctx.class_name if inner.type == "this" else None
            inner_kind = self._receiver_kind(inner, ctx) if owner is None else None
            if inner_kind and inner_kind.startswith("class:"):
                owner = inner_kind[6:]
            found = self._fields.get(owner, {}).get(name) if owner else None
            return None if found == "mixed" else found
        return None

    # ------------------------------------------------------------- time cost

    def _time_of(self, func: Node, class_name: str | None = None) -> tuple[Order | None, list[str]]:
        return self._run(self._time_cache, "time", func, class_name,
                         lambda f, ctx: self._time(syntax.body_of(f), ctx) if syntax.body_of(f) else CONST, [])

    def _children_time(self, node: Node, ctx: _Context) -> Order:
        return max((self._time(c, ctx) for c in node.named_children), default=CONST)

    def _time(self, node: Node, ctx: _Context) -> Order:
        kind = node.type
        _reject_macro_statement(node)
        if kind in syntax.SCOPE_TYPES or kind in {"comment", "throw_statement", "type_definition",
                                                  "enum_specifier", "static_assert_declaration"}:
            return CONST  # defining is O(1); a call is analysed at its call site; throwing ends the function
        if kind in {"while_statement", "do_statement"}:
            raise _Unknown(f"line {_line(node)}: `{kind.split('_')[0]}` loop; its iteration count cannot be "
                           "bounded statically.")
        if kind == "goto_statement":
            raise _Unknown(f"line {_line(node)}: `goto` may form a loop whose iteration count cannot be bounded "
                           "statically.")
        if kind == "for_statement":
            index, factor = self._counted_loop(node, ctx)
            init = node.child_by_field_name("initializer")
            once = self._time(init, ctx) if init is not None else CONST
            per_iteration = [node.child_by_field_name("update"),
                             *(c for c in node.children_by_field_name("condition") if c.is_named)]
            header = max((self._time(c, ctx) for c in per_iteration if c is not None), default=CONST)
            if header > CONST:
                ctx.note(f"line {_line(node)}: the loop header costs {format_order(header)} on every iteration.")
            return max(once, self._counted_body(node, index, factor, ctx, header))
        if kind == "for_range_loop":
            right = node.child_by_field_name("right")
            factor = self._iteration_factor(right, ctx)
            names = [n for n in [_declared_identifier(node.child_by_field_name("declarator"))] if n]
            return max(self._time(right, ctx), self._loop_body_time(node, names, factor, ctx))
        if kind == "call_expression":
            return max(self._call_time(node, ctx), self._children_time(node, ctx))
        if kind == "new_expression":
            return max(self._new_time(node, ctx), self._children_time(node, ctx))
        if kind == "declaration":
            return max(self._declaration_time(node, ctx), self._children_time(node, ctx))
        return self._children_time(node, ctx)

    def _counted_body(self, loop: Node, index: str, factor: Order, ctx: _Context, header: Order) -> Order:
        ctx.bounded.append(index)
        try:
            return self._loop_body_time(loop, [index], factor, ctx, header)
        finally:
            ctx.bounded.pop()

    def _loop_body_time(self, loop: Node, names: list[str], factor: Order, ctx: _Context,
                        header: Order = CONST) -> Order:
        if factor > CONST:
            ctx.note(f"line {_line(loop)}: loop `{_short(loops.header_text(loop))}` (×{_factor_label(factor)}).")
        names = names + _declared_in(loop.child_by_field_name("body"))
        ctx.loop_vars.extend(names)
        try:
            body = loop.child_by_field_name("body")
            return _add(factor, max(header, self._time(body, ctx) if body is not None else CONST))
        finally:
            del ctx.loop_vars[len(ctx.loop_vars) - len(names):]

    def _counted_loop(self, loop: Node, ctx: _Context) -> tuple[str, Order]:
        try:
            index, factor, note = loops.counted_loop(loop, LOOP_SYNTAX, ctx.loop_vars, ctx.bounded, self._constants)
        except loops.LoopUnknown as exc:
            raise _Unknown(exc.reason) from None
        if note:
            ctx.note(note)
        return index, factor

    def _reject_derived(self, expr: Node | None, label: str, ctx: _Context) -> None:
        derived = sorted(loops.identifiers(expr) & set(ctx.loop_vars))
        if derived:
            raise _Unknown(f"{label}, which is derived from the outer loop variable `{derived[0]}`; total work "
                           "depends on the nested data's shape.")

    def _iteration_factor(self, iterable: Node | None, ctx: _Context) -> Order:
        """How many times a range-`for` over ``iterable`` repeats, relative to n."""
        if iterable is None:
            raise _Unknown("a range-for without a range cannot be bounded statically.")
        label = f"line {_line(iterable)}: iterates over `{_short(iterable)}`"
        self._reject_derived(iterable, label, ctx)
        kind = iterable.type
        if kind == "initializer_list":
            return CONST if all(e.type in {"number_literal", "string_literal", "char_literal", "true", "false"}
                                for e in iterable.named_children) else LINEAR
        if kind == "identifier" and ctx.kinds.get(text(iterable)) == _FIXED:
            return CONST
        if kind in {"identifier", "field_expression", "subscript_expression", "pointer_expression",
                    "parenthesized_expression", "string_literal"}:
            return LINEAR
        raise _Unknown(f"{label}, whose size cannot be related to the input.")

    def _call_time(self, call: Node, ctx: _Context) -> Order:
        callee = call.child_by_field_name("function")
        label = f"line {_line(call)}: calls `{_short(callee)}`"
        resolved = self._resolve(call, ctx)
        if resolved is not None:
            targets, name, cls = resolved
            return max(self._callee_time(t, name, ctx, cls) for t in targets)
        name = syntax.call_name(call)
        if name is not None:
            return self._library_time(call, name, label, ctx)
        if callee is not None and callee.type == "field_expression":
            return self._method_time(call, callee, ctx)
        raise _Unknown(f"line {_line(call)}: call through `{_short(callee)}`, whose target is not visible "
                       "statically.")

    def _library_time(self, call: Node, name: str, label: str, ctx: _Context) -> Order:
        bare = _bare(name)
        if not _is_std(name):
            raise _Unknown(f"{label}, whose cost is not visible to static analysis.")
        args = syntax.arguments(call)
        if bare in _IO_FUNCTIONS:
            ctx.note("Formatted and stream I/O (`printf`, `scanf`, …) is treated as O(1) per call.")
            return CONST
        if bare in _CONSTANT_FUNCTIONS:
            return CONST
        if bare in _BUFFER_FUNCTIONS:
            if bare == "calloc" and all(loops.size_order(a, LOOP_SYNTAX, self._constants) == CONST for a in args):
                return CONST
            ctx.note(f"line {_line(call)}: `{bare}` walks its whole buffer (O(n)).")
            return LINEAR
        if bare in _ALGORITHMS:
            if args:
                self._reject_derived(args[0], f"line {_line(call)}: `{bare}` runs over `{_short(args[0], 40)}`",
                                     ctx)
            each = max((self._callable_time(a, ctx) for a in args), default=CONST)
            cost = NLOGN if bare in _NLOGN_ALGORITHMS else LOG if bare in _LOG_ALGORITHMS else LINEAR
            what = {NLOGN: "sorts (O(n log n))", LOG: "searches a sorted range (O(log n))",
                    LINEAR: "visits every element of its range (O(n))"}[cost]
            ctx.note(f"line {_line(call)}: `{bare}` {what}; the range is assumed to hold up to n elements.")
            return _add(cost, each)
        raise _Unknown(f"{label}, whose cost is not visible to static analysis.")

    def _callable_time(self, arg: Node, ctx: _Context) -> Order:
        """Cost of one call of a predicate / comparator argument (a lambda or a function of this file)."""
        if arg.type == "lambda_expression":
            return self._callee_time(arg, f"lambda at line {_line(arg)}", ctx)
        if arg.type == "identifier":
            name = text(arg)
            if name in ctx.lambdas:
                return self._callee_time(ctx.lambdas[name], name, ctx)
            if name in self._functions and name not in ctx.kinds:
                return max(self._callee_time(t, name, ctx) for t in self._functions[name])
        return CONST

    def _method_time(self, call: Node, callee: Node, ctx: _Context) -> Order:
        obj, method = callee.child_by_field_name("argument"), text(callee.child_by_field_name("field"))
        kind = self._receiver_kind(obj, ctx)
        label = f"line {_line(call)}: `{_short(callee)}()`"
        if kind is None or kind.startswith("class:"):
            raise _Unknown(f"{label} on `{_short(obj, 40)}`, whose type or method is not visible to static "
                           "analysis.")
        if kind in {_HASH, _TREE} and method in _ALWAYS_CONSTANT_METHODS:
            return CONST
        if kind == _HASH and (method in _LOOKUP_METHODS or method == "operator[]"):
            ctx.note("Hash containers (`std::unordered_*`) are O(1) per operation on average (O(n) worst case).")
            return CONST
        if kind == _TREE and method in _LOOKUP_METHODS:
            ctx.note(f"line {_line(call)}: `.{method}()` on an ordered container is O(log n).")
            return LOG
        if kind in {_HASH, _TREE} and method == "clear":
            return LINEAR
        table = {_SEQ: _SEQUENCE_METHODS, _STRING: _SEQUENCE_METHODS, _LIST: _LIST_METHODS, _HEAP: _HEAP_METHODS,
                 _ADAPTER: _ADAPTER_METHODS, _FIXED: _FIXED_METHODS}.get(kind, {})
        if method not in table:
            raise _Unknown(f"{label}: the cost of `.{method}()` is not modelled.")
        cost = table[method]
        if kind == _FIXED or (kind == _STRING and method == "clear"):
            return CONST  # a fixed-size array; clearing a string of chars frees nothing per element
        if cost == LINEAR:
            ctx.note(f"line {_line(call)}: `.{method}()` touches the remaining elements (O(n)).")
        elif cost == LOG:
            ctx.note(f"line {_line(call)}: `.{method}()` on a heap is O(log n).")
        elif cost == NLOGN:
            ctx.note(f"line {_line(call)}: `.{method}()` sorts (O(n log n)).")
        return cost

    def _new_time(self, node: Node, ctx: _Context) -> Order:
        type_node = node.child_by_field_name("type")
        kind = self._type_kind(type_node)
        args = node.child_by_field_name("arguments")
        if kind and kind.startswith("class:") and node.child_by_field_name("declarator") is None:
            return self._constructor_time(kind[6:], args, node, ctx)
        user_type = kind is None and type_node is not None and type_node.type not in syntax.PRIMITIVE_TYPES
        if user_type and args is not None and syntax.arguments_of(args):
            raise _Unknown(f"line {_line(node)}: constructs `{_short(type_node)}`, whose constructor is not "
                               "visible to static analysis.")
        return CONST

    def _constructor_time(self, cls: str, args: Node | None, node: Node, ctx: _Context) -> Order:
        ctors = self._methods.get((cls, cls))
        if not ctors:
            return CONST  # an aggregate or implicit constructor: member-wise initialisation
        return max(self._callee_time(t, f"{cls}::{cls}", ctx, cls) for t in ctors)

    def _declaration_time(self, node: Node, ctx: _Context) -> Order:
        type_node = node.child_by_field_name("type")
        kind = self._type_kind(type_node)
        cost = CONST
        for decl in node.children_by_field_name("declarator"):
            args = _constructor_args(decl)
            if kind is not None and kind.startswith("class:"):
                if args is not None or decl.type == "identifier":
                    cost = max(cost, self._constructor_time(kind[6:], None, decl, ctx))
                continue
            if kind in {_SEQ, _LIST, _HASH, _TREE, _HEAP, _STRING, _ADAPTER}:
                cost = max(cost, self._container_init_order(decl, args, ctx))
            elif kind is None and args and type_node is not None and type_node.type in {"type_identifier",
                                                                                        "qualified_identifier",
                                                                                        "template_type"}:
                base = text(type_node).split("<")[0].split("::")[-1]
                if base not in _CONSTANT_STD_TYPES:
                    raise _Unknown(f"line {_line(decl)}: constructs `{_short(type_node, 40)}`, whose constructor "
                                   "is not visible to static analysis.")
        return cost

    def _container_init_order(self, decl: Node, args: list[Node] | None, ctx: _Context) -> Order:
        """Size of a standard container built by a declaration: `vector<int> v(n)`, a copy, a range."""
        value = decl.child_by_field_name("value") if decl.type == "init_declarator" else None
        sources = args if args is not None else ([value] if value is not None else [])
        if not sources:
            return CONST
        if value is not None and value.type == "initializer_list" and args is None:
            return CONST if len(value.named_children) <= 16 else LINEAR
        if value is not None and value.type in {"string_literal", "raw_string_literal", "char_literal"}:
            return CONST
        first = sources[0]
        if first.type == "type_identifier":  # `vector<int> w(n);` read as a function declaration
            size: Order | None = CONST if text(first) in self._constants else LINEAR
        else:
            size = loops.size_order(first, LOOP_SYNTAX, self._constants)
        if size is not None:
            if size > CONST:
                ctx.note(f"line {_line(decl)}: `{_short(decl, 40)}` builds a container of size n (O(n)).")
            return size
        if first.type in {"identifier", "field_expression", "call_expression"}:
            ctx.note(f"line {_line(decl)}: `{_short(decl, 40)}` copies a container (O(n)).")
            return LINEAR
        return CONST

    def _callee_time(self, callee: Node, label: str, ctx: _Context, class_name: str | None = None) -> Order:
        if callee == ctx.function:
            raise _Unknown(f"`{label}` is recursive; its recurrence is not solved statically.")
        order, reasons = self._time_of(callee, class_name)
        if order is None:
            raise _Unknown(f"calls `{label}`, whose complexity is unknown: {reasons[0]}")
        if order > CONST:
            ctx.note(f"calls `{label}`, estimated at {format_order(order)}.")
        return order

    # ------------------------------------------------------------ space cost

    def _space_of(self, func: Node, class_name: str | None = None) -> tuple[Order | None, list[str]]:
        return self._run(self._space_cache, "space", func, class_name,
                         lambda f, ctx: self._space(syntax.body_of(f), CONST, ctx) if syntax.body_of(f) else CONST,
                         [SPACE_ASSUMPTION])

    def _space_children(self, node: Node, loop: Order, ctx: _Context) -> Order:
        return max((self._space(c, loop, ctx) for c in node.named_children), default=CONST)

    def _space(self, node: Node, loop: Order, ctx: _Context) -> Order:
        kind = node.type
        _reject_macro_statement(node)
        if kind in syntax.SCOPE_TYPES or kind in {"comment", "throw_statement", "type_definition",
                                                  "enum_specifier"}:
            return CONST
        if kind in {"while_statement", "do_statement"}:
            raise _Unknown(f"line {_line(node)}: `{kind.split('_')[0]}` loop; allocation count cannot be bounded "
                           "statically.")
        if kind == "goto_statement":
            raise _Unknown(f"line {_line(node)}: `goto` may form a loop; allocation count cannot be bounded "
                           "statically.")
        if kind == "for_statement":
            index, factor = self._counted_loop(node, ctx)
            head = [c for c in (node.child_by_field_name("initializer"), node.child_by_field_name("update"))
                    if c is not None]
            return max(max((self._space(c, loop, ctx) for c in head), default=CONST),
                       self._counted_space(node, index, _add(loop, factor), ctx))
        if kind == "for_range_loop":
            factor = self._iteration_factor(node.child_by_field_name("right"), ctx)
            names = [n for n in [_declared_identifier(node.child_by_field_name("declarator"))] if n]
            return self._loop_space(node, names, _add(loop, factor), ctx)
        cost = CONST
        if kind == "call_expression":
            cost = self._call_space(node, loop, ctx)
        elif kind == "new_expression":
            cost = self._new_space(node, loop, ctx)
        elif kind == "declaration":
            cost = self._declaration_space(node, ctx)
        elif kind == "assignment_expression" and loop > CONST:
            cost = self._assignment_growth(node, loop, ctx)
        return max(cost, self._space_children(node, loop, ctx))

    def _counted_space(self, loop_node: Node, index: str, inner: Order, ctx: _Context) -> Order:
        ctx.bounded.append(index)
        try:
            return self._loop_space(loop_node, [index], inner, ctx)
        finally:
            ctx.bounded.pop()

    def _loop_space(self, loop_node: Node, names: list[str], inner: Order, ctx: _Context) -> Order:
        names = names + _declared_in(loop_node.child_by_field_name("body"))
        ctx.loop_vars.extend(names)
        try:
            body = loop_node.child_by_field_name("body")
            return self._space(body, inner, ctx) if body is not None else CONST
        finally:
            del ctx.loop_vars[len(ctx.loop_vars) - len(names):]

    def _assignment_growth(self, node: Node, loop: Order, ctx: _Context) -> Order:
        left = node.child_by_field_name("left")
        if left.type == "subscript_expression":
            target = left.child_by_field_name("argument")
            if self._receiver_kind(target, ctx) in {_HASH, _TREE}:
                ctx.note(f"line {_line(node)}: assigning a new key inside a loop may grow `{_short(target, 40)}`.")
                return loop
        if left.type == "identifier" and syntax.operator(node) == "+=" and ctx.kinds.get(text(left)) == _STRING:
            ctx.note(f"line {_line(node)}: appending to `{text(left)}` inside a loop grows it.")
            return loop
        return CONST

    def _call_space(self, call: Node, loop: Order, ctx: _Context) -> Order:
        resolved = self._resolve(call, ctx)
        if resolved is not None:
            targets, name, cls = resolved
            return max(self._callee_space(t, name, ctx, cls) for t in targets)
        name = syntax.call_name(call)
        args = syntax.arguments(call)
        if name is not None:
            if not _is_std(name):
                raise _Unknown(f"line {_line(call)}: calls `{name}`, whose allocations are not visible.")
            bare = _bare(name)
            if bare in _ALLOCATORS:
                return self._allocation(call, args[1:] if bare == "realloc" else args, loop, ctx)
            if bare in {"strdup", "strndup"}:
                return self._kept(call, LINEAR, loop, ctx)
            if bare in _ALGORITHMS:
                each = max((self._callable_space(a, ctx) for a in args), default=CONST)
                return max(each, CONST)
            if bare in _CONSTANT_FUNCTIONS or bare in _IO_FUNCTIONS or bare in _BUFFER_FUNCTIONS:
                return CONST
            raise _Unknown(f"line {_line(call)}: calls `{name}`, whose allocations are not visible.")
        callee = call.child_by_field_name("function")
        if callee is not None and callee.type == "field_expression":
            method = text(callee.child_by_field_name("field"))
            kind = self._receiver_kind(callee.child_by_field_name("argument"), ctx)
            if kind is None or kind.startswith("class:"):
                raise _Unknown(f"line {_line(call)}: `{_short(callee)}()`, whose allocations are not visible.")
            if method in _GROWING_METHODS and loop > CONST:
                ctx.note(f"line {_line(call)}: `.{method}()` inside a loop grows a container.")
                return loop
            if method in {"substr", "resize", "reserve", "assign"}:
                return LINEAR
            return CONST
        raise _Unknown(f"line {_line(call)}: call through `{_short(callee)}`, whose allocations are not visible.")

    def _allocation(self, call: Node, size_args: list[Node], loop: Order, ctx: _Context) -> Order:
        orders = [loops.size_order(a, LOOP_SYNTAX, self._constants) for a in size_args]
        if any(o is None for o in orders) or not orders:
            raise _Unknown(f"line {_line(call)}: allocation size `{_short(call)}` cannot be related to the input "
                           "size.")
        size = CONST
        for order in orders:
            size = _add(size, order)
        return self._kept(call, size, loop, ctx)

    def _kept(self, node: Node, size: Order, loop: Order, ctx: _Context) -> Order:
        if loop > CONST:
            ctx.note(f"line {_line(node)}: memory allocated inside a loop is assumed to be kept.")
            return _add(loop, size)
        return size

    def _callable_space(self, arg: Node, ctx: _Context) -> Order:
        if arg.type == "lambda_expression":
            return self._callee_space(arg, f"lambda at line {_line(arg)}", ctx)
        if arg.type == "identifier" and text(arg) in ctx.lambdas:
            return self._callee_space(ctx.lambdas[text(arg)], text(arg), ctx)
        return CONST

    def _new_space(self, node: Node, loop: Order, ctx: _Context) -> Order:
        declarator = node.child_by_field_name("declarator")
        if declarator is not None:
            length = declarator.child_by_field_name("length")
            size = loops.size_order(length, LOOP_SYNTAX, self._constants)
            if size is None:
                raise _Unknown(f"line {_line(node)}: array size `{_short(length) if length else '?'}` cannot be "
                               "related to the input size.")
            return self._kept(node, size, loop, ctx)
        kind = self._type_kind(node.child_by_field_name("type"))
        size = CONST
        if kind and kind.startswith("class:"):
            ctors = self._methods.get((kind[6:], kind[6:]), [])
            size = max((self._callee_space(t, f"{kind[6:]}::{kind[6:]}", ctx, kind[6:]) for t in ctors),
                       default=CONST)
        return self._kept(node, size, loop, ctx)

    def _declaration_space(self, node: Node, ctx: _Context) -> Order:
        kind = self._type_kind(node.child_by_field_name("type"))
        cost = CONST
        for decl in node.children_by_field_name("declarator"):
            if decl.type == "array_declarator":
                size = loops.size_order(decl.child_by_field_name("size"), LOOP_SYNTAX, self._constants)
                if size is None and decl.child_by_field_name("size") is not None:
                    raise _Unknown(f"line {_line(decl)}: array size cannot be related to the input size.")
                cost = max(cost, size or CONST)
            elif kind in {_SEQ, _LIST, _HASH, _TREE, _HEAP, _STRING, _ADAPTER}:
                cost = max(cost, self._container_init_order(decl, _constructor_args(decl), ctx))
            elif kind is not None and kind.startswith("class:"):
                ctors = self._methods.get((kind[6:], kind[6:]), [])
                cost = max([cost, *(self._callee_space(t, f"{kind[6:]}::{kind[6:]}", ctx, kind[6:])
                                    for t in ctors)])
        return cost

    def _callee_space(self, callee: Node, label: str, ctx: _Context, class_name: str | None = None) -> Order:
        if callee == ctx.function:
            raise _Unknown(f"`{label}` is recursive; stack depth is not bounded statically.")
        order, reasons = self._space_of(callee, class_name)
        if order is None:
            raise _Unknown(f"calls `{label}`, whose space complexity is unknown: {reasons[0]}")
        return order


# ---------------------------------------------------------------------------------------------- helpers

def _to_estimate(order: Order | None, reasons: list[str]) -> ComplexityEstimate:
    if order is None:
        return ComplexityEstimate(kind=ValueKind.UNKNOWN, notation=None, reasons=reasons)
    return ComplexityEstimate(kind=ValueKind.ESTIMATED, notation=format_order(order), reasons=reasons)


def _merge_kind(kinds: dict[str, str], name: str, kind: str | None) -> None:
    if kind is None:
        if name in kinds:
            kinds[name] = "mixed"
        return
    kinds[name] = kind if kinds.get(name, kind) == kind else "mixed"


_NUMERIC_MACRO = re.compile(r"^\(*\s*[-+]?\s*(0[xX][0-9a-fA-F']+|[0-9][0-9']*)[uUlLzZ]*\s*\)*$")


def _constants(root: Node) -> frozenset[str]:
    """Compile-time constants: `#define N 64`, enumerators, and `const` / `constexpr` names set to a number."""
    out: set[str] = set()
    for node in syntax.walk(root):
        kind = node.type
        if kind == "preproc_def":
            value = node.child_by_field_name("value")
            if value is not None and _NUMERIC_MACRO.match(text(value).strip()):
                out.add(text(node.child_by_field_name("name")))
        elif kind == "enumerator":
            out.add(text(node.child_by_field_name("name")))
        elif kind in {"declaration", "field_declaration"}:
            if not any(c.type == "type_qualifier" and text(c) in {"const", "constexpr"} for c in node.children):
                continue
            for decl in node.children_by_field_name("declarator"):
                value = decl.child_by_field_name("value") if decl.type == "init_declarator" \
                    else node.child_by_field_name("default_value")
                name = _declared_identifier(decl)
                if name and value is not None and value.type == "number_literal":
                    out.add(name)
    return frozenset(out)


def _reject_macro_statement(node: Node) -> None:
    """`LOOP(n) { ... }` parses as a nested function definition: it is a macro the parser cannot expand."""
    if node.type == "function_definition" and syntax.function_declarator(node) is None:
        raise _Unknown(f"line {_line(node)}: `{_short(loops.header_text(node), 40)}` looks like a macro used as a "
                       "statement; macros are not expanded, so its cost is unknown.")


def _declared_identifier(declarator: Node | None) -> str | None:
    """The name a declarator declares (`*p`, `&r`, `a[n]`, `x = 1`, `field`)."""
    node = declarator
    while node is not None and node.type not in {"identifier", "field_identifier"}:
        inner = node.child_by_field_name("declarator")
        if inner is None:
            inner = next((c for c in node.named_children if c.type in {"identifier", "field_identifier"}), None)
        node = inner
    return text(node) if node is not None else None


def _constructor_args(decl: Node) -> list[Node] | None:
    """Constructor arguments of `T x(a, b)` / `T x{a, b}`; None for other declarators.

    `std::vector<int> w(n);` parses as a function declarator whose "parameters" are the argument names.
    """
    if decl.type == "init_declarator":
        value = decl.child_by_field_name("value")
        if value is not None and value.type == "argument_list":
            return syntax.arguments_of(value)
        return None
    if decl.type == "function_declarator":
        params = decl.child_by_field_name("parameters")
        out = []
        for param in params.named_children if params is not None else []:
            type_node = param.child_by_field_name("type")
            if param.type != "parameter_declaration" or param.child_by_field_name("declarator") is not None \
                    or type_node is None or type_node.type != "type_identifier":
                return None  # a real prototype such as `int f(int);`
            out.append(type_node)
        return out
    return None


def _declared_in(body: Node | None) -> list[str]:
    """Names declared inside a loop body (not in nested functions): their values may differ per iteration."""
    if body is None:
        return []
    out = []
    for node in syntax.walk_scope(body):
        if node.type == "declaration":
            for decl in node.children_by_field_name("declarator"):
                name = _declared_identifier(decl)
                if name:
                    out.append(name)
        elif node.type == "for_range_loop":
            name = _declared_identifier(node.child_by_field_name("declarator"))
            if name:
                out.append(name)
    return out
