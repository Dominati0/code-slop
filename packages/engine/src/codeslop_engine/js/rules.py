"""JavaScript / TypeScript implementations of the language-agnostic rules.

Each implementation reuses the rule's id, name, dimension and rationale from the Python definition and only
reports what the JS/TS semantics support. Rules whose premise does not hold in JavaScript are deliberately
not ported (see docs/rules.md, "JavaScript and TypeScript"):

* CS003 duplicate-expression and CS006 loop-invariant-computation need purity knowledge of calls that a
  static, single-file view of JavaScript cannot provide.
* CS010 string concatenation: modern JS engines build strings with ropes, so `+=` in a loop is not the
  quadratic trap it can be in Python.
* CS013 bare-except: JavaScript has no typed `catch`, so "catches everything" is not a choice there.
* CS014 mutable-default-argument: JavaScript evaluates default parameters on every call.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

from ..models import Severity
from ..rules.base import RuleSpec, implements
from . import syntax
from .syntax import Node, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext as JsRuleContext

JS = ("javascript", "typescript")

_DECLARATIONS = {"lexical_declaration", "variable_declaration"}
_WRITE_PARENTS = {"assignment_expression", "augmented_assignment_expression", "update_expression"}


# --------------------------------------------------------------------------------------------- redundancy

@implements("CS001", *JS)
def unused_variable(ctx: JsRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        func = info.node
        everything = list(syntax.walk(func))
        if any(_is_dynamic_scope(n) for n in everything):
            continue  # eval / with can read any name; nothing is provably unused
        bindings = {n.id for d in everything if d.type == "variable_declarator"
                    for n in _bound_names(d.child_by_field_name("name"))}
        reads = {text(n) for n in everything if n.type in {"identifier", "shorthand_property_identifier"}
                 and n.id not in bindings and not _is_write_only(n)}
        declared: dict[str, tuple[Node, bool]] = {}
        for node in syntax.walk_scope(func):
            if node.type != "variable_declarator":
                continue
            pattern = node.child_by_field_name("name")
            unpacked = pattern.type != "identifier"
            if pattern.type == "object_pattern" and any(c.type == "rest_pattern" for c in pattern.named_children):
                continue  # `const {a, ...rest} = o` names `a` precisely to leave it out of `rest`
            for name_node in _bound_names(pattern):
                name = text(name_node)
                if name not in declared:
                    declared[name] = (name_node, unpacked)
        for name, (node, unpacked) in sorted(declared.items(), key=lambda item: item[1][0].start_byte):
            if name in reads or name.startswith("_"):
                continue
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"Local variable `{name}` is declared but its value is never read.",
                suggestion=(f"Leave `{name}` out of the destructuring pattern (use a hole, `[, b]`, in arrays)."
                            if unpacked else
                            f"Remove `{name}`; keep the right-hand side only if it has side effects."),
                confidence=0.75 if unpacked else 0.9,
                evidence=ctx.snippet(node, 1),
                symbol=info.qualified_name,
            )


def _is_dynamic_scope(node: Node) -> bool:
    if node.type == "with_statement":
        return True
    if node.type == "call_expression":
        fn = node.child_by_field_name("function")
        return fn is not None and fn.type == "identifier" and text(fn) == "eval"
    return False


def _bound_names(pattern: Node) -> Iterator[Node]:
    """Identifiers a declaration pattern binds (not default values or computed keys)."""
    kind = pattern.type
    if kind in {"identifier", "shorthand_property_identifier_pattern"}:
        yield pattern
    elif kind in {"object_pattern", "array_pattern"}:
        for child in pattern.named_children:
            yield from _bound_names(child)
    elif kind == "pair_pattern":
        yield from _bound_names(pattern.child_by_field_name("value"))
    elif kind in {"assignment_pattern", "object_assignment_pattern"}:
        yield from _bound_names(pattern.child_by_field_name("left"))
    elif kind == "rest_pattern":
        for child in pattern.named_children:
            yield from _bound_names(child)


def _is_write_only(node: Node) -> bool:
    """True for the target of a stand-alone assignment, compound assignment or increment statement."""
    parent = node.parent
    if parent is None or parent.type not in _WRITE_PARENTS:
        return False
    target = parent.child_by_field_name("left") or parent.child_by_field_name("argument")
    return target == node and parent.parent is not None and parent.parent.type == "expression_statement"


def _blocks(root: Node) -> Iterator[Node]:
    yield root
    for node in syntax.walk(root):
        if node.type in {"statement_block", "switch_case", "switch_default"}:
            yield node


def _takes_effect_anyway(stmt: Node) -> bool:
    """Hoisted function declarations, `var x;` without initialisers and type-only declarations."""
    if stmt.type in syntax.HOISTED_OR_TYPE_ONLY:
        return True
    return stmt.type == "variable_declaration" and all(
        d.child_by_field_name("value") is None for d in stmt.named_children if d.type == "variable_declarator")


@implements("CS002", *JS)
def unreachable_code(ctx: JsRuleContext, spec: RuleSpec):
    for block in _blocks(ctx.root):
        stmts = syntax.statements(block)
        for index, stmt in enumerate(stmts[:-1]):
            if stmt.type not in syntax.TERMINATOR_TYPES:
                continue
            dead = [s for s in stmts[index + 1:] if not _takes_effect_anyway(s)]
            if dead:
                keyword = stmt.type.removesuffix("_statement")
                line = syntax.line_of(stmt)
                yield ctx.finding(
                    spec, dead[0],
                    severity=Severity.MEDIUM,
                    message=f"{len(dead)} statement(s) after `{keyword}` on line {line} can never execute.",
                    suggestion="Delete the unreachable statements, or move them before the "
                               f"`{keyword}` if they were meant to run.",
                    confidence=1.0,
                    evidence=f"line {line}: {ctx.lines[line - 1].strip()}\n"
                             f"unreachable: lines {syntax.line_of(dead[0])}–{syntax.end_line_of(dead[-1])}",
                )
            break


# --------------------------------------------------------------------------------------------- structure

@implements("CS004", *JS)
def excessive_nesting(ctx: JsRuleContext, spec: RuleSpec):
    limit = ctx.config.max_nesting_depth
    for info in ctx.functions:
        body = syntax.body_of(info.node)
        depth, node = syntax.deepest_block(body)
        if depth > limit and node is not None:
            line = syntax.line_of(node)
            yield ctx.finding(
                spec, node,
                severity=Severity.HIGH if depth > limit + 2 else Severity.MEDIUM,
                message=f"`{info.name}` nests blocks {depth} levels deep (limit {limit}).",
                suggestion="Use guard clauses (early return/continue), "
                           "or extract the inner block into a helper function.",
                confidence=1.0,
                evidence=f"deepest block starts on line {line}: {ctx.lines[line - 1].strip()}",
                symbol=info.qualified_name,
            )


@implements("CS005", *JS)
def high_complexity(ctx: JsRuleContext, spec: RuleSpec):
    limit = ctx.config.max_cyclomatic_complexity
    for info in ctx.functions:
        cc = syntax.cyclomatic_complexity(info.node)
        if cc > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.HIGH if cc > 2 * limit else Severity.MEDIUM,
                message=f"`{info.name}` has cyclomatic complexity {cc} (limit {limit}).",
                suggestion="Split the function by responsibility, replace condition chains with a lookup object, "
                           "or return early to remove branches.",
                confidence=1.0,
                evidence=f"{cc} independent paths through `{info.qualified_name}`",
                symbol=info.qualified_name,
            )


@implements("CS015", *JS)
def long_function(ctx: JsRuleContext, spec: RuleSpec):
    limit = ctx.config.long_function_lines
    for info in ctx.functions:
        start, end = syntax.line_of(info.node), syntax.end_line_of(info.node)
        length = end - start + 1
        if length > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.MEDIUM if length > 2 * limit else Severity.LOW,
                message=f"`{info.name}` is {length} lines long (limit {limit}).",
                suggestion="Extract cohesive steps into smaller, named functions.",
                confidence=1.0,
                evidence=f"lines {start}–{end}",
                symbol=info.qualified_name,
            )


@implements("CS016", *JS)
def too_many_parameters(ctx: JsRuleContext, spec: RuleSpec):
    limit = ctx.config.max_parameters
    for info in ctx.functions:
        params = syntax.parameters(info.node)
        if len(params) > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.LOW,
                message=f"`{info.name}` takes {len(params)} parameters (limit {limit}).",
                suggestion="Pass an options object (destructured in the signature), or split the function.",
                confidence=0.9,
                evidence=f"{info.name}({', '.join(text(p) for p in params)})",
                symbol=info.qualified_name,
            )


# --------------------------------------------------------------------------------------------- simplicity

@implements("CS007", *JS)
def single_method_class(ctx: JsRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type not in {"class_declaration", "abstract_class_declaration"}:
            continue
        if any(c.type in {"class_heritage", "decorator"} for c in node.named_children) \
                or node.type == "abstract_class_declaration":
            continue  # subclasses and implementations may be satisfying an interface
        body = node.child_by_field_name("body")
        members = [m for m in body.named_children if m.type != "comment"] if body is not None else []
        if not members or any(m.type != "method_definition" for m in members):
            continue  # fields, index signatures, static blocks, etc. suggest a richer role
        if any(c.type in {"static", "get", "set", "decorator"} for m in members for c in m.children):
            continue
        names = [text(m.child_by_field_name("name")) for m in members]
        public = [n for n in names if n != "constructor" and not n.startswith(("_", "#"))]
        if "constructor" in names and len(names) == 2 and len(public) == 1:
            cname = text(node.child_by_field_name("name"))
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"Class `{cname}` only has a constructor and `{public[0]}()`.",
                suggestion=f"Consider a plain function that takes the constructor arguments plus the arguments of "
                           f"`{public[0]}()`; a closure can pre-bind configuration if you need it.",
                confidence=0.6,
                evidence=f"class {cname}: methods = {', '.join(names)}",
                symbol=cname,
            )


@implements("CS011", *JS)
def trivial_wrapper(ctx: JsRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        func = info.node
        if func.type == "method_definition" or info.name.startswith("<") or syntax.is_async(func) \
                or syntax.is_generator(func):
            continue
        if func.type != "function_declaration" and (func.parent is None or func.parent.type != "variable_declarator"):
            continue  # object properties and class fields often must be functions (callbacks, deferred lookups)
        call = _single_returned_call(func)
        if call is None:
            continue
        params = syntax.parameters(func)
        names = [syntax.plain_parameter_name(p) for p in params]
        args = [a for a in call.child_by_field_name("arguments").named_children if a.type != "comment"]
        if None in names or len(args) != len(names) or not all(
            a.type == "identifier" and text(a) == n for a, n in zip(args, names, strict=True)
        ):
            continue
        callee = call.child_by_field_name("function")
        if callee.type not in {"identifier", "member_expression"} or "this" in text(callee).split("."):
            continue
        target = text(callee)
        bound = callee.type == "member_expression"
        typed = any(syntax.has_type_annotation(p) for p in params)
        suggestion = (f"Call `{target}` directly. If you need a standalone reference, "
                      f"`{target}.bind({text(callee.child_by_field_name('object'))})` keeps `this`."
                      if bound else
                      f"Call `{target}` directly, or alias it (`const {info.name} = {target}`) "
                      "if the name is part of an API.")
        yield ctx.finding(
            spec, func,
            severity=Severity.LOW,
            message=f"`{info.name}` only forwards its arguments to `{target}`.",
            suggestion=suggestion,
            # A method reference loses `this` without a wrapper, and typed parameters may narrow a signature.
            confidence=0.6 if bound or typed else 0.8,
            evidence=ctx.snippet(func, 3),
            symbol=info.qualified_name,
        )


def _single_returned_call(func: Node) -> Node | None:
    body = syntax.body_of(func)
    if body is None:
        return None
    if body.type == "call_expression":
        return body  # `(a, b) => g(a, b)`
    if body.type != "statement_block":
        return None
    stmts = syntax.statements(body)
    if len(stmts) != 1 or stmts[0].type != "return_statement":
        return None
    value = next((c for c in stmts[0].named_children if c.type != "comment"), None)
    return value if value is not None and value.type == "call_expression" else None


def _returned_bool(stmt: Node | None) -> bool | None:
    """True/False when ``stmt`` is `return true;` / `return false;` (possibly inside a one-statement block)."""
    if stmt is None:
        return None
    if stmt.type == "statement_block":
        inner = syntax.statements(stmt)
        stmt = inner[0] if len(inner) == 1 else None
        if stmt is None:
            return None
    if stmt.type != "return_statement":
        return None
    value = next((c for c in stmt.named_children if c.type != "comment"), None)
    if value is not None and value.type in {"true", "false"}:
        return value.type == "true"
    return None


def _else_body(if_node: Node) -> Node | None:
    alternative = if_node.child_by_field_name("alternative")
    if alternative is None:
        return None
    return next((c for c in alternative.named_children if c.type != "comment"), None)


def _condition_text(node: Node) -> str:
    cond = node.child_by_field_name("condition")
    if cond.type == "parenthesized_expression":
        inner = next((c for c in cond.named_children if c.type != "comment"), cond)
        return text(inner)
    return text(cond)


@implements("CS012", *JS)
def redundant_boolean(ctx: JsRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type == "if_statement":
            then = _returned_bool(node.child_by_field_name("consequence"))
            other = _returned_bool(_else_body(node))
            if then is None or other is None or then == other:
                continue
            condition = _condition_text(node)
            replacement = f"return Boolean({condition})" if then else f"return !({condition})"
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message="An if/else only returns true or false.",
                suggestion=f"Replace the whole statement with `{replacement}` "
                           "(drop `Boolean()` if the condition is already a boolean).",
                confidence=0.95,
                evidence=ctx.snippet(node, 4),
            )
        elif node.type == "ternary_expression":
            consequence, alternative = node.child_by_field_name("consequence"), node.child_by_field_name("alternative")
            kinds = {consequence.type, alternative.type}
            if kinds == {"true", "false"}:
                condition = _condition_text(node)
                replacement = f"Boolean({condition})" if consequence.type == "true" else f"!({condition})"
                yield ctx.finding(
                    spec, node,
                    severity=Severity.LOW,
                    message=f"`{text(node)}` spells out a boolean conversion.",
                    suggestion=f"Use `{replacement}` (or the condition itself if it is already a boolean).",
                    confidence=0.9,
                    evidence=text(node),
                )
        # `x === true` is not redundant in JavaScript: strict equality is also a type check.


# --------------------------------------------------------------------------------------------- reliability

@implements("CS017", *JS)
def silenced_exception(ctx: JsRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type == "catch_clause":
            body = node.child_by_field_name("body")
            label = "`catch` block"
        elif node.type in {"arrow_function", "function_expression", "function"} and _is_promise_catch_callback(node):
            body = syntax.body_of(node)
            label = "`.catch()` callback"
        else:
            continue
        if body is None or body.type != "statement_block" or syntax.statements(body):
            continue
        commented = any(c.type == "comment" for c in body.named_children)
        yield ctx.finding(
            spec, node,
            severity=Severity.LOW,
            message=f"{label} silently ignores the error.",
            suggestion="Log the error or handle it; if ignoring it is intended, say why in a comment.",
            # A comment inside the empty block usually documents a deliberate choice.
            confidence=0.5 if commented else 0.8,
            evidence=ctx.snippet(node, 2),
        )


def _is_promise_catch_callback(func: Node) -> bool:
    args = func.parent
    if args is None or args.type != "arguments":
        return False
    call = args.parent
    callee = call.child_by_field_name("function") if call is not None else None
    if callee is None or callee.type != "member_expression":
        return False
    return text(callee.child_by_field_name("property")) == "catch"


# --------------------------------------------------------------------------------------------- efficiency

def _loop_body_containing(node: Node) -> Node | None:
    """The closest enclosing loop whose repeated part contains ``node``: a loop statement's body (and a
    loop's condition), or the callback of an iterating array method. Stops at other function boundaries."""
    child = node
    current = node.parent
    while current is not None:
        kind = current.type
        if kind in syntax.LOOP_TYPES:
            repeated = [current.child_by_field_name("body")]
            if kind in {"while_statement", "do_statement"}:
                repeated.append(current.child_by_field_name("condition"))
            if kind == "for_statement":
                repeated += [*current.children_by_field_name("condition"), current.child_by_field_name("increment")]
            if any(r is not None and r == child for r in repeated):
                return current
        elif kind in syntax.FUNCTION_TYPES:
            return current if _is_iteration_callback(current) else None
        elif kind in syntax.CLASS_TYPES:
            return None
        child, current = current, current.parent
    return None


