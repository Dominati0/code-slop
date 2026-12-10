"""Rules about structural complexity: nesting, branching, size."""

from __future__ import annotations

import ast

from ..astutil import BLOCK_NODES, SCOPE_NODES, child_blocks, cyclomatic_complexity
from ..models import Dimension, Severity
from .base import RuleContext, RuleSpec, rule


def _deepest_block(stmts: list[ast.stmt], depth: int = 0) -> tuple[int, ast.stmt | None]:
    best: tuple[int, ast.stmt | None] = (depth, None)
    for stmt in stmts:
        if isinstance(stmt, SCOPE_NODES) or not isinstance(stmt, BLOCK_NODES):
            continue
        if depth + 1 > best[0]:
            best = (depth + 1, stmt)
        for block in child_blocks(stmt):
            inner = _deepest_block(block, depth + 1)
            if inner[0] > best[0]:
                best = inner
    return best


@rule("CS004", "excessive-nesting", Dimension.READABILITY,
      "Blocks are nested deeper than the configured limit, which makes control flow hard to follow.",
      rationale=("Each nesting level adds a condition the reader must hold in mind; deep nesting is strongly "
                 "linked to defects."))
def excessive_nesting(ctx: RuleContext, spec: RuleSpec):
    limit = ctx.config.max_nesting_depth
    for info in ctx.functions:
        depth, node = _deepest_block(info.node.body)
        if depth > limit and node is not None:
            yield ctx.finding(
                spec, node,
                severity=Severity.HIGH if depth > limit + 2 else Severity.MEDIUM,
                message=f"`{info.node.name}` nests blocks {depth} levels deep (limit {limit}).",
                suggestion="Use guard clauses (early return/continue), "
                           "or extract the inner block into a helper function.",
                confidence=1.0,
                evidence=f"deepest block starts on line {node.lineno}: {ctx.lines[node.lineno - 1].strip()}",
                symbol=info.qualified_name,
            )


@rule("CS005", "high-cyclomatic-complexity", Dimension.COMPLEXITY,
      "A function has more independent paths than the configured limit.",
      rationale=("Every independent path needs its own test; high complexity makes a function hard to test, "
                 "review and change safely."))
def high_complexity(ctx: RuleContext, spec: RuleSpec):
    limit = ctx.config.max_cyclomatic_complexity
    for info in ctx.functions:
        cc = cyclomatic_complexity(info.node)
        if cc > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.HIGH if cc > 2 * limit else Severity.MEDIUM,
                message=f"`{info.node.name}` has cyclomatic complexity {cc} (limit {limit}).",
                suggestion="Split the function by responsibility, replace condition chains with a lookup table, "
                           "or return early to remove branches.",
                confidence=1.0,
                evidence=f"{cc} independent paths through `{info.qualified_name}`",
                symbol=info.qualified_name,
            )


@rule("CS015", "long-function", Dimension.READABILITY,
      "A function is longer than the configured number of lines.",
      rationale="Long functions usually do several jobs; they are harder to name, test and reuse.")
def long_function(ctx: RuleContext, spec: RuleSpec):
    limit = ctx.config.long_function_lines
    for info in ctx.functions:
        node = info.node
        length = (node.end_lineno or node.lineno) - node.lineno + 1
        if length > limit:
            yield ctx.finding(
                spec, node,
                severity=Severity.MEDIUM if length > 2 * limit else Severity.LOW,
                message=f"`{node.name}` is {length} lines long (limit {limit}).",
                suggestion="Extract cohesive steps into smaller, named functions.",
                confidence=1.0,
                evidence=f"lines {node.lineno}–{node.end_lineno}",
                symbol=info.qualified_name,
            )


@rule("CS016", "too-many-parameters", Dimension.SIMPLICITY,
      "A function takes more parameters than the configured limit.",
      rationale="Many parameters make calls error-prone and often mean the function has more than one responsibility.")
def too_many_parameters(ctx: RuleContext, spec: RuleSpec):
    limit = ctx.config.max_parameters
    for info in ctx.functions:
        args = info.node.args
        names = [a.arg for a in [*args.posonlyargs, *args.args, *args.kwonlyargs]]
        if info.class_name and names and names[0] in {"self", "cls"}:
            names = names[1:]
        if len(names) > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.LOW,
                message=f"`{info.node.name}` takes {len(names)} parameters (limit {limit}).",
                suggestion="Group related parameters into a dataclass, or split the function.",
                confidence=0.9,
                evidence=f"def {info.node.name}({', '.join(names)})",
                symbol=info.qualified_name,
            )
