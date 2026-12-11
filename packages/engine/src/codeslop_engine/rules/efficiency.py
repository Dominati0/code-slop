"""Rules for avoidable work inside loops."""

from __future__ import annotations

import ast

from ..astutil import SCOPE_NODES, mutated_names, stored_names, walk_scope
from ..models import Dimension, Severity
from .base import RuleContext, RuleSpec, rule

_LINEAR_PURE_CALLS = {"sorted", "sum", "min", "max", "set", "list", "tuple", "any", "all", "frozenset", "dict"}
_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def _scope_of(ctx: RuleContext, node: ast.AST) -> ast.AST:
    for ancestor in ctx.ancestors(node):
        if isinstance(ancestor, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Module)):
            return ancestor
    return ctx.tree


def _innermost_loop(ctx: RuleContext, node: ast.AST, include_comprehensions: bool = False) -> ast.AST | None:
    """The closest enclosing loop whose *repeated* part (body, or test for while) contains ``node``."""
    child = node
    in_iter = False  # True when we just climbed out of a comprehension's `iter` expression
    for ancestor in ctx.ancestors(node):
        if isinstance(ancestor, SCOPE_NODES):
            return None
        if isinstance(ancestor, (ast.For, ast.AsyncFor)) and child in ancestor.body:
            return ancestor
        if isinstance(ancestor, ast.While) and (child in ancestor.body or child is ancestor.test):
            return ancestor
        # A comprehension repeats everything except its first generator's iterable.
        if include_comprehensions and isinstance(ancestor, _COMPREHENSIONS) \
                and not (in_iter and child is ancestor.generators[0]):
            return ancestor
        in_iter = isinstance(ancestor, ast.comprehension) and child is ancestor.iter
        child = ancestor
    return None


def _container_kinds(scope: ast.AST) -> dict[str, str]:
    """Map names to 'list' / 'str' / 'other' using every assignment in the scope."""
    kinds: dict[str, str] = {}
    for node in walk_scope(scope):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            value = node.value
            if isinstance(value, (ast.List, ast.ListComp)) or (
                isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == "list"
            ):
                kind = "list"
            elif isinstance(value, ast.Constant) and isinstance(value.value, str):
                kind = "str"
            else:
                kind = "other"
            name = node.targets[0].id
            kinds[name] = kind if kinds.get(name, kind) == kind else "other"
    return kinds


@rule("CS006", "loop-invariant-computation", Dimension.EFFICIENCY,
      "A linear-time call whose inputs do not change inside the loop is recomputed on every iteration.",
      rationale=("Recomputing a linear-time result on every iteration turns an O(n) loop into O(n²) work for no "
                 "benefit."))
def loop_invariant_computation(ctx: RuleContext, spec: RuleSpec):
    seen: set[tuple[int, str]] = set()
    for node in ast.walk(ctx.tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _LINEAR_PURE_CALLS):
            continue
        if not node.args or not all(isinstance(a, (ast.Name, ast.Attribute, ast.Constant)) for a in node.args):
            continue
        loop = _innermost_loop(ctx, node)
        if loop is None:
            continue
        changing = mutated_names(loop.body)
        if isinstance(loop, (ast.For, ast.AsyncFor)):
            changing |= stored_names([loop.target])
        used = {n.id for a in node.args for n in ast.walk(a) if isinstance(n, ast.Name)}
        if not used or used & changing or node.func.id in changing:
            continue
        key = (id(loop), ast.dump(node))
        if key in seen:
            continue
        seen.add(key)
        text = ast.unparse(node)
        yield ctx.finding(
            spec, node,
            severity=Severity.MEDIUM,
            message=f"`{text}` is recomputed on every iteration of the loop on line {loop.lineno}, "
                    "but its inputs do not change inside the loop.",
            suggestion=f"Compute `{text}` once before the loop and reuse the result.",
            confidence=0.85,
            evidence=f"loop on line {loop.lineno}; inputs {', '.join(sorted(used))} are not modified in its body",
        )


#: List methods that scan the whole list, with the suggested replacement (CS008).
_SCANS = {
    "count": "Count everything in one pass before the loop: `counts = collections.Counter({name})`, then "
             "`counts[x]` is O(1).",
    "index": "Build a position map once before the loop (first index of each value): "
             "`pos = {{v: i for i, v in reversed(list(enumerate({name})))}}`, then `pos[x]` is O(1).",
}


@rule("CS008", "list-membership-in-loop", Dimension.EFFICIENCY,
      "A membership test (`x in xs`) or a scan (`xs.count(x)`, `xs.index(x)`) against a list runs inside a loop, "
      "making the loop quadratic.",
      rationale=("Each `in` on a list scans it from the start, so a loop doing lookups becomes quadratic; sets "
                 "answer in O(1) on average."))