def _is_iteration_callback(func: Node) -> bool:
    args = func.parent
    if args is None or args.type != "arguments":
        return False
    callee = args.parent.child_by_field_name("function")
    return callee is not None and callee.type == "member_expression" \
        and text(callee.child_by_field_name("property")) in syntax.ITERATING_METHODS


def _array_declarations(scope: Node) -> dict[str, tuple[str, Node]]:
    """Map names declared in ``scope`` (not nested functions) to ('array' | 'other', declarator)."""
    kinds: dict[str, tuple[str, Node]] = {}
    for node in syntax.walk_scope(scope):
        if node.type == "variable_declarator" and node.child_by_field_name("name").type == "identifier":
            value = node.child_by_field_name("value")
            kind = "array" if value is not None and value.type == "array" else "other"
            kinds[text(node.child_by_field_name("name"))] = (kind, node)
        elif node.type == "assignment_expression" and node.child_by_field_name("left").type == "identifier":
            name = text(node.child_by_field_name("left"))
            value = node.child_by_field_name("right")
            if name in kinds and (value.type != "array" or kinds[name][0] != "array"):
                kinds[name] = ("other", kinds[name][1])
    return kinds


def _declaration_of(name: str, node: Node, cache: dict[int, dict[str, tuple[str, Node]]]):
    """The (kind, declarator) of ``name`` as seen from ``node``: the innermost enclosing scope declaring it."""
    current = node.parent
    while current is not None:
        if current.type in syntax.FUNCTION_TYPES or current.type == "program":
            kinds = cache.setdefault(current.id, _array_declarations(current))
            if name in kinds:
                return kinds[name]
        current = current.parent
    return None


