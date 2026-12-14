"""Conservative complexity estimation for Go: the shared estimator with the costs of Go's built-ins and
standard library.

`append` is amortised O(1), `copy` and `make([]T, n)` are O(n), map operations are O(1), `sort.*` and
`slices.Sort*` are O(n log n), `slices.Contains` / `slices.Index` are O(n) and `sort.Search` /
`slices.BinarySearch` are O(log n). A value's kind is read from its declared type (`[]T`, `map[K]V`,
`chan T`, `strings.Builder`) or its initialiser (`make(...)`, a composite literal). A condition-only `for`
loop, a `range` over a channel, and calls to functions, methods or packages outside the file are unknown.
String length is not modelled, as for Python.
"""

from __future__ import annotations

from dataclasses import replace

from ..complexity import CONST, LINEAR, NLOGN, Order
from ..treesitter import loops
from ..treesitter.estimate import Cost, EstimateContext, EstimatorSyntax, TreeEstimator, short
from . import syntax
from .syntax import Node, text

LOG: Order = loops.LOG


def _start_of(init: Node) -> tuple[str | None, Node | None]:
    """`i := 0` / `i = 0` in a `for` clause."""
    if init.type not in {"short_var_declaration", "assignment_statement"}:
        return None, None
    if init.type == "assignment_statement" and syntax.operator(init) not in {None, "="}:
        return None, None
    left, right = loops.single(init.child_by_field_name("left")), loops.single(init.child_by_field_name("right"))
    if left is None or left.type != "identifier" or right is None or right.type == "expression_list":
        return None, None
    return text(left), right


def _is_size_call(call: Node) -> bool:
    return syntax.call_name(call) in {"len", "cap"} and len(syntax.arguments(call)) == 1


LOOP_SYNTAX = loops.LoopSyntax(
    update_field="update",
    declaration_types=frozenset({"short_var_declaration"}),
    declarator_type="",
    declarator_name_field="",
    compound_assignment_types=frozenset({"assignment_statement"}),
    number_types=frozenset({"int_literal"}),
    member_types=frozenset({"selector_expression"}),
    member_property_field="field",
    size_properties=frozenset(),
    plain_member_parts=frozenset({"identifier", "selector_expression", "field_identifier"}),
    size_call=_is_size_call,
    constant_types=frozenset({"rune_literal"}),
    update_types=frozenset({"inc_statement", "dec_statement"}),
    clause_type="for_clause",
    start_of=_start_of,
)

_BASIC_TYPES = {"int", "int8", "int16", "int32", "int64", "uint", "uint8", "uint16", "uint32", "uint64", "uintptr",
                "float32", "float64", "complex64", "complex128", "string", "byte", "rune", "bool", "error", "any"}
_CONST_BUILTINS = {"len", "cap", "append", "delete", "panic", "recover", "new", "close", "min", "max", "print",
                   "println", "complex", "real", "imag"} | _BASIC_TYPES
#: Packages whose functions do not depend on n (strings: string length is not modelled).
_CONST_PACKAGES = {"fmt", "strings", "strconv", "math", "unicode", "utf8", "errors", "time", "os", "bytes",
                   "atomic", "bits", "cmplx", "filepath", "path", "log"}
_PACKAGE_COSTS: dict[tuple[str, str], Order] = {
    **dict.fromkeys((("sort", f) for f in ("Ints", "Strings", "Float64s", "Slice", "SliceStable", "Sort",
                                          "Stable")), NLOGN),
    **dict.fromkeys((("sort", f) for f in ("Search", "SearchInts", "SearchStrings", "SearchFloat64s")), LOG),
    **dict.fromkeys((("slices", f) for f in ("Sort", "SortFunc", "SortStableFunc")), NLOGN),
    **dict.fromkeys((("slices", f) for f in ("BinarySearch", "BinarySearchFunc")), LOG),
    **dict.fromkeys((("slices", f) for f in ("Contains", "ContainsFunc", "Index", "IndexFunc", "Equal", "Reverse",
                                            "Max", "Min", "Clone", "Compact", "Insert", "Delete", "Concat",
                                            "IsSorted", "Collect")), LINEAR),
    **dict.fromkeys((("maps", f) for f in ("Clone", "Copy", "Equal", "DeleteFunc")), LINEAR),
    ("strings", "Join"): LINEAR,
    ("rand", "Perm"): LINEAR,
    ("rand", "Shuffle"): LINEAR,
}
_BUILDER_METHODS = {"WriteString", "WriteByte", "WriteRune", "Write", "String", "Len", "Reset", "Grow", "Cap",
                    "Bytes"}
