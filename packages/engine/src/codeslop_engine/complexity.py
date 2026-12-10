"""Conservative static estimation of time and space complexity.

The estimator answers "unknown" whenever static evidence is insufficient:
``while`` loops, recursion, calls to functions it cannot see, and iteration
over values whose size it cannot relate to the input. When it does produce an
estimate, every assumption it relied on is returned alongside the result.

Orders are represented as ``(polynomial_degree, log_power)``:
``(2, 0)`` is O(n^2), ``(1, 1)`` is O(n log n).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

from .astutil import FunctionNode, root_name, stored_names
from .models import ComplexityEstimate, ValueKind

Order = tuple[int, int]
CONST: Order = (0, 0)
LINEAR: Order = (1, 0)
NLOGN: Order = (1, 1)

BASE_ASSUMPTION = "n is the size of the largest input; every input collection is assumed to have size n."
SPACE_ASSUMPTION = "Auxiliary space only: the inputs themselves are not counted."

_CONSTANT_CALLS = {
    "len", "abs", "isinstance", "issubclass", "int", "float", "bool", "str", "id", "type", "hash",
    "round", "chr", "ord", "divmod", "range", "enumerate", "zip", "iter", "next", "getattr",
    "setattr", "hasattr", "callable", "print", "map", "filter", "reversed", "super",
}
_LINEAR_CALLS = {"sum", "min", "max", "any", "all", "list", "tuple", "set", "frozenset", "dict", "bytes", "bytearray"}
_MIN_MAX = {"min", "max"}
_CONSTANT_METHODS = {
    "append", "add", "get", "pop", "setdefault", "keys", "values", "items", "discard", "popleft",
    "appendleft", "lower", "upper", "strip", "lstrip", "rstrip", "startswith", "endswith", "split",
    "replace", "format", "isdigit", "isalpha", "isspace", "title", "encode", "decode",
}
_STRING_METHODS = {"lower", "upper", "strip", "lstrip", "rstrip", "startswith", "endswith", "split",
                   "replace", "format", "isdigit", "isalpha", "isspace", "title", "encode", "decode"}
_LINEAR_METHODS = {"join", "index", "count", "remove", "insert", "extend", "copy", "update", "union",
                   "intersection", "difference"}
_NLOGN_METHODS = {"sort"}
_GROWING_METHODS = {"append", "add", "insert", "appendleft", "setdefault"}
_LAZY_WRAPPERS = {
    "enumerate", "zip", "reversed", "sorted", "list", "tuple", "set", "frozenset", "iter", "map", "filter",
}
_SET_LIKE = "set"
_SEQ_LIKE = "seq"


class _Unknown(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _add(a: Order, b: Order) -> Order:
    return (a[0] + b[0], a[1] + b[1])


def format_order(order: Order) -> str:
    deg, log = order
    if deg == 0 and log == 0:
        return "O(1)"
    parts = []
    if deg == 1:
        parts.append("n")
    elif deg > 1:
        parts.append(f"n^{deg}")
    if log == 1:
        parts.append("log n")
    elif log > 1:
        parts.append(f"log^{log} n")
    return f"O({' '.join(parts)})"


@dataclass
class _Context:
    function: FunctionNode
    class_name: str | None
    container_kinds: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    loop_vars: list[str] = field(default_factory=list)  # targets of the enclosing loops

    def note(self, text: str) -> None:
        if text not in self.notes:
            self.notes.append(text)


class ComplexityEstimator:
    """Estimates complexity for the functions of one module, resolving same-file calls."""

    def __init__(self, tree: ast.Module):
        self._functions: dict[str, FunctionNode] = {}
        self._methods: dict[tuple[str, str], FunctionNode] = {}
        self._classes: set[str] = set()
        self._module_kinds: dict[str, str] = {}
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._functions[node.name] = node
            elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                kind = _value_kind(node.value)
                if kind:
                    self._module_kinds[node.targets[0].id] = kind
            elif isinstance(node, ast.ClassDef):
                self._classes.add(node.name)
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        self._methods[(node.name, item.name)] = item
        self._owner: dict[int, str | None] = {id(f): None for f in self._functions.values()}
        for (cls, _), method in self._methods.items():
            self._owner[id(method)] = cls
        self._time_cache: dict[int, tuple[Order | None, list[str]]] = {}
        self._space_cache: dict[int, tuple[Order | None, list[str]]] = {}
        self._in_progress: set[int] = set()

    # ------------------------------------------------------------------ public

    def estimate(self, func: FunctionNode, class_name: str | None) -> tuple[ComplexityEstimate, ComplexityEstimate]:
        self._owner.setdefault(id(func), class_name)
        return (
            self._to_estimate(*self._time_of_function(func)),
            self._to_estimate(*self._space_of_function(func)),
        )

    @staticmethod
    def _to_estimate(order: Order | None, reasons: list[str]) -> ComplexityEstimate:
        if order is None:
            return ComplexityEstimate(kind=ValueKind.UNKNOWN, notation=None, reasons=reasons)
        return ComplexityEstimate(kind=ValueKind.ESTIMATED, notation=format_order(order), reasons=reasons)

    # ------------------------------------------------------------- time cost

    def _time_of_function(self, func: FunctionNode) -> tuple[Order | None, list[str]]:
        key = id(func)
        if key in self._time_cache:
            return self._time_cache[key]
        if key in self._in_progress:
            raise _Unknown(f"`{func.name}` is (mutually) recursive; its recurrence is not solved statically.")
        ctx = self._new_context(func)
        self._in_progress.add(key)
        try:
            order = self._stmts_time(func.body, ctx)
            result: tuple[Order | None, list[str]] = (order, [BASE_ASSUMPTION, *ctx.notes])
        except _Unknown as exc:
            result = (None, [exc.reason])
        finally:
            self._in_progress.discard(key)
        self._time_cache[key] = result
        return result

    def _new_context(self, func: FunctionNode) -> _Context:
        ctx = _Context(function=func, class_name=self._owner.get(id(func)), container_kinds=dict(self._module_kinds))
        for arg in [*func.args.posonlyargs, *func.args.args, *func.args.kwonlyargs]:
            kind = _annotation_kind(arg.annotation)
            if kind:
                ctx.container_kinds[arg.arg] = kind
        for node in ast.walk(func):
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                kind = _value_kind(node.value)
                name = node.targets[0].id
                if kind and ctx.container_kinds.get(name, kind) == kind:
                    ctx.container_kinds[name] = kind
                elif name in ctx.container_kinds and kind != ctx.container_kinds[name]:
                    ctx.container_kinds[name] = "mixed"
        return ctx

    def _stmts_time(self, stmts: list[ast.stmt], ctx: _Context) -> Order:
        return max((self._stmt_time(s, ctx) for s in stmts), default=CONST)

    def _stmt_time(self, stmt: ast.stmt, ctx: _Context) -> Order:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return CONST  # defining is O(1); calls to it are analysed at the call site
        if isinstance(stmt, ast.Raise):
            return CONST  # raising ends the function; building the exception is not part of the algorithm
        if isinstance(stmt, ast.While):
            raise _Unknown(f"line {stmt.lineno}: `while` loop; its iteration count cannot be bounded statically.")
        if isinstance(stmt, (ast.For, ast.AsyncFor)):
            factor = self._iteration_factor(stmt.iter, ctx)
            if factor > CONST:
                ctx.note(f"line {stmt.lineno}: loop over `{ast.unparse(stmt.iter)}` (×{format_order(factor)[2:-1]}).")
            targets = sorted(stored_names([stmt.target]))
            ctx.loop_vars.extend(targets)
            try:
                body = _add(factor, self._stmts_time(stmt.body, ctx))
            finally:
                del ctx.loop_vars[len(ctx.loop_vars) - len(targets):]
            return max(self._expr_time(stmt.iter, ctx), body, self._stmts_time(stmt.orelse, ctx))
        cost = CONST
        for child in ast.iter_child_nodes(stmt):
            if isinstance(child, ast.stmt):
                cost = max(cost, self._stmt_time(child, ctx))
            elif isinstance(child, ast.expr):
                cost = max(cost, self._expr_time(child, ctx))
            elif isinstance(child, (ast.excepthandler, ast.match_case)):
                cost = max(cost, self._stmts_time(child.body, ctx))
            elif isinstance(child, ast.withitem):
                cost = max(cost, self._expr_time(child.context_expr, ctx))
        return cost

    def _expr_time(self, expr: ast.AST, ctx: _Context) -> Order:
        if isinstance(expr, ast.Lambda):
            return CONST
        if isinstance(expr, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            factor = CONST
            outer = CONST
            depth = len(ctx.loop_vars)
            try:
                for gen in expr.generators:
                    outer = max(outer, self._expr_time(gen.iter, ctx))
                    factor = _add(factor, self._iteration_factor(gen.iter, ctx))
                    ctx.loop_vars.extend(stored_names([gen.target]))
                elements = [expr.key, expr.value] if isinstance(expr, ast.DictComp) else [expr.elt]
                elements += [cond for gen in expr.generators for cond in gen.ifs]
                inner = max((self._expr_time(e, ctx) for e in elements), default=CONST)
            finally:
                del ctx.loop_vars[depth:]
            return max(outer, _add(factor, inner))
        own = CONST
        if isinstance(expr, ast.Call):
            own = self._call_time(expr, ctx)
        elif isinstance(expr, ast.Compare):
            for op, right in zip(expr.ops, expr.comparators, strict=True):
                if isinstance(op, (ast.In, ast.NotIn)):
                    own = max(own, self._membership_time(right, ctx))
        children = max((self._expr_time(c, ctx) for c in ast.iter_child_nodes(expr) if isinstance(c, ast.expr)),
                       default=CONST)
        return max(own, children)

    def _membership_time(self, container: ast.expr, ctx: _Context) -> Order:
        kind = _value_kind(container)
        if kind is None and isinstance(container, ast.Name):
            kind = ctx.container_kinds.get(container.id)
        if kind == _SET_LIKE:
            return CONST
        if kind == _SEQ_LIKE:
            literal = isinstance(container, (ast.List, ast.Tuple))
            if literal and all(isinstance(e, ast.Constant) for e in container.elts):
                return CONST  # membership in a small literal is bounded by its length
            ctx.note(f"line {container.lineno}: `in {ast.unparse(container)}` scans a sequence (O(n)).")
            return LINEAR
        if isinstance(container, ast.Call) and isinstance(container.func, ast.Attribute) \
                and container.func.attr == "keys":
            return CONST
        raise _Unknown(
            f"line {container.lineno}: membership test on `{ast.unparse(container)}`, whose type "
            "(set/dict vs. list) cannot be determined statically."
        )

    def _call_time(self, call: ast.Call, ctx: _Context) -> Order:
        func = call.func
        if isinstance(func, ast.Name):
            name = func.id
            if name == ctx.function.name and ctx.class_name is None:
                raise _Unknown(f"`{name}` is recursive; its recurrence is not solved statically.")
            if name in _CONSTANT_CALLS:
                if name in {"str", "int", "float", "print"}:
                    ctx.note("Scalar conversions and print are treated as O(1).")
                return CONST
            if name in _MIN_MAX and len(call.args) > 1:
                return CONST
            if name in _LINEAR_CALLS:
                return LINEAR if call.args else CONST
            if name == "sorted":
                return NLOGN
            if name in self._functions:
                return self._callee_time(self._functions[name], name)
            if name in self._classes:
                init = self._methods.get((name, "__init__"))
                if init is None:
                    ctx.note(f"`{name}(...)` has no explicit `__init__`; construction is treated as O(1).")
                    return CONST
                return self._callee_time(init, f"{name}.__init__")
            raise _Unknown(f"line {call.lineno}: calls `{name}`, whose cost is not visible to static analysis.")
        if isinstance(func, ast.Attribute):
            method = func.attr
            receiver = func.value
            if isinstance(receiver, ast.Name) and receiver.id == "self" and ctx.class_name:
                target = self._methods.get((ctx.class_name, method))
                if target is not None:
                    if target is ctx.function:
                        raise _Unknown(f"`{method}` is recursive; its recurrence is not solved statically.")
                    return self._callee_time(target, f"self.{method}")
            if method in _NLOGN_METHODS:
                return NLOGN
            if method == "pop" and call.args and isinstance(call.args[0], ast.Constant) and call.args[0].value == 0:
                ctx.note(f"line {call.lineno}: `.pop(0)` on a list shifts every element (O(n)).")
                return LINEAR
            if method in _LINEAR_METHODS:
                return LINEAR
            if method in _CONSTANT_METHODS:
                if method in _STRING_METHODS:
                    ctx.note("String methods are treated as O(1) relative to n (string length is not modelled).")
                return CONST
            raise _Unknown(
                f"line {call.lineno}: calls `{ast.unparse(func)}`, whose cost is not visible to static analysis."
            )
        raise _Unknown(f"line {call.lineno}: dynamic call `{ast.unparse(func)}`.")

    def _callee_time(self, callee: FunctionNode, label: str) -> Order:
        order, reasons = self._time_of_function(callee)
        if order is None:
            raise _Unknown(f"calls `{label}`, whose complexity is unknown: {reasons[0]}")
        return order

    def _iteration_factor(self, iterable: ast.expr, ctx: _Context) -> Order:
        derived = {n.id for n in ast.walk(iterable) if isinstance(n, ast.Name)} & set(ctx.loop_vars)
        if derived:
            raise _Unknown(
                f"line {iterable.lineno}: inner loop iterates over `{ast.unparse(iterable)}`, which is derived from "
                f"the outer loop variable `{sorted(derived)[0]}`; total work depends on the nested data's shape."
            )
        if isinstance(iterable, ast.Constant):
            return CONST
        if isinstance(iterable, (ast.List, ast.Tuple, ast.Set)):
            if all(isinstance(e, ast.Constant) for e in iterable.elts):
                return CONST
            return LINEAR
        if isinstance(iterable, (ast.Name, ast.Attribute, ast.Subscript)):
            return LINEAR
        if isinstance(iterable, (ast.ListComp, ast.GeneratorExp, ast.SetComp)):
            return LINEAR
        if isinstance(iterable, ast.Call):
            func = iterable.func
            if isinstance(func, ast.Name):
                if func.id == "range":
                    if all(isinstance(a, ast.Constant) for a in iterable.args):
                        return CONST
                    return LINEAR
                if func.id in _LAZY_WRAPPERS and iterable.args:
                    sources = iterable.args[1:] if func.id in {"map", "filter"} else iterable.args
                    return max(self._iteration_factor(a, ctx) for a in sources)
            if isinstance(func, ast.Attribute) and func.attr in {"items", "keys", "values", "split", "splitlines"}:
                return LINEAR
        raise _Unknown(
            f"line {iterable.lineno}: iterates over `{ast.unparse(iterable)}`, "
            "whose size cannot be related to the input."
        )

    # ------------------------------------------------------------ space cost

    def _space_of_function(self, func: FunctionNode) -> tuple[Order | None, list[str]]:
        key = id(func)
        if key in self._space_cache:
            return self._space_cache[key]
        if key in self._in_progress:
            raise _Unknown(f"`{func.name}` is (mutually) recursive; stack depth is not bounded statically.")
        ctx = self._new_context(func)
        self._in_progress.add(key)
        try:
            order = self._space_walk(func.body, CONST, ctx)
            result: tuple[Order | None, list[str]] = (
                order,
                [BASE_ASSUMPTION, SPACE_ASSUMPTION, *ctx.notes],
            )
        except _Unknown as exc:
            result = (None, [exc.reason])
        finally:
            self._in_progress.discard(key)
        self._space_cache[key] = result
        return result

    def _space_walk(self, nodes: list[ast.AST], loop: Order, ctx: _Context) -> Order:
        best = CONST
        for node in nodes:
            best = max(best, self._space_node(node, loop, ctx))
        return best

    def _space_node(self, node: ast.AST, loop: Order, ctx: _Context) -> Order:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.Raise)):
            return CONST
        if isinstance(node, ast.While):
            raise _Unknown(f"line {node.lineno}: `while` loop; allocation count cannot be bounded statically.")
        cost = CONST
        if isinstance(node, (ast.For, ast.AsyncFor)):
            factor = self._iteration_factor(node.iter, ctx)
            targets = sorted(stored_names([node.target]))
            ctx.loop_vars.extend(targets)
            try:
                body = self._space_walk(node.body, _add(loop, factor), ctx)
            finally:
                del ctx.loop_vars[len(ctx.loop_vars) - len(targets):]
            return max(self._space_node(node.iter, loop, ctx), body, self._space_walk(node.orelse, loop, ctx))
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp)):
            size = CONST
            depth = len(ctx.loop_vars)
            try:
                for gen in node.generators:
                    size = _add(size, self._iteration_factor(gen.iter, ctx))
                    ctx.loop_vars.extend(stored_names([gen.target]))
            finally:
                del ctx.loop_vars[depth:]
            cost = size
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                if func.id in {"list", "tuple", "set", "frozenset", "dict", "sorted"} and node.args:
                    cost = LINEAR
                elif func.id in self._functions:
                    cost = self._callee_space(self._functions[func.id], func.id)
                elif func.id in self._classes:
                    init = self._methods.get((func.id, "__init__"))
                    cost = self._callee_space(init, f"{func.id}.__init__") if init else CONST
                elif func.id not in _CONSTANT_CALLS | _LINEAR_CALLS:
                    raise _Unknown(f"line {node.lineno}: calls `{func.id}`, whose allocations are not visible.")
            elif isinstance(func, ast.Attribute):
                if func.attr in _GROWING_METHODS and loop > CONST:
                    ctx.note(f"line {node.lineno}: `.{func.attr}()` inside a loop grows a collection.")
                    cost = loop
                elif func.attr in {"extend", "update"}:
                    cost = _add(loop, LINEAR)
                elif func.attr == "copy":
                    cost = LINEAR
                elif isinstance(func.value, ast.Name) and func.value.id == "self" and ctx.class_name:
                    target = self._methods.get((ctx.class_name, func.attr))
                    if target is not None and target is not ctx.function:
                        cost = self._callee_space(target, f"self.{func.attr}")
        elif isinstance(node, ast.Assign) and loop > CONST:
            for target in node.targets:
                if isinstance(target, ast.Subscript) and root_name(target.value) in ctx.container_kinds:
                    ctx.note(f"line {node.lineno}: item assignment inside a loop may grow a mapping.")
                    cost = loop
        for child in ast.iter_child_nodes(node):
            cost = max(cost, self._space_node(child, loop, ctx))
        return cost

    def _callee_space(self, callee: FunctionNode, label: str) -> Order:
        order, reasons = self._space_of_function(callee)
        if order is None:
            raise _Unknown(f"calls `{label}`, whose space complexity is unknown: {reasons[0]}")
        return order


def _value_kind(value: ast.AST) -> str | None:
    if isinstance(value, (ast.Set, ast.SetComp, ast.Dict, ast.DictComp)):
        return _SET_LIKE
    if isinstance(value, (ast.List, ast.ListComp, ast.Tuple)):
        return _SEQ_LIKE
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return _SEQ_LIKE
    if isinstance(value, ast.Call) and isinstance(value.func, ast.Name):
        if value.func.id in {"set", "frozenset", "dict", "defaultdict", "Counter"}:
            return _SET_LIKE
        if value.func.id in {"list", "tuple", "sorted"}:
            return _SEQ_LIKE
    return None


def _annotation_kind(annotation: ast.AST | None) -> str | None:
    if annotation is None:
        return None
    base = annotation.value if isinstance(annotation, ast.Subscript) else annotation
    name = base.id if isinstance(base, ast.Name) else base.attr if isinstance(base, ast.Attribute) else None
    if name in {"set", "frozenset", "dict", "Set", "FrozenSet", "Dict", "Mapping", "AbstractSet"}:
        return _SET_LIKE
    if name in {"list", "tuple", "str", "List", "Tuple", "Sequence"}:
        return _SEQ_LIKE
    return None