@implements("CS008", *JS)
def list_membership_in_loop(ctx: JsRuleContext, spec: RuleSpec):
    cache: dict[int, dict[str, tuple[str, Node]]] = {}
    for node in syntax.walk(ctx.root):
        if node.type != "call_expression":
            continue
        callee = node.child_by_field_name("function")
        if callee.type != "member_expression":
            continue
        method = text(callee.child_by_field_name("property"))
        target = callee.child_by_field_name("object")
        if method not in {"includes", "indexOf", "lastIndexOf"} or target.type != "identifier":
            continue
        name = text(target)
        declaration = _declaration_of(name, node, cache)
        if declaration is None or declaration[0] != "array":
            continue
        loop = _loop_body_containing(node)
        if loop is None or syntax.is_descendant(declaration[1], loop):
            continue  # an array rebuilt on every iteration does not grow with the loop
        yield ctx.finding(
            spec, node,
            severity=Severity.MEDIUM,
            message=f"`{text(node)}` scans the array `{name}` on every iteration (O(n) per lookup).",
            suggestion=f"Build a `Set` once (`const {name}Set = new Set({name})`) and use `.has()` for O(1) "
                       "average lookups.",
            confidence=0.8,
            evidence=f"`{name}` is assigned an array literal in this scope; "
                     f"lookup is inside the loop on line {syntax.line_of(loop)}",
        )