_ERROR_METHODS = {"Error", "Unwrap"}


def _kind_of_type(type_node: Node | None) -> str | None:
    if type_node is None:
        return None
    kind = type_node.type
    if kind == "variadic_parameter_declaration":
        return "slice"
    if kind in {"slice_type", "array_type", "implicit_length_array_type"}:
        return "slice"
    if kind == "map_type":
        return "map"
    if kind == "channel_type":
        return "channel"
    if kind == "pointer_type":
        inner = next((c for c in type_node.named_children), None)
        return _kind_of_type(inner) if inner is not None and inner.type == "qualified_type" else None
    shown = text(type_node)
    if shown == "string":
        return "string"
    if shown in {"strings.Builder", "bytes.Buffer"}:
        return "builder"
    return None


def _kind_of_value(value: Node | None) -> str | None:
    if value is None:
        return None
    if value.type == "composite_literal":
        return _kind_of_type(value.child_by_field_name("type"))
    if value.type == "call_expression" and syntax.call_name(value) in {"make", "new"}:
        args = syntax.arguments(value)
        return _kind_of_type(args[0]) if args else None
    if value.type == "call_expression" and syntax.call_name(value) == "append":
        return "slice"
    if value.type in {"interpreted_string_literal", "raw_string_literal"}:
        return "string"
    return None


def declared_kinds(func: Node) -> dict[str, str]:
    kinds: dict[str, str] = {}
    for name, type_node in syntax.parameter_types(func).items():
        kind = _kind_of_type(type_node)
        if kind is not None:
            kinds[name] = kind
    for node in syntax.walk(func):
        if node.type == "var_spec":
            type_node = node.child_by_field_name("type")
            values = node.child_by_field_name("value")
            value_list = list(values.named_children) if values is not None else []
            for i, name in enumerate(node.children_by_field_name("name")):
                kind = _kind_of_type(type_node) or _kind_of_value(value_list[i] if i < len(value_list) else None)
                if kind is not None:
                    kinds[text(name)] = kind
        elif node.type == "short_var_declaration":
            left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
            names = list(left.named_children) if left is not None else []
            values = list(right.named_children) if right is not None else []
            if len(names) == len(values):
                for name, value in zip(names, values, strict=True):
                    kind = _kind_of_value(value)
                    if kind is not None:
                        kinds[text(name)] = kind
    return kinds


def constants(root: Node) -> set[str]:
    """Every `const` name: Go constants are compile-time values."""
    return {text(n) for spec in syntax.walk(root) if spec.type == "const_spec"
            for n in spec.children_by_field_name("name")}


def local_callee(call: Node, ctx: EstimateContext) -> tuple[str, str | None] | None:
    callee = call.child_by_field_name("function")
    if callee is None:
        return None
    if callee.type == "identifier":
        return text(callee), None
    if callee.type == "selector_expression" and ctx.owner:
        operand = callee.child_by_field_name("operand")
        receiver = ctx.function.child_by_field_name("receiver")
        names = {text(n) for d in (receiver.named_children if receiver is not None else [])
                 for n in d.children_by_field_name("name")}
        if operand is not None and operand.type == "identifier" and text(operand) in names:
            return text(callee.child_by_field_name("field")), ctx.owner
    return None


def call_cost(call: Node, ctx: EstimateContext, packages: dict[str, str] | None = None) -> Cost:
    packages = packages or {}
    callee = call.child_by_field_name("function")
    args = syntax.arguments(call)
    if callee is None:
        return "a call whose target cannot be read."
    if callee.type in {"parenthesized_type", "slice_type", "array_type", "map_type", "qualified_type",
                       "pointer_type", "generic_type"}:
        return CONST  # a conversion such as `[]byte(s)` (string length is not modelled)
    if callee.type == "identifier":
        name = text(callee)
        if name == "append" and any(c.type == "..." for c in call.child_by_field_name("arguments").children):
            return LINEAR
        if name in _CONST_BUILTINS:
            return CONST
        if name in {"copy", "clear"}:
            return LINEAR
        if name == "make":
            sizes = [loops.size_order(a, LOOP_SYNTAX) for a in args[1:]]
            if any(s is None for s in sizes):
                return f"`{short(call, 40)}` allocates a size that cannot be related to the input."
            return max([CONST, *(s for s in sizes if s is not None)]) if _kind_of_type(args[0]) == "slice" else CONST
        return f"calls `{name}`, which is not defined in this file."
    if callee.type != "selector_expression":
        return f"calls `{short(callee)}`, a function value whose cost is not visible to static analysis."
    operand, field = callee.child_by_field_name("operand"), text(callee.child_by_field_name("field"))
    if operand is not None and operand.type == "identifier" and text(operand) in packages \
            and text(operand) not in ctx.kinds:
        pkg = packages[text(operand)].rsplit("/", 1)[-1]
        if (pkg, field) in _PACKAGE_COSTS:
            return _PACKAGE_COSTS[(pkg, field)]
        if pkg in _CONST_PACKAGES and field[:1].isupper():
            return CONST
        return f"calls `{text(operand)}.{field}`, whose cost is not visible to static analysis."
    kind = ctx.kinds.get(text(operand)) if operand is not None else None
    if kind == "builder" and field in _BUILDER_METHODS:
        return CONST
    if field in _ERROR_METHODS and not args:
        return CONST
    return f"calls `{short(callee)}`, a method whose cost is not visible to static analysis."


