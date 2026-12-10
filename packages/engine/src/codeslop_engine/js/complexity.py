"""Conservative static estimation of time and space complexity for JavaScript / TypeScript.

The same contract as the Python estimator (``codeslop_engine.complexity``): it answers "unknown" whenever
static evidence is insufficient — `while` / `do` loops, counted loops whose bound or step it cannot read,
recursion, calls to functions it cannot see, membership tests on values whose type it cannot tell, and
iteration over data derived from an outer loop variable. When it does produce an estimate, the assumptions
it relied on are returned with it. Orders use the Python estimator's ``(degree, log_power)`` representation.

Built-in costs follow the ECMAScript semantics of arrays, strings, ``Set`` and ``Map`` as implemented by
mainstream engines: ``push``/``pop``/``has``/``get``/``set`` are O(1); ``includes``/``indexOf`` on arrays,
``slice``/``concat``/``join``/spread are O(n); ``shift``/``unshift``/``splice`` move the remaining elements
(O(n)); ``sort`` is O(n log n). String length is not modelled, as for Python.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..complexity import BASE_ASSUMPTION, CONST, LINEAR, NLOGN, SPACE_ASSUMPTION, Order, _add, format_order
from ..models import ComplexityEstimate, ValueKind
from . import syntax
from .syntax import JsFunction, Node, text

LOG: Order = (0, 1)

_ARRAY, _SET, _STRING, _OBJECT = "array", "set", "string", "object"

#: Array methods whose callback runs once per element: cost = size of receiver × cost of the callback.
_ITERATING = {"map", "filter", "forEach", "some", "every", "find", "findIndex", "findLast", "findLastIndex",
              "reduce", "reduceRight", "flatMap"}
_SORTING = {"sort", "toSorted"}
#: Methods returning a new array whose size follows the receiver's (for iteration-factor purposes).
_ARRAY_RESULT = {"map", "filter", "slice", "concat", "flat", "flatMap", "toSorted", "toReversed", "reverse", "sort",
                 "keys", "values", "entries", "fill", "with", "toSpliced"}
#: Array-only methods that touch every element.
_LINEAR_METHODS = {"join", "reverse", "toReversed", "fill", "flat", "splice", "toSpliced", "shift", "unshift", "with",
                   "copyWithin"}
_SHIFTING = {"shift", "unshift", "splice"}
_CONSTANT_METHODS = {"push", "pop", "has", "get", "set", "add", "delete", "at", "toString", "toFixed",
                     "valueOf", "next"}
_STRING_METHODS = {"toLowerCase", "toUpperCase", "trim", "trimStart", "trimEnd", "startsWith", "endsWith",
                   "padStart", "padEnd", "replace", "replaceAll", "substring", "substr", "charAt", "charCodeAt",
                   "codePointAt", "localeCompare", "split", "repeat", "match", "test", "normalize"}
#: Methods strings and arrays share: O(n) on an array, O(1) relative to n on a string (length not modelled),
#: so the receiver's type must be known.
_SHARED = {"includes", "indexOf", "lastIndexOf", "slice", "concat"}
_GROWING = {"push", "unshift", "add", "set"}
#: Global functions and namespaces treated as O(1) in n.
_CONSTANT_GLOBALS = {"Number", "String", "Boolean", "parseInt", "parseFloat", "isNaN", "isFinite", "Symbol",
                     "BigInt", "Error", "TypeError", "RangeError"}
_CONSTANT_NAMESPACES = {"Math", "Number", "console", "Date", "Symbol"}
_LINEAR_STATICS = {("Object", "keys"), ("Object", "values"), ("Object", "entries"), ("Object", "assign"),
                   ("Object", "fromEntries"), ("Array", "from"), ("Array", "of"), ("JSON", "stringify"),
                   ("JSON", "parse"), ("structuredClone", "")}
_CONSTANT_STATICS = {("Array", "isArray"), ("Object", "is"), ("Object", "freeze"), ("Object", "create"),
                     ("Number", "isInteger"), ("Number", "isFinite"), ("Number", "isNaN")}
_CONSTANT_CONSTRUCTORS = {"Error", "TypeError", "RangeError", "Date", "RegExp", "Promise"}
_COLLECTION_CONSTRUCTORS = {"Set", "Map", "WeakSet", "WeakMap"}


class _Unknown(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class _Context:
    function: Node
    class_name: str | None
    kinds: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    loop_vars: list[str] = field(default_factory=list)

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


class JsComplexityEstimator:
    """Estimates complexity for the functions of one JS/TS file, resolving calls to functions it can see."""

    def __init__(self, root: Node):
        self._functions: dict[str, Node] = {}
        self._methods: dict[tuple[str, str], Node] = {}
        self._classes: set[str] = set()
        self._module_kinds: dict[str, str] = {}
        for stmt in syntax.statements(root):
            node = stmt.child_by_field_name("declaration") if stmt.type == "export_statement" else stmt
            if node is None:
                continue
            if node.type in {"function_declaration", "generator_function_declaration"}:
                self._functions[text(node.child_by_field_name("name"))] = node
            elif node.type in {"lexical_declaration", "variable_declaration"}:
                for decl in (c for c in node.named_children if c.type == "variable_declarator"):
                    name, value = decl.child_by_field_name("name"), decl.child_by_field_name("value")
                    if name.type != "identifier" or value is None:
                        continue
                    if value.type in {"arrow_function", "function_expression", "function"}:
                        self._functions[text(name)] = value
                    elif (kind := _value_kind(value)) is not None:
                        self._module_kinds[text(name)] = kind
            elif node.type in {"class_declaration", "abstract_class_declaration"}:
                cname = text(node.child_by_field_name("name"))
                self._classes.add(cname)
                for member in node.child_by_field_name("body").named_children:
                    if member.type == "method_definition":
                        self._methods[(cname, text(member.child_by_field_name("name")))] = member
        self._time_cache: dict[int, tuple[Order | None, list[str]]] = {}
        self._space_cache: dict[int, tuple[Order | None, list[str]]] = {}
        self._in_progress: set[tuple[str, int]] = set()

    # ------------------------------------------------------------------ public

    def estimate(self, info: JsFunction) -> tuple[ComplexityEstimate, ComplexityEstimate]:
        return (_to_estimate(*self._time_of(info.node, info.class_name)),
                _to_estimate(*self._space_of(info.node, info.class_name)))

    # ------------------------------------------------------------- plumbing

    def _class_of(self, func: Node) -> str | None:
        return next((cls for (cls, _), m in self._methods.items() if m == func), None)

    def _new_context(self, func: Node, class_name: str | None) -> _Context:
        ctx = _Context(function=func, class_name=class_name or self._class_of(func), kinds=dict(self._module_kinds))
        for param in syntax.parameters(func):
            name = syntax.plain_parameter_name(param) or (
                text(param.child_by_field_name("pattern")) if param.type == "optional_parameter" else None)
            kind = _annotation_kind(param.child_by_field_name("type"))
            if name and kind:
                ctx.kinds[name] = kind
        for node in syntax.walk(func):
            if node.type == "variable_declarator" and node.child_by_field_name("name").type == "identifier":
                value = node.child_by_field_name("value")
                kind = _value_kind(value) if value is not None else None
                if kind is None:
                    kind = _annotation_kind(node.child_by_field_name("type"))
                _merge_kind(ctx.kinds, text(node.child_by_field_name("name")), kind)
            elif node.type == "assignment_expression" and node.child_by_field_name("left").type == "identifier":
                name = text(node.child_by_field_name("left"))
                if name in ctx.kinds:
                    _merge_kind(ctx.kinds, name, _value_kind(node.child_by_field_name("right")))
        return ctx

    def _run(self, cache, mode: str, func: Node, class_name: str | None, work, extra: list[str]):
        key = func.id
        if key in cache:
            return cache[key]
        if (mode, key) in self._in_progress:
            raise _Unknown(f"`{syntax.function_name(func) or 'function'}` is (mutually) recursive; "
                           + ("its recurrence is not solved statically." if mode == "time"
                              else "stack depth is not bounded statically."))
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

    # ------------------------------------------------------------- time cost

    def _time_of(self, func: Node, class_name: str | None = None) -> tuple[Order | None, list[str]]:
        return self._run(self._time_cache, "time", func, class_name,
                         lambda f, ctx: self._body_time(f, ctx), [])

    def _body_time(self, func: Node, ctx: _Context) -> Order:
        body = syntax.body_of(func)
        return self._time(body, ctx) if body is not None else CONST

    def _children_time(self, node: Node, ctx: _Context) -> Order:
        return max((self._time(c, ctx) for c in node.named_children), default=CONST)

    def _time(self, node: Node, ctx: _Context) -> Order:
        kind = node.type
        if kind in syntax.SCOPE_TYPES or kind in {"throw_statement", "comment", "type_annotation",
                                                  "type_alias_declaration", "interface_declaration"}:
            return CONST  # defining is O(1); a call is analysed at its call site; throwing ends the function
        if kind in {"while_statement", "do_statement"}:
            raise _Unknown(f"line {_line(node)}: `{kind.split('_')[0]}` loop; its iteration count cannot be "
                           "bounded statically.")
        if kind == "for_statement":
            index, factor = self._counted_loop(node, ctx)
            header = max((self._time(c, ctx) for c in (node.child_by_field_name("initializer"),
                                                        node.child_by_field_name("increment")) if c is not None),
                         default=CONST)
            return max(header, self._loop_body_time(node, [index], factor, ctx))
        if kind == "for_in_statement":
            right = node.child_by_field_name("right")
            factor = self._for_in_factor(node, ctx)
            outer = self._time(right, ctx)
            return max(outer, self._loop_body_time(node, _pattern_names(node.child_by_field_name("left")),
                                                   factor, ctx))
        if kind == "call_expression":
            return max(self._call_time(node, ctx), self._children_time(node, ctx))
        if kind == "new_expression":
            return max(self._new_time(node, ctx), self._children_time(node, ctx))
        if kind == "spread_element":
            ctx.note(f"line {_line(node)}: spread `{_short(node)}` copies every element (O(n)).")
            return max(LINEAR, self._children_time(node, ctx))
        if kind == "binary_expression" and syntax.operator(node) == "in":
            return self._children_time(node, ctx)  # property lookup on an object: O(1)
        return self._children_time(node, ctx)

    def _loop_body_time(self, loop: Node, names: list[str], factor: Order, ctx: _Context) -> Order:
        if factor > CONST:
            ctx.note(f"line {_line(loop)}: loop `{_short(_loop_header(loop))}` (×{_factor_label(factor)}).")
        names = names + _declared_in(loop.child_by_field_name("body"))
        ctx.loop_vars.extend(names)
        try:
            return _add(factor, self._time(loop.child_by_field_name("body"), ctx))
        finally:
            del ctx.loop_vars[len(ctx.loop_vars) - len(names):]

    def _counted_loop(self, loop: Node, ctx: _Context) -> tuple[str, Order]:
        """(index name, iteration factor) of `for (let i = a; i < b; i++)`-style loops, else unknown."""
        header = f"line {_line(loop)}: `{_short(_loop_header(loop))}`"
        init = loop.child_by_field_name("initializer")
        conditions = [c for c in loop.children_by_field_name("condition") if c.type != ";"]
        cond = next((c for c in conditions if c.is_named and c.type != "empty_statement"), None)
        update = loop.child_by_field_name("increment")
        if init is None or cond is None or update is None:
            raise _Unknown(f"{header}: a counted loop without a full header cannot be bounded statically.")
        index, start = _loop_start(init)
        if index is None:
            raise _Unknown(f"{header}: the loop index cannot be identified.")
        step = _step_direction(update, index)
        if step is None:
            raise _Unknown(f"{header}: the loop step is not a constant increment, decrement or scaling.")
        if cond.type != "binary_expression" or text(cond.child_by_field_name("left")) != index:
            raise _Unknown(f"{header}: the loop condition is not a plain bound on `{index}`.")
        op = syntax.operator(cond)
        bound = cond.child_by_field_name("right")
        growing = step in {"add", "mul"}
        if (growing and op not in {"<", "<="}) or (not growing and op not in {">", ">="}):
            raise _Unknown(f"{header}: the loop condition does not bound the step's direction.")
        size_expr = bound if growing else start
        self._reject_derived(size_expr, header, ctx)
        self._reject_derived(start if growing else bound, header, ctx)
        if _assigns(loop.child_by_field_name("body"), index):
            raise _Unknown(f"{header}: `{index}` is also changed inside the loop body.")
        size = _size_order(size_expr)
        if size is None:
            raise _Unknown(f"{header}: the bound `{_short(size_expr)}` cannot be related to the input size.")
        if size == CONST:
            return index, CONST
        if step in {"mul", "div"}:
            ctx.note(f"{header}: the index is scaled by a constant each step, so it runs O(log n) times.")
            return index, LOG
        return index, LINEAR

    def _reject_derived(self, expr: Node | None, header: str, ctx: _Context) -> None:
        if expr is None:
            return
        names = {text(n) for n in [expr, *syntax.walk(expr)] if n.type == "identifier"}
        derived = sorted(names & set(ctx.loop_vars))
        if derived:
            raise _Unknown(f"{header}: the bound depends on the outer loop variable `{derived[0]}`; total work "
                           "depends on the data's shape.")

    def _for_in_factor(self, loop: Node, ctx: _Context) -> Order:
        right = loop.child_by_field_name("right")
        is_of = any(c.type == "of" for c in loop.children)
        if not is_of:
            self._reject_derived(right, f"line {_line(loop)}: `for...in` over `{_short(right)}`", ctx)
            ctx.note(f"line {_line(loop)}: `for...in` visits the object's keys (assumed at most n).")
            return LINEAR
        return self._iteration_factor(right, ctx)

    def _iteration_factor(self, iterable: Node, ctx: _Context) -> Order:
        """How many times iterating ``iterable`` repeats, relative to n."""
        label = f"line {_line(iterable)}: iterates over `{_short(iterable)}`"
        if iterable.type == "parenthesized_expression":
            return self._iteration_factor(iterable.named_children[0], ctx)
        derived = {text(n) for n in [iterable, *syntax.walk(iterable)] if n.type == "identifier"} \
            & set(ctx.loop_vars)
        if derived:
            raise _Unknown(f"{label}, which is derived from the outer loop variable `{sorted(derived)[0]}`; total "
                           "work depends on the nested data's shape.")
        kind = iterable.type
        if kind in {"string", "number"}:
            return CONST
        if kind == "array":
            elements = [e for e in iterable.named_children if e.type != "comment"]
            if all(e.type in {"string", "number", "true", "false", "null"} for e in elements):
                return CONST
            return LINEAR
        if kind in {"identifier", "member_expression", "subscript_expression"}:
            return LINEAR
        if kind == "call_expression":
            callee = iterable.child_by_field_name("function")
            if callee.type == "member_expression":
                obj, prop = callee.child_by_field_name("object"), text(callee.child_by_field_name("property"))
                if (text(obj), prop) in _LINEAR_STATICS or prop == "split":
                    return LINEAR
                if prop in _ARRAY_RESULT:
                    return self._iteration_factor(obj, ctx)
        if kind == "await_expression":
            raise _Unknown(f"{label}, an awaited value whose size cannot be related to the input.")
        raise _Unknown(f"{label}, whose size cannot be related to the input.")

    def _call_time(self, call: Node, ctx: _Context) -> Order:
        callee = call.child_by_field_name("function")
        label = f"line {_line(call)}: calls `{_short(callee)}`"
        if callee.type == "identifier":
            name = text(callee)
            if name in _CONSTANT_GLOBALS:
                return CONST
            if name == "structuredClone":
                return LINEAR
            if name in self._functions:
                return self._callee_time(self._functions[name], name, ctx)
            raise _Unknown(f"{label}, whose cost is not visible to static analysis.")
        if callee.type != "member_expression":
            raise _Unknown(f"line {_line(call)}: dynamic call `{_short(callee)}`.")
        obj, prop_node = callee.child_by_field_name("object"), callee.child_by_field_name("property")
        method, receiver = text(prop_node), text(obj)
        if obj.type == "this" and ctx.class_name and (ctx.class_name, method) in self._methods:
            target = self._methods[(ctx.class_name, method)]
            if target == ctx.function:
                raise _Unknown(f"`{method}` is recursive; its recurrence is not solved statically.")
            return self._callee_time(target, f"this.{method}", ctx, ctx.class_name)
        if (receiver, method) in _CONSTANT_STATICS:
            return CONST
        if (receiver, method) in _LINEAR_STATICS:
            return LINEAR
        if receiver in _CONSTANT_NAMESPACES and obj.type == "identifier":
            if receiver == "console":
                ctx.note("Logging (`console.*`) is treated as O(1).")
            return CONST
        args = [a for a in call.child_by_field_name("arguments").named_children if a.type != "comment"]
        if method in _ITERATING:
            factor = self._iteration_factor(obj, ctx)
            each = self._callback_time(args[0], ctx) if args else CONST
            if factor > CONST:
                ctx.note(f"line {_line(call)}: `.{method}()` visits every element of `{_short(obj, 40)}` "
                         f"(×{_factor_label(factor)}).")
            return _add(factor, each)
        if method in _SORTING:
            each = self._callback_time(args[0], ctx) if args else CONST
            ctx.note(f"line {_line(call)}: `.{method}()` sorts (O(n log n)).")
            return _add(NLOGN, each)
        if method in _SHARED:
            return self._shared_method_time(obj, method, call, ctx)
        if method in _LINEAR_METHODS:
            ctx.note(f"line {_line(call)}: `.{method}()` "
                     + ("moves the remaining elements (O(n))." if method in _SHIFTING else "touches every element "
                        "(O(n))."))
            return LINEAR
        if method in _CONSTANT_METHODS:
            return CONST
        if method in _STRING_METHODS:
            ctx.note("String methods are treated as O(1) relative to n (string length is not modelled).")
            return CONST
        raise _Unknown(f"{label}, whose cost is not visible to static analysis.")

    def _callback_time(self, callback: Node, ctx: _Context) -> Order:
        """Cost of one call of a callback passed to an array method."""
        if callback.type in {"arrow_function", "function_expression", "function"}:
            names = [n for p in syntax.parameters(callback) for n in _pattern_names(p)]
            names += _declared_in(syntax.body_of(callback))
            ctx.loop_vars.extend(names)
            try:
                return self._time(syntax.body_of(callback), ctx)
            finally:
                del ctx.loop_vars[len(ctx.loop_vars) - len(names):]
        if callback.type == "identifier" and text(callback) in self._functions:
            order = self._callee_time(self._functions[text(callback)], text(callback), ctx)
            if order > CONST:
                raise _Unknown(f"line {_line(callback)}: callback `{text(callback)}` is {format_order(order)} in the "
                               "size of each element, so total work depends on the nested data's shape.")
            return order
        raise _Unknown(f"line {_line(callback)}: callback `{_short(callback)}` is not visible to static analysis.")

    def _shared_method_time(self, obj: Node, method: str, call: Node, ctx: _Context) -> Order:
        kind = _value_kind(obj)
        if kind is None and obj.type == "identifier":
            kind = ctx.kinds.get(text(obj))
        if kind == _STRING:
            ctx.note("String methods are treated as O(1) relative to n (string length is not modelled).")
            return CONST
        if kind == _ARRAY:
            if obj.type == "array" and all(e.type in {"string", "number"} for e in obj.named_children):
                return CONST  # a small literal is bounded by its length
            verb = "scans" if method in {"includes", "indexOf", "lastIndexOf"} else "copies"
            ctx.note(f"line {_line(call)}: `{_short(call)}` {verb} an array (O(n)).")
            return LINEAR
        raise _Unknown(f"line {_line(call)}: `.{method}()` on `{_short(obj)}`, whose type (array or string) "
                       "cannot be determined statically.")

    def _new_time(self, node: Node, ctx: _Context) -> Order:
        ctor = node.child_by_field_name("constructor")
        name = text(ctor)
        args = node.child_by_field_name("arguments")
        has_args = args is not None and any(a.type != "comment" for a in args.named_children)
        if name in _COLLECTION_CONSTRUCTORS or name == "Array":
            return LINEAR if has_args else CONST
        if name in _CONSTANT_CONSTRUCTORS:
            return CONST
        if name in self._classes:
            init = self._methods.get((name, "constructor"))
            if init is None:
                ctx.note(f"`new {name}()` has no explicit constructor; construction is treated as O(1).")
                return CONST
            return self._callee_time(init, f"{name}.constructor", ctx, name)
        raise _Unknown(f"line {_line(node)}: constructs `{name}`, whose cost is not visible to static analysis.")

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
        if kind in syntax.SCOPE_TYPES or kind in {"throw_statement", "comment"}:
            return CONST
        if kind in {"while_statement", "do_statement"}:
            raise _Unknown(f"line {_line(node)}: `{kind.split('_')[0]}` loop; allocation count cannot be bounded "
                           "statically.")
        if kind == "for_statement":
            index, factor = self._counted_loop(node, ctx)
            return self._loop_space(node, [index], _add(loop, factor), loop, ctx)
        if kind == "for_in_statement":
            factor = self._for_in_factor(node, ctx)
            names = _pattern_names(node.child_by_field_name("left"))
            return max(self._space(node.child_by_field_name("right"), loop, ctx),
                       self._loop_space(node, names, _add(loop, factor), loop, ctx))
        cost = CONST
        if kind == "call_expression":
            cost = self._call_space(node, loop, ctx)
        elif kind == "new_expression":
            cost = self._new_space(node, ctx)
        elif kind == "spread_element":
            cost = LINEAR
        elif kind == "assignment_expression" and loop > CONST:
            left = node.child_by_field_name("left")
            if left.type == "subscript_expression":
                root = left.child_by_field_name("object")
                if root.type == "identifier" and text(root) in ctx.kinds:
                    ctx.note(f"line {_line(node)}: item assignment inside a loop may grow `{text(root)}`.")
                    cost = loop
        return max(cost, self._space_children(node, loop, ctx))

    def _loop_space(self, loop_node: Node, names: list[str], inner: Order, outer: Order, ctx: _Context) -> Order:
        names = names + _declared_in(loop_node.child_by_field_name("body"))
        ctx.loop_vars.extend(names)
        try:
            return self._space(loop_node.child_by_field_name("body"), inner, ctx)
        finally:
            del ctx.loop_vars[len(ctx.loop_vars) - len(names):]

    def _call_space(self, call: Node, loop: Order, ctx: _Context) -> Order:
        callee = call.child_by_field_name("function")
        args = [a for a in call.child_by_field_name("arguments").named_children if a.type != "comment"]
        if callee.type == "identifier":
            name = text(callee)
            if name in self._functions:
                return self._callee_space(self._functions[name], name, ctx)
            if name == "structuredClone":
                return LINEAR
            if name in _CONSTANT_GLOBALS:
                return CONST
            raise _Unknown(f"line {_line(call)}: calls `{name}`, whose allocations are not visible.")
        if callee.type != "member_expression":
            return CONST
        obj, method = callee.child_by_field_name("object"), text(callee.child_by_field_name("property"))
        if obj.type == "this" and ctx.class_name and (ctx.class_name, method) in self._methods:
            target = self._methods[(ctx.class_name, method)]
            return CONST if target == ctx.function else self._callee_space(target, f"this.{method}", ctx,
                                                                            ctx.class_name)
        if (text(obj), method) in _LINEAR_STATICS:
            return LINEAR
        if method in _ITERATING or method in _SORTING:
            factor = self._iteration_factor(obj, ctx) if method in _ITERATING else LINEAR
            each = self._callback_space(args[0], _add(loop, factor), ctx) if args else CONST
            result = LINEAR if method in {"map", "filter", "flatMap", "toSorted"} else CONST
            return max(result, each)
        if method in _GROWING and loop > CONST:
            ctx.note(f"line {_line(call)}: `.{method}()` inside a loop grows a collection.")
            spread = any(a.type == "spread_element" for a in args)
            return _add(loop, LINEAR) if spread else loop
        if method in {"flat", "toReversed", "toSpliced", "with"}:
            return LINEAR
        if method in {"slice", "concat"}:
            kind = _value_kind(obj) or (ctx.kinds.get(text(obj)) if obj.type == "identifier" else None)
            if kind == _ARRAY:
                return LINEAR
            if kind != _STRING:
                raise _Unknown(f"line {_line(call)}: `.{method}()` on `{_short(obj)}`, whose type (array or string) "
                               "cannot be determined statically.")
        return CONST

    def _callback_space(self, callback: Node, loop: Order, ctx: _Context) -> Order:
        if callback.type in {"arrow_function", "function_expression", "function"}:
            names = [n for p in syntax.parameters(callback) for n in _pattern_names(p)]
            names += _declared_in(syntax.body_of(callback))
            ctx.loop_vars.extend(names)
            try:
                return self._space(syntax.body_of(callback), loop, ctx)
            finally:
                del ctx.loop_vars[len(ctx.loop_vars) - len(names):]
        if callback.type == "identifier" and text(callback) in self._functions:
            return self._callee_space(self._functions[text(callback)], text(callback), ctx)
        raise _Unknown(f"line {_line(callback)}: callback `{_short(callback)}` is not visible to static analysis.")

    def _new_space(self, node: Node, ctx: _Context) -> Order:
        name = text(node.child_by_field_name("constructor"))
        args = node.child_by_field_name("arguments")
        has_args = args is not None and any(a.type != "comment" for a in args.named_children)
        if name in _COLLECTION_CONSTRUCTORS or name == "Array":
            return LINEAR if has_args else CONST
        if name in _CONSTANT_CONSTRUCTORS:
            return CONST
        if name in self._classes:
            init = self._methods.get((name, "constructor"))
            return self._callee_space(init, f"{name}.constructor", ctx, name) if init else CONST
        raise _Unknown(f"line {_line(node)}: constructs `{name}`, whose allocations are not visible.")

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


def _value_kind(value: Node) -> str | None:
    kind = value.type
    if kind == "array":
        return _ARRAY
    if kind in {"string", "template_string"}:
        return _STRING
    if kind == "object":
        return _OBJECT
    if kind == "new_expression":
        name = text(value.child_by_field_name("constructor"))
        return _SET if name in _COLLECTION_CONSTRUCTORS else _ARRAY if name == "Array" else None
    if kind == "call_expression":
        callee = value.child_by_field_name("function")
        if callee.type == "member_expression":
            obj, prop = text(callee.child_by_field_name("object")), text(callee.child_by_field_name("property"))
            if (obj, prop) in {("Array", "from"), ("Array", "of"), ("Object", "keys"), ("Object", "values"),
                               ("Object", "entries")}:
                return _ARRAY
            if prop in {"map", "filter", "slice", "concat", "flat", "flatMap", "toSorted", "split"}:
                return _ARRAY
    if kind in {"as_expression", "satisfies_expression", "parenthesized_expression", "non_null_expression"}:
        inner = value.named_children[0] if value.named_children else None
        return _value_kind(inner) if inner is not None else None
    return None


def _annotation_kind(annotation: Node | None) -> str | None:
    """Container kind from a TypeScript annotation: `T[]`, `Array<T>`, `Set<T>`, `Map<K, V>`, `string`."""
    if annotation is None:
        return None
    node = annotation.named_children[0] if annotation.type == "type_annotation" and annotation.named_children \
        else annotation
    if node.type in {"array_type", "tuple_type"}:
        return _ARRAY
    if node.type == "predefined_type" and text(node) == "string":
        return _STRING
    if node.type == "readonly_type" and node.named_children:
        return _annotation_kind(node.named_children[0])
    if node.type == "generic_type":
        name = text(node.child_by_field_name("name"))
        if name in {"Array", "ReadonlyArray"}:
            return _ARRAY
        if name in {"Set", "ReadonlySet", "Map", "ReadonlyMap", "WeakSet", "WeakMap"}:
            return _SET
    return None


def _pattern_names(pattern: Node | None) -> list[str]:
    if pattern is None:
        return []
    nodes = [pattern, *syntax.walk(pattern)]
    return [text(n) for n in nodes if n.type in {"identifier", "shorthand_property_identifier_pattern"}
            and (n.parent is None or n.parent.type != "type_annotation")]


def _loop_header(loop: Node) -> str:
    """The loop's source up to its body, e.g. `for (const x of xs)`."""
    body = loop.child_by_field_name("body")
    end = body.start_byte if body is not None else loop.end_byte
    return loop.text[: end - loop.start_byte].decode("utf-8", "replace").strip()


