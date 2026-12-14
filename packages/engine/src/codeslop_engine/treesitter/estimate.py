"""A conservative complexity estimator shared by the statically typed Tree-sitter languages (Java, Go).

The same contract as the Python estimator (``codeslop_engine.complexity``): it answers "unknown" whenever
static evidence is insufficient: loops it cannot bound (`while`, Go's condition-only `for`), counted loops
whose bound or step it cannot read, recursion, calls whose cost it does not know, and iteration over data
derived from an outer loop variable. When it produces an estimate, the assumptions it relied on come with it.

Each language supplies an :class:`EstimatorSyntax`: where its loops keep their parts, the cost of the library
calls it knows, and the collection kinds its declarations reveal (`List<T>`, `[]T`, `map[K]V`, ...). Calls to
functions of the same file are followed; anything else is unknown. Space is auxiliary space only: an
allocation sized by n, or a collection grown inside a loop, adds to it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from ..complexity import BASE_ASSUMPTION, CONST, LINEAR, SPACE_ASSUMPTION, Order, _add, format_order
from ..models import ComplexityEstimate, ValueKind
from . import loops
from .metrics import TsFunction
from .nodes import Node, line_of, text, walk

#: What a call costs: an order, or a reason it is unknown.
Cost = Order | str


@dataclass
class EstimateContext:
    function: Node
    owner: str | None
    #: Collection kind of each local and parameter whose declaration reveals it ("list", "set", "map", ...).
    kinds: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    loop_vars: list[str] = field(default_factory=list)
    bounded: list[str] = field(default_factory=list)

    def note(self, line: str) -> None:
        if line not in self.notes:
            self.notes.append(line)


@dataclass(frozen=True)
class EstimatorSyntax:
    loop: loops.LoopSyntax
    #: Nested functions and classes: defining one costs O(1); a call is analysed where it happens.
    scope_types: frozenset[str]
    body_of: Callable[[Node], Node | None]
    #: "counted" for `for (init; cond; update)`, "each" for a for-each / range loop, "unbounded" for a loop
    #: whose iteration count cannot be read (`while`), None for anything else.
    loop_kind: Callable[[Node], str | None]
    #: (names bound per iteration, iterated expression or None for Go's `for range n`... see each_count).
    each_parts: Callable[[Node], tuple[list[str], Node | None]]
    call_types: frozenset[str]
    #: (name, owning class or type) of the function of this file a call may reach, or None (a library call).
    local_callee: Callable[[Node, EstimateContext], tuple[str, str | None] | None]
    #: Cost of a call that is not local: an order, or the reason it is unknown.
    call_cost: Callable[[Node, EstimateContext], Cost]
    #: Collection kinds revealed by a function's parameter and local declarations.
    declared_kinds: Callable[[Node], dict[str, str]]
    #: Iteration count of an iterated expression that is not a plain name (`map.keySet()`, a literal).
    iteration_cost: Callable[[Node, EstimateContext], Cost]
    #: Auxiliary space of one node outside any loop (an allocation sized by n), or None to keep walking.
    allocation: Callable[[Node, EstimateContext], Cost | None]
    #: True for a call that grows a collection by one element (`add`, `put`, `append`).
    grows: Callable[[Node], bool]
    #: Identifier node types (Go's `field_identifier` is not a variable).
    identifier_types: frozenset[str] = frozenset({"identifier"})
    #: Names of the file's compile-time constants (`static final int N = 8;`, Go's `const n = 8`).
    constants: Callable[[Node], set[str]] = lambda root: set()


class _Unknown(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def short(node: Node | str, limit: int = 60) -> str:
    out = " ".join((node if isinstance(node, str) else text(node)).split())
    return out if len(out) <= limit else out[: limit - 1] + "…"


def _label(order: Order) -> str:
    return format_order(order)[2:-1]


def to_estimate(order: Order | None, reasons: list[str]) -> ComplexityEstimate:
    if order is None:
        return ComplexityEstimate(kind=ValueKind.UNKNOWN, notation=None, reasons=reasons)
    return ComplexityEstimate(kind=ValueKind.ESTIMATED, notation=format_order(order), reasons=reasons)


class TreeEstimator:
    """Estimates time and auxiliary space for the functions of one file, following calls within the file."""

    def __init__(self, root: Node, functions: list[TsFunction], syn: EstimatorSyntax):
        self.syn = syn
        self.functions = functions
        self.constants = syn.constants(root)
        self._by_node = {f.node.id: f for f in functions}
        self._time_cache: dict[int, tuple[Order | None, list[str]]] = {}
        self._space_cache: dict[int, tuple[Order | None, list[str]]] = {}
        self._in_progress: set[tuple[str, int]] = set()

    def estimate(self, info: TsFunction) -> tuple[ComplexityEstimate, ComplexityEstimate]:
        time = self._run(self._time_cache, "time", info, self._body_time)
        space = self._run(self._space_cache, "space", info, self._body_space)
        if space[0] is not None:
            space = (space[0], [*space[1][:1], SPACE_ASSUMPTION, *space[1][1:]])
        return to_estimate(*time), to_estimate(*space)

    # ------------------------------------------------------------- plumbing

    def find(self, name: str, owner: str | None) -> TsFunction | None:
        """The one function of this file called ``name`` (preferring ``owner``'s methods), else None."""
        same = [f for f in self.functions if f.name == name and f.class_name == owner]
        if len(same) == 1:
            return same[0]
        anywhere = [f for f in self.functions if f.name == name]
        return anywhere[0] if len(anywhere) == 1 and not same else None

    def _run(self, cache, mode: str, info: TsFunction, work) -> tuple[Order | None, list[str]]:
        key = info.node.id
        if key in cache:
            return cache[key]
        if (mode, key) in self._in_progress:
            raise _Unknown(f"`{info.name}` is (mutually) recursive; "
                           + ("its recurrence is not solved statically." if mode == "time"
                              else "stack depth is not bounded statically."))
        ctx = EstimateContext(function=info.node, owner=info.class_name, kinds=self.syn.declared_kinds(info.node))
        self._in_progress.add((mode, key))
        try:
            order = work(info.node, ctx)
            result: tuple[Order | None, list[str]] = (order, [BASE_ASSUMPTION, *ctx.notes])
        except _Unknown as exc:
            result = (None, [exc.reason])
        finally:
            self._in_progress.discard((mode, key))
        cache[key] = result
        return result

    def _callee(self, call: Node, ctx: EstimateContext) -> TsFunction | None:
        target = self.syn.local_callee(call, ctx)
        return self.find(*target) if target is not None else None

    def _callee_result(self, cache, mode: str, callee: TsFunction, call: Node, work) -> Order:
        order, reasons = self._run(cache, mode, callee, work)
        if order is None:
            raise _Unknown(f"line {line_of(call)}: calls `{callee.name}`, whose {mode} is unknown: "
                           f"{reasons[0] if reasons else ''}".rstrip(": "))
        return order

    # ------------------------------------------------------------- loops

    def _iterations(self, loop: Node, ctx: EstimateContext) -> tuple[list[str], Order]:
        """(names bound per iteration, iteration factor) of a loop, or unknown."""
        kind = self.syn.loop_kind(loop)
        if kind == "unbounded":
            raise _Unknown(f"line {line_of(loop)}: `{short(loops.header_text(loop))}` loop; its iteration count "
                           "cannot be bounded statically.")
        if kind == "counted":
            try:
                index, factor, note = loops.counted_loop(loop, self.syn.loop, ctx.loop_vars, ctx.bounded,
                                                       self.constants)
            except loops.LoopUnknown as exc:
                raise _Unknown(exc.reason) from None
            if note:
                ctx.note(note)
            return [index], factor
        names, iterable = self.syn.each_parts(loop)
        label = f"line {line_of(loop)}: `{short(loops.header_text(loop))}`"
        if iterable is None:
            raise _Unknown(f"{label}: the loop's range cannot be read.")
        derived = {text(n) for n in [iterable, *walk(iterable)] if n.type in self.syn.identifier_types} \
            & set(ctx.loop_vars)
        if derived:
            raise _Unknown(f"{label} iterates over data derived from the outer loop variable "
                           f"`{sorted(derived)[0]}`; total work depends on the nested data's shape.")
        if iterable.type in self.syn.identifier_types or iterable.type in self.syn.loop.member_types:
            if ctx.kinds.get(text(iterable)) in {"channel", "iterator"}:
                raise _Unknown(f"{label} receives from `{short(iterable)}` until it is closed; the count cannot "
                               "be bounded statically.")
            return names, LINEAR
        cost = self.syn.iteration_cost(iterable, ctx)
        if isinstance(cost, str):
            raise _Unknown(f"{label}: {cost}")
        return names, cost

    def _loop_time(self, loop: Node, ctx: EstimateContext) -> Order:
        names, factor = self._iterations(loop, ctx)
        if factor > CONST:
            ctx.note(f"line {line_of(loop)}: loop `{short(loops.header_text(loop))}` (×{_label(factor)}).")
        counted = self.syn.loop_kind(loop) == "counted"
        ctx.loop_vars.extend(names)
        if counted:
            ctx.bounded.extend(names)
        try:
            header = max((self._time(c, ctx) for c in loop.named_children
                          if c != loop.child_by_field_name("body")), default=CONST)
            body = loop.child_by_field_name("body")
            inner = self._time(body, ctx) if body is not None else CONST
            return max(header, _add(factor, inner))
        finally:
            del ctx.loop_vars[len(ctx.loop_vars) - len(names):]
            if counted:
                del ctx.bounded[len(ctx.bounded) - len(names):]

    # ------------------------------------------------------------- time

    def _body_time(self, func: Node, ctx: EstimateContext) -> Order:
        body = self.syn.body_of(func)
        return self._time(body, ctx) if body is not None else CONST

    def _children_time(self, node: Node, ctx: EstimateContext) -> Order:
        return max((self._time(c, ctx) for c in node.named_children), default=CONST)

    def _time(self, node: Node, ctx: EstimateContext) -> Order:
        if node.type in self.syn.scope_types:
            return CONST
        if self.syn.loop_kind(node) is not None:
            return self._loop_time(node, ctx)
        if node.type in self.syn.call_types:
            return max(self._call_time(node, ctx), self._children_time(node, ctx))
        return self._children_time(node, ctx)

    def _call_time(self, call: Node, ctx: EstimateContext) -> Order:
        callee = self._callee(call, ctx)
        if callee is not None:
            return self._callee_result(self._time_cache, "time", callee, call, self._body_time)
        cost = self.syn.call_cost(call, ctx)
        if isinstance(cost, str):
            raise _Unknown(f"line {line_of(call)}: {cost}")
        if cost > CONST:
            ctx.note(f"line {line_of(call)}: `{short(call, 40)}` is {format_order(cost)}.")
        return cost

    # ------------------------------------------------------------- space

    def _body_space(self, func: Node, ctx: EstimateContext) -> Order:
        body = self.syn.body_of(func)
        return self._space(body, CONST, ctx) if body is not None else CONST

    def _space(self, node: Node, loop: Order, ctx: EstimateContext) -> Order:
        """Auxiliary space of ``node``, where ``loop`` is how often the enclosing loops repeat it."""
        if node.type in self.syn.scope_types:
            return CONST
        if self.syn.loop_kind(node) is not None:
            names, factor = self._iterations(node, ctx)
            counted = self.syn.loop_kind(node) == "counted"
            ctx.loop_vars.extend(names)
            if counted:
                ctx.bounded.extend(names)
            try:
                return max((self._space(c, _add(loop, factor), ctx) for c in node.named_children), default=CONST)
            finally:
                del ctx.loop_vars[len(ctx.loop_vars) - len(names):]
                if counted:
                    del ctx.bounded[len(ctx.bounded) - len(names):]
        out = CONST
        if node.type in self.syn.call_types:
            callee = self._callee(node, ctx)
            if callee is not None:
                inner = self._callee_result(self._space_cache, "space", callee, node, self._body_space)
                out = _add(loop, inner) if inner > CONST and loop > CONST else inner
            elif self.syn.grows(node):
                if loop > CONST:
                    ctx.note(f"line {line_of(node)}: `{short(node, 40)}` grows a collection inside a loop "
                             f"(×{_label(loop)}).")
                out = loop
            elif isinstance(cost := self.syn.call_cost(node, ctx), str):
                raise _Unknown(f"line {line_of(node)}: {cost}")
        allocated = self.syn.allocation(node, ctx)
        if isinstance(allocated, str):
            raise _Unknown(f"line {line_of(node)}: {allocated}")
        if allocated is not None:
            if loop > CONST and allocated > CONST:
                raise _Unknown(f"line {line_of(node)}: `{short(node, 40)}` allocates O(n) inside a loop; whether "
                               "the copies are kept cannot be read statically.")
            if allocated > CONST:
                ctx.note(f"line {line_of(node)}: `{short(node, 40)}` allocates {format_order(allocated)}.")
            out = max(out, allocated)
        return max(out, max((self._space(c, loop, ctx) for c in node.named_children), default=CONST))