@implements("CS009", *JS)
def index_only_loop(ctx: JsRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type != "for_statement":
            continue
        match = _counted_loop(node)
        if match is None:
            continue
        index, seq = match
        body = node.child_by_field_name("body")
        uses = [n for n in syntax.walk(body) if n.type == "identifier" and text(n) == index]
        if not uses or not all(_is_read_of_element(u, seq) for u in uses):
            continue
        yield ctx.finding(
            spec, node,
            severity=Severity.LOW,
            message=f"The loop uses `{index}` only to read `{seq}[{index}]`.",
            suggestion=f"Use `for (const item of {seq})`; it states the intent and rules out off-by-one errors.",
            confidence=0.7,  # index loops are sometimes kept on purpose in hot paths
            evidence=ctx.snippet(node, 1),
        )


def _counted_loop(node: Node) -> tuple[str, str] | None:
    """(index, sequence) for `for (let i = 0; i < seq.length; i++)`, else None."""
    init = node.child_by_field_name("initializer")
    conditions = node.children_by_field_name("condition")
    increment = node.child_by_field_name("increment")
    if init is None or init.type not in _DECLARATIONS or not conditions or increment is None:
        return None
    declarators = [c for c in init.named_children if c.type == "variable_declarator"]
    if len(declarators) != 1:
        return None
    name_node, value = declarators[0].child_by_field_name("name"), declarators[0].child_by_field_name("value")
    if name_node.type != "identifier" or value is None or text(value) != "0":
        return None
    index = text(name_node)
    cond = next((c for c in conditions if c.type == "binary_expression"), None)
    if cond is None or syntax.operator(cond) != "<" or text(cond.child_by_field_name("left")) != index:
        return None
    bound = cond.child_by_field_name("right")
    if bound.type != "member_expression" or text(bound.child_by_field_name("property")) != "length":
        return None
    seq = bound.child_by_field_name("object")
    if seq.type not in {"identifier", "member_expression"}:
        return None
    if text(increment) not in {f"{index}++", f"++{index}", f"{index} += 1", f"{index}+=1"}:
        return None
    return index, text(seq)


def _is_read_of_element(use: Node, seq: str) -> bool:
    parent = use.parent
    if parent is None or parent.type != "subscript_expression" or parent.child_by_field_name("index") != use:
        return False
    if text(parent.child_by_field_name("object")) != seq:
        return False
    outer = parent.parent
    if outer is not None and outer.type in _WRITE_PARENTS:
        target = outer.child_by_field_name("left") or outer.child_by_field_name("argument")
        if target == parent:
            return False  # `seq[i] = ...` writes the element; `for...of` cannot do that
    return True