def _loop_start(init: Node) -> tuple[str | None, Node | None]:
    if init.type in {"lexical_declaration", "variable_declaration"}:
        decls = [c for c in init.named_children if c.type == "variable_declarator"]
        if len(decls) == 1 and decls[0].child_by_field_name("name").type == "identifier":
            return text(decls[0].child_by_field_name("name")), decls[0].child_by_field_name("value")
        return None, None
    expr = init.named_children[0] if init.type == "expression_statement" and init.named_children else init
    if expr.type == "assignment_expression" and expr.child_by_field_name("left").type == "identifier":
        return text(expr.child_by_field_name("left")), expr.child_by_field_name("right")
    return None, None


def _step_direction(update: Node, index: str) -> str | None:
    """'add' / 'sub' for constant steps, 'mul' / 'div' for constant scaling, else None."""
    if update.type == "update_expression":
        target = update.child_by_field_name("argument")
        if text(target) != index:
            return None
        return "add" if "++" in text(update) else "sub"
    if update.type == "augmented_assignment_expression" and text(update.child_by_field_name("left")) == index:
        right = update.child_by_field_name("right")
        if right.type != "number" or float(text(right).replace("_", "") or 0) <= 0:
            return None
        op = syntax.operator(update)
        if op == "+=":
            return "add"
        if op == "-=":
            return "sub"
        if op in {"*=", "<<="} and float(text(right)) >= (1 if op == "<<=" else 2):
            return "mul"
        if op in {"/=", ">>=", ">>>="} and float(text(right)) >= (1 if op != "/=" else 2):
            return "div"
    return None