def list_membership_in_loop(ctx: RuleContext, spec: RuleSpec):
    kinds_cache: dict[int, dict[str, str]] = {}
    for node in ast.walk(ctx.tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in _SCANS
                and isinstance(node.func.value, ast.Name) and len(node.args) == 1 and not node.keywords):
            name = node.func.value.id
            scope = _scope_of(ctx, node)
            kinds = kinds_cache.setdefault(id(scope), _container_kinds(scope))
            loop = _innermost_loop(ctx, node, include_comprehensions=True)
            if kinds.get(name) != "list" or loop is None or _rebound_in(loop, name) or _mutated_in(loop, name):
                continue  # a list that changes in the loop cannot be counted or indexed once beforehand
            yield ctx.finding(
                spec, node,
                severity=Severity.MEDIUM,
                message=f"`{ast.unparse(node)}` scans the list `{name}` on every iteration (O(n) per call).",
                suggestion=_SCANS[node.func.attr].format(name=name),
                confidence=0.8,
                evidence=f"`{name}` is assigned a list in this scope; the call is inside the loop on line "
                         f"{loop.lineno}",
            )
            continue
        if not isinstance(node, ast.Compare):
            continue
        for op, right in zip(node.ops, node.comparators, strict=True):
            if not isinstance(op, (ast.In, ast.NotIn)):
                continue
            scope = _scope_of(ctx, node)
            kinds = kinds_cache.setdefault(id(scope), _container_kinds(scope))
            is_list = isinstance(right, ast.Name) and kinds.get(right.id) == "list"
            if not is_list:
                continue
            loop = _innermost_loop(ctx, node, include_comprehensions=True)
            if loop is None or _rebound_in(loop, right.id):
                continue  # a list rebuilt on every iteration does not grow with the loop
            yield ctx.finding(
                spec, node,
                severity=Severity.MEDIUM,
                message=f"`{ast.unparse(node)}` scans the list `{right.id}` on every iteration (O(n) per lookup).",
                suggestion=f"If the elements are hashable, build `{right.id}` as a set (or keep a set alongside it) "
                           "for O(1) average lookups.",
                confidence=0.8,
                evidence=f"`{right.id}` is assigned a list in this scope; "
                         f"lookup is inside the loop on line {loop.lineno}",
            )


_MUTATORS = {"append", "extend", "insert", "remove", "pop", "sort", "reverse", "clear"}


def _mutated_in(loop: ast.AST, name: str) -> bool:
    """True when the list ``name`` is changed in place inside ``loop`` (method call, item or slice assignment)."""
    for n in ast.walk(loop):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _MUTATORS
                and isinstance(n.func.value, ast.Name) and n.func.value.id == name):
            return True
        if isinstance(n, ast.Assign | ast.Delete):
            targets = n.targets
        elif isinstance(n, ast.AugAssign):
            targets = [n.target]
        else:
            continue
        for t in targets:
            if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == name:
                return True
            if isinstance(n, ast.AugAssign) and isinstance(t, ast.Name) and t.id == name:
                return True
    return False


def _rebound_in(loop: ast.AST, name: str) -> bool:
    """True when ``name`` is plainly reassigned inside the body of ``loop``."""
    body = getattr(loop, "body", None)
    if not isinstance(body, list):
        return False  # comprehensions have no statement body
    for stmt in body:
        for n in ast.walk(stmt):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []
            if any(isinstance(t, ast.Name) and t.id == name for t in targets):
                return True
    return False


@rule("CS009", "range-len-indexing", Dimension.READABILITY,
      "`for i in range(len(x))` followed by `x[i]` is a manual version of `enumerate`.",
      rationale=("Indexing by position hides the intent and invites off-by-one errors; `enumerate` says exactly "
                 "what is meant."))
def range_len_indexing(ctx: RuleContext, spec: RuleSpec):
    for node in ast.walk(ctx.tree):
        if not isinstance(node, (ast.For, ast.AsyncFor)) or not isinstance(node.target, ast.Name):
            continue
        it = node.iter
        if not (isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range"
                and len(it.args) == 1 and isinstance(it.args[0], ast.Call)
                and isinstance(it.args[0].func, ast.Name) and it.args[0].func.id == "len"
                and len(it.args[0].args) == 1 and isinstance(it.args[0].args[0], (ast.Name, ast.Attribute))):
            continue
        seq_node = it.args[0].args[0]
        seq, seq_dump = ast.unparse(seq_node), ast.dump(seq_node)
        index = node.target.id
        indexed = any(
            isinstance(n, ast.Subscript) and ast.dump(n.value) == seq_dump
            and isinstance(n.slice, ast.Name) and n.slice.id == index
            for stmt in node.body for n in ast.walk(stmt)
        )
        if indexed:
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"Loop indexes `{seq}[{index}]` via `range(len({seq}))`.",
                suggestion=f"Use `for {index}, item in enumerate({seq}):` (or iterate `{seq}` directly "
                           "if the index is not needed).",
                confidence=0.9,
                evidence=ctx.snippet(node, 1),
            )


@rule("CS010", "string-concatenation-in-loop", Dimension.EFFICIENCY,
      "A string is built with `+=` inside a loop.",
      rationale="Strings are immutable, so `+=` may copy the whole string each time; `''.join` builds it once.")
def string_concat_in_loop(ctx: RuleContext, spec: RuleSpec):
    kinds_cache: dict[int, dict[str, str]] = {}
    for node in ast.walk(ctx.tree):
        if not (isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Add) and isinstance(node.target, ast.Name)):
            continue
        scope = _scope_of(ctx, node)
        kinds = kinds_cache.setdefault(id(scope), _container_kinds(scope))
        if kinds.get(node.target.id) != "str" or _innermost_loop(ctx, node) is None:
            continue
        name = node.target.id
        yield ctx.finding(
            spec, node,
            severity=Severity.LOW,
            message=f"String `{name}` is grown with `+=` inside a loop.",
            suggestion="Collect the pieces in a list and call `''.join(parts)` once; repeated concatenation "
                       "can copy the string on every iteration.",
            confidence=0.7,
            evidence=ctx.snippet(node, 1),
        )