def loop_kind(node: Node) -> str | None:
    if node.type != "for_statement":
        return None
    for child in node.named_children:
        if child.type == "for_clause":
            return "counted"
        if child.type == "range_clause":
            return "each"
    return "unbounded"


def each_parts(loop: Node) -> tuple[list[str], Node | None]:
    clause = next((c for c in loop.named_children if c.type == "range_clause"), None)
    if clause is None:
        return [], None
    left = clause.child_by_field_name("left")
    names = [text(n) for n in left.named_children if text(n) != "_"] if left is not None else []
    return names, clause.child_by_field_name("right")


def iteration_cost(iterable: Node, ctx: EstimateContext) -> Cost:
    if iterable.type in LOOP_SYNTAX.number_types:
        return CONST  # Go 1.22 `for i := range 10`
    if iterable.type == "composite_literal":
        body = iterable.child_by_field_name("body")
        elements = [e for e in body.named_children] if body is not None else []
        if all(e.named_children and e.named_children[0].type in {"int_literal", "interpreted_string_literal",
                                                                 "rune_literal", "float_literal"}
               for e in elements):
            return CONST
        return LINEAR
    if iterable.type in {"slice_expression", "parenthesized_expression", "unary_expression"} and \
            iterable.named_children:
        inner = iterable.child_by_field_name("operand") or iterable.named_children[0]
        if iterable.type == "unary_expression" and syntax.operator(iterable) == "<-":
            return f"receives from `{short(iterable)}`; the count cannot be bounded statically."
        if inner.type in {"identifier", "selector_expression"}:
            return LINEAR
        return iteration_cost(inner, ctx)
    if iterable.type == "call_expression" and _is_size_call(iterable):
        return LINEAR
    if iterable.type == "call_expression" and syntax.call_name(iterable) in {"strings.Fields", "strings.Split"}:
        return LINEAR
    return f"iterates over `{short(iterable)}`, whose size cannot be related to the input."


def allocation(node: Node, ctx: EstimateContext) -> Cost | None:
    if node.type == "call_expression" and syntax.call_name(node) == "make":
        args = syntax.arguments(node)
        sizes = [loops.size_order(a, LOOP_SYNTAX) for a in args[1:]]
        if any(s is None for s in sizes):
            return f"`{short(node, 40)}` allocates a size that cannot be related to the input."
        return max([CONST, *(s for s in sizes if s is not None)])
    if node.type == "call_expression" and syntax.call_name(node) in {"slices.Clone", "maps.Clone"}:
        return LINEAR
    return None


def grows(call: Node) -> bool:
    name = syntax.call_name(call)
    if name == "append":
        return True
    callee = call.child_by_field_name("function")
    return callee is not None and callee.type == "selector_expression" and text(
        callee.child_by_field_name("field")) in {"WriteString", "WriteByte", "WriteRune", "Write"}


ESTIMATOR_SYNTAX = EstimatorSyntax(
    loop=LOOP_SYNTAX,
    scope_types=syntax.SCOPE_TYPES,
    body_of=syntax.body_of,
    loop_kind=loop_kind,
    each_parts=each_parts,
    call_types=frozenset({"call_expression"}),
    local_callee=local_callee,
    call_cost=call_cost,
    declared_kinds=declared_kinds,
    iteration_cost=iteration_cost,
    allocation=allocation,
    grows=grows,
    constants=constants,
)


class GoComplexityEstimator(TreeEstimator):
    def __init__(self, root: Node):
        packages = syntax.imports(root)
        syn = replace(ESTIMATOR_SYNTAX, call_cost=lambda call, ctx: call_cost(call, ctx, packages))
        super().__init__(root, list(syntax.iter_functions(root)), syn)