def _size_order(expr: Node | None) -> Order | None:
    """CONST for numeric literals, LINEAR for sizes built from names, `.length`/`.size` and constants with
    + − / (e.g. `n`, `xs.length - 1`, `n / 2`); None for anything else (calls, products of variables)."""
    if expr is None:
        return None
    if expr.type == "number":
        return CONST
    if expr.type in {"identifier", "member_expression"}:
        if expr.type == "member_expression" and text(expr.child_by_field_name("property")) not in {"length", "size"}:
            return LINEAR if _is_plain_member(expr) else None
        return LINEAR
    if expr.type == "parenthesized_expression" and expr.named_children:
        return _size_order(expr.named_children[0])
    if expr.type == "binary_expression":
        op = syntax.operator(expr)
        left, right = _size_order(expr.child_by_field_name("left")), _size_order(expr.child_by_field_name("right"))
        if left is None or right is None:
            return None
        if op in {"+", "-"}:
            return max(left, right)
        if op in {"/", ">>"} and right == CONST:
            return left
        if op in {"*", "<<"} and CONST in (left, right):
            return max(left, right)
    return None


def _is_plain_member(expr: Node) -> bool:
    """`this.count`, `opts.limit`: a property read with no call inside."""
    return all(n.type in {"identifier", "property_identifier", "this", "member_expression"}
               for n in [expr, *syntax.walk(expr)])


def _declared_in(body: Node | None) -> list[str]:
    """Names declared inside a loop body (not in nested functions): their values may differ per iteration."""
    if body is None:
        return []
    return [n for d in syntax.walk_scope(body) if d.type == "variable_declarator"
            for n in _pattern_names(d.child_by_field_name("name"))]


def _assigns(body: Node | None, name: str) -> bool:
    if body is None:
        return False
    for node in syntax.walk(body):
        if node.type in {"assignment_expression", "augmented_assignment_expression"}:
            if text(node.child_by_field_name("left")) == name:
                return True
        elif node.type == "update_expression" and text(node.child_by_field_name("argument")) == name:
            return True
    return False
