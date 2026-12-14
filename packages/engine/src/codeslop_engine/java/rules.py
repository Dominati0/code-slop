"""Java implementations of the language-agnostic rules, and the Java-specific rules (CS060, CS061).

Each implementation reuses the rule's id, name, dimension and rationale and only reports what Java semantics
support. Rules whose premise does not hold, or that `javac` already enforces, are not ported (see
docs/rules.md, "Java"):

* CS002 unreachable-code: `javac` rejects a statement after `return`, `throw`, `break` or `continue`.
* CS003 duplicate-expression and CS006 loop-invariant-computation need purity knowledge of method calls that
  one file cannot give (any call may be overridden).
* CS007 single-method-class: one-method classes are how Java spells strategies, commands and callbacks.
* CS011 trivial-wrapper: delegating methods are how Java implements interfaces and keeps APIs stable.
* CS013 bare-except: its premise is Python's; an empty `catch (Exception e) {}` is still reported by CS017.
* CS014 mutable-default-argument: Java has no default arguments.
"""

from __future__ import annotations

from collections.abc import Iterator
from itertools import pairwise
from typing import TYPE_CHECKING

from ..models import Dimension, Severity
from ..rules.base import RuleSpec, define, implements
from ..treesitter import patterns as shared
from . import syntax
from .complexity import LOOP_SYNTAX, declared_kinds
from .syntax import Node, line_of, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

JAVA = ("java",)

#: Names that say an unused variable or an empty `catch` is deliberate (IntelliJ and Error Prone's convention).
_INTENTIONAL = ("ignored", "ignore", "unused", "expected", "tolerated", "acceptable", "optional", "success", "_")


def _short(node: Node | str, limit: int = 80) -> str:
    out = " ".join((node if isinstance(node, str) else text(node)).split())
    return out if len(out) <= limit else out[: limit - 3] + "..."


def _modifiers(decl: Node) -> str:
    mods = next((c for c in decl.named_children if c.type == "modifiers"), None)
    return text(mods) if mods is not None else ""


# --------------------------------------------------------------------------------------------- redundancy

def _is_write_only(node: Node) -> bool:
    """The target of a stand-alone assignment or increment statement (`x = …;`, `x++;`)."""
    parent = node.parent
    if parent is None:
        return False
    if parent.type == "assignment_expression":
        if parent.child_by_field_name("left") != node or syntax.operator(parent) != "=":
            return False
    elif parent.type != "update_expression":
        return False
    return parent.parent is not None and parent.parent.type == "expression_statement"


@implements("CS001", *JAVA)
def unused_variable(ctx: TreeRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        func = info.node
        declared: dict[str, Node] = {}
        bindings: set[int] = set()
        for decl, name_node, _ in syntax.local_declarations(func):
            if "@" in _modifiers(decl):
                continue  # `@SuppressWarnings("unused")` and friends
            bindings.add(name_node.id)
            declared.setdefault(text(name_node), name_node)
        if not declared:
            continue
        reads = {text(n) for n in syntax.walk(func) if n.type == "identifier" and n.id not in bindings
                 and not _is_write_only(n)}
        for name, node in sorted(declared.items(), key=lambda item: item[1].start_byte):
            if name in reads or name.lower().startswith(_INTENTIONAL):
                continue
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"Local variable `{name}` is declared but its value is never read.",
                suggestion=f"Remove `{name}`; keep the initialiser only if it has side effects.",
                confidence=0.9,
                evidence=ctx.snippet(node.parent.parent, 1),
                symbol=info.qualified_name,
            )


def _relay(stmt: Node, return_type: str | None) -> tuple[str, Node] | None:
    """`T x = value;` (one declarator, no annotation, type `var` or the method's return type): (x, value)."""
    if stmt.type != "local_variable_declaration" or "@" in _modifiers(stmt):
        return None
    declarators = stmt.children_by_field_name("declarator")
    if len(declarators) != 1:
        return None
    name, value = declarators[0].child_by_field_name("name"), declarators[0].child_by_field_name("value")
    if name is None or value is None or declarators[0].child_by_field_name("dimensions") is not None:
        return None
    declared = " ".join(text(stmt.child_by_field_name("type")).split())
    if declared != "var" and declared != return_type:
        return None  # a different declared type may be the point: a conversion, or a narrower view
    return text(name), value


def _returns(stmt: Node, name: str) -> bool:
    if stmt.type != "return_statement":
        return False
    values = [c for c in stmt.named_children if c.type not in syntax.COMMENT_TYPES]
    return len(values) == 1 and values[0].type == "identifier" and text(values[0]) == name


@implements("CS023", *JAVA)
def redundant_temporary(ctx: TreeRuleContext, spec: RuleSpec):
    """`T x = expr; return x;` where `T` is `var` or the method's return type."""
    for info in ctx.functions:
        if info.node.type != "method_declaration":
            continue
        return_type = " ".join(text(info.node.child_by_field_name("type")).split())
        body = syntax.body_of(info.node)
        blocks = [body, *(n for n in syntax.walk_scope(body) if n.type == "block")]
        for block in blocks:
            for stmt, following in pairwise(syntax.statements(block)):
                relay = _relay(stmt, return_type)
                if relay is None or not _returns(following, relay[0]):
                    continue
                name, value = relay
                if value.start_point[0] != value.end_point[0] or value.type in {"lambda_expression",
                                                                                 "array_initializer"}:
                    continue  # a name for a multi-line value labels it; returning it whole reads worse
                if any(n.type == "identifier" and text(n) == name for n in syntax.walk(value)):
                    continue
                yield ctx.finding(
                    spec, stmt, severity=Severity.LOW,
                    message=f"`{name}` is declared on line {line_of(stmt)} only to be returned on the next line.",
                    suggestion=f"Return the value directly: `return {_short(value, 77)};`.",
                    confidence=0.6, evidence=ctx.snippet(stmt, 1), symbol=info.qualified_name)


# --------------------------------------------------------------------------------------------- structure

@implements("CS004", *JAVA)
def excessive_nesting(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.max_nesting_depth
    for info in ctx.functions:
        body = syntax.body_of(info.node)
        depth, node = syntax.deepest_block(body) if body is not None else (0, None)
        if depth > limit and node is not None:
            line = line_of(node)
            yield ctx.finding(
                spec, node,
                severity=Severity.HIGH if depth > limit + 2 else Severity.MEDIUM,
                message=f"`{info.name}` nests blocks {depth} levels deep (limit {limit}).",
                suggestion="Use guard clauses (early return/continue), or extract the inner block into a private "
                           "method.",
                confidence=1.0,
                evidence=f"deepest block starts on line {line}: {ctx.lines[line - 1].strip()}",
                symbol=info.qualified_name,
            )


@implements("CS005", *JAVA)
def high_complexity(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.max_cyclomatic_complexity
    for info in ctx.functions:
        cc = syntax.cyclomatic_complexity(info.node)
        if cc > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.HIGH if cc > 2 * limit else Severity.MEDIUM,
                message=f"`{info.name}` has cyclomatic complexity {cc} (limit {limit}).",
                suggestion="Split the method by responsibility, replace condition chains with a map or "
                           "polymorphism, or return early to remove branches.",
                confidence=1.0,
                evidence=f"{cc} independent paths through `{info.qualified_name}`",
                symbol=info.qualified_name,
            )


@implements("CS015", *JAVA)
def long_function(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.long_function_lines
    for info in ctx.functions:
        start, end = line_of(info.node), syntax.end_line_of(info.node)
        length = end - start + 1
        if length > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.MEDIUM if length > 2 * limit else Severity.LOW,
                message=f"`{info.name}` is {length} lines long (limit {limit}).",
                suggestion="Extract cohesive steps into smaller, named methods.",
                confidence=1.0,
                evidence=f"lines {start}–{end}",
                symbol=info.qualified_name,
            )


@implements("CS016", *JAVA)
def too_many_parameters(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.max_parameters
    for info in ctx.functions:
        params = syntax.parameters(info.node)
        if len(params) > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.LOW,
                message=f"`{info.name}` takes {len(params)} parameters (limit {limit}).",
                suggestion="Group related parameters into a record or parameter object, or use a builder.",
                confidence=0.9,
                evidence=f"{info.name}({', '.join(_short(p, 40) for p in params)})",
                symbol=info.qualified_name,
            )


# --------------------------------------------------------------------------------------------- simplicity

def _unparen(node: Node | None) -> Node | None:
    while node is not None and node.type == "parenthesized_expression" and node.named_children:
        node = node.named_children[0]
    return node


def _returned_bool(stmt: Node | None) -> bool | None:
    if stmt is None:
        return None
    if stmt.type == "block":
        inner = syntax.statements(stmt)
        stmt = inner[0] if len(inner) == 1 else None
        if stmt is None:
            return None
    if stmt.type != "return_statement":
        return None
    value = next((c for c in stmt.named_children if c.type not in syntax.COMMENT_TYPES), None)
    return value.type == "true" if value is not None and value.type in {"true", "false"} else None


def _negated(cond: Node) -> str:
    shown = _short(cond, 200)
    if cond.type == "binary_expression" and syntax.operator(cond) in {"==", "!=", "<", "<=", ">", ">="}:
        left, right = cond.child_by_field_name("left"), cond.child_by_field_name("right")
        flipped = {"==": "!=", "!=": "==", "<": ">=", "<=": ">", ">": "<=", ">=": "<"}[syntax.operator(cond)]
        return f"{_short(left, 100)} {flipped} {_short(right, 100)}"
    if cond.type in {"identifier", "method_invocation", "field_access", "parenthesized_expression"}:
        return f"!{shown}"
    return f"!({shown})"


@implements("CS012", *JAVA)
def redundant_boolean(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type == "if_statement":
            then = _returned_bool(node.child_by_field_name("consequence"))
            other = _returned_bool(node.child_by_field_name("alternative"))
            cond = _unparen(node.child_by_field_name("condition"))
            if then is None or other is None or then == other or cond is None:
                continue
            value = _short(cond, 200) if then else _negated(cond)
            yield ctx.finding(
                spec, node, severity=Severity.LOW,
                message="An if/else only returns true or false.",
                suggestion=f"Replace the whole statement with `return {value};`.",
                confidence=0.95, evidence=ctx.snippet(node, 4))
        elif node.type == "ternary_expression":
            consequence, alternative = node.child_by_field_name("consequence"), node.child_by_field_name("alternative")
            cond = _unparen(node.child_by_field_name("condition"))
            if consequence is None or alternative is None or cond is None \
                    or {consequence.type, alternative.type} != {"true", "false"}:
                continue
            value = _short(cond, 200) if consequence.type == "true" else _negated(cond)
            yield ctx.finding(
                spec, node, severity=Severity.LOW,
                message=f"`{_short(node)}` spells out a boolean.",
                suggestion=f"Use `{value}`.", confidence=0.9, evidence=_short(node))
        elif node.type == "binary_expression" and syntax.operator(node) in {"==", "!="}:
            left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
            literal = left if left.type in {"true", "false"} else right if right.type in {"true", "false"} else None
            if literal is None or (left.type in {"true", "false"} and right.type in {"true", "false"}):
                continue
            other = right if literal is left else left
            positive = (literal.type == "true") == (syntax.operator(node) == "==")
            value = _short(other) if positive else _negated(other)
            yield ctx.finding(
                spec, node, severity=Severity.LOW,
                message=f"`{_short(node)}` compares a boolean with a boolean literal.",
                suggestion=f"Use `{value}` (for a `Boolean` that may be null, `Boolean.TRUE.equals(...)`).",
                confidence=0.85, evidence=_short(node))


# --------------------------------------------------------------------------------------------- reliability

def _catch_parameter(clause: Node) -> tuple[str, str]:
    """(written parameter, its name) of a `catch` clause."""
    param = next((c for c in clause.named_children if c.type == "catch_formal_parameter"), None)
    if param is None:
        return "", ""
    name = param.child_by_field_name("name")
    return _short(param, 60), text(name) if name is not None else ""


@implements("CS017", *JAVA)
def silenced_exception(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type != "catch_clause":
            continue
        body = node.child_by_field_name("body")
        written, name = _catch_parameter(node)
        if body is None or syntax.statements(body) or name.lower().startswith(_INTENTIONAL):
            continue
        commented = any(c.type in syntax.COMMENT_TYPES for c in body.named_children)
        yield ctx.finding(
            spec, node, severity=Severity.LOW,
            message=f"`catch ({written})` silently ignores the exception.",
            suggestion="Log it, handle it, or rethrow it wrapped; if ignoring it is intended, name the variable "
                       "`ignored` and say why in a comment.",
            confidence=0.5 if commented else 0.8, evidence=ctx.snippet(node, 2))


@implements("CS032", *JAVA)
def useless_catch(ctx: TreeRuleContext, spec: RuleSpec):
    """A `try` whose every `catch` only rethrows what it caught: `catch (E e) { throw e; }`."""
    for node in syntax.walk(ctx.root):
        if node.type not in {"try_statement", "try_with_resources_statement"}:
            continue
        handlers = [c for c in node.named_children if c.type == "catch_clause"]
        if not handlers:
            continue
        rethrowing = True
        for handler in handlers:
            _, name = _catch_parameter(handler)
            body = handler.child_by_field_name("body")
            stmts = syntax.statements(body) if body is not None else []
            thrown = [c for c in stmts[0].named_children if c.type not in syntax.COMMENT_TYPES] \
                if len(stmts) == 1 and stmts[0].type == "throw_statement" else []
            if len(thrown) != 1 or thrown[0].type != "identifier" or text(thrown[0]) != name:
                rethrowing = False
                break
        if not rethrowing:
            continue
        has_finally = any(c.type == "finally_clause" for c in node.named_children)
        if node.type == "try_with_resources_statement" or has_finally:
            suggestion = "Remove the `catch` clause(s) and keep the `try` for its " + (
                "resources." if node.type == "try_with_resources_statement" else "`finally` block.")
        else:
            suggestion = ("Remove the `try`/`catch` and let the exception propagate. To add context, throw a new "
                          "exception with the original as its cause; to recover, handle it.")
        yield ctx.finding(spec, handlers[0], severity=Severity.LOW,
                          message=f"The `try` on line {line_of(node)} only rethrows what it catches.",
                          suggestion=suggestion, confidence=0.9, evidence=ctx.snippet(handlers[0], 2))


# --------------------------------------------------------------------------------------------- efficiency

def _enclosing_loop(node: Node) -> Node | None:
    """The closest loop whose repeated part (body, condition or update) contains ``node``, within the same
    method or lambda."""
    child, current = node, node.parent
    while current is not None:
        if current.type in syntax.LOOP_TYPES:
            repeated = [current.child_by_field_name("body"), *current.children_by_field_name("condition"),
                        *current.children_by_field_name("update")]
            if any(r is not None and r == child for r in repeated):
                return current
        elif current.type in syntax.SCOPE_TYPES:
            return None
        child, current = current, current.parent
    return None


def _function_of(node: Node) -> Node | None:
    return syntax.enclosing(node, syntax.FUNCTION_TYPES)


def _string_locals(func: Node) -> dict[str, Node]:
    """Locals and parameters declared `String` in ``func`` (by declaration node)."""
    out: dict[str, Node] = {}
    for param in syntax.parameters(func):
        if syntax.type_name(syntax.parameter_type(param)) == "String":
            out[syntax.parameter_name(param) or ""] = param
    for decl, name, _ in syntax.local_declarations(func):
        if syntax.type_name(decl.child_by_field_name("type")) == "String":
            out[text(name)] = decl
    return out


@implements("CS010", *JAVA)
def string_concat_in_loop(ctx: TreeRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        strings = _string_locals(info.node)
        if not strings:
            continue
        reported: set[str] = set()
        for node in syntax.walk_scope(info.node):
            if node.type != "assignment_expression":
                continue
            target, op = node.child_by_field_name("left"), syntax.operator(node)
            name = text(target) if target.type == "identifier" else None
            right = node.child_by_field_name("right")
            appends = op == "+=" or (op == "=" and right.type == "binary_expression" and syntax.operator(right) == "+"
                                     and text(right.child_by_field_name("left")) == name)
            if name not in strings or name in reported or not appends:
                continue
            loop = _enclosing_loop(node)
            if loop is None or syntax.is_descendant(strings[name], loop):
                continue  # a string rebuilt inside each iteration does not grow with the loop
            reported.add(name)
            yield ctx.finding(
                spec, node, severity=Severity.MEDIUM,
                message=f"String `{name}` is grown with `{op}` inside the loop on line {line_of(loop)}.",
                suggestion=f"Append to a `StringBuilder` (or collect the parts and `String.join` them) and call "
                           f"`toString()` once after the loop; each `{op}` copies everything built so far.",
                confidence=0.85, evidence=ctx.snippet(node, 1), symbol=info.qualified_name)


_LIST_KINDS = {"list", "linkedlist"}
_SCANS = {"contains", "indexOf", "lastIndexOf"}


def _declaration_of(func: Node, name: str) -> Node | None:
    for decl, name_node, _ in syntax.local_declarations(func):
        if text(name_node) == name:
            return decl
    return None


@implements("CS008", *JAVA)
def list_membership_in_loop(ctx: TreeRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        if info.node.type == "lambda_expression":
            continue
        kinds = declared_kinds(info.node)
        lists = {name for name, kind in kinds.items() if kind in _LIST_KINDS}
        if not lists:
            continue
        for node in syntax.walk(info.node):
            if node.type != "method_invocation" or syntax.method_name(node) not in _SCANS:
                continue
            obj = syntax.receiver(node)
            if obj is None:
                continue
            name = text(obj.child_by_field_name("field")) if obj.type == "field_access" and text(
                obj.child_by_field_name("object")) == "this" else text(obj)
            if name not in lists or len(syntax.arguments(node)) != 1:
                continue
            loop = _enclosing_loop(node)
            declaration = _declaration_of(info.node, name)
            if loop is None or (declaration is not None and syntax.is_descendant(declaration, loop)):
                continue
            if _rebuilt_in(loop, name):
                continue
            method = syntax.method_name(node)
            yield ctx.finding(
                spec, node, severity=Severity.MEDIUM,
                message=f"`{text(obj)}.{method}(…)` scans the list on every iteration of the loop on line "
                        f"{line_of(loop)} (O(n) per lookup).",
                suggestion=(f"Build a `HashSet` from `{text(obj)}` once before the loop and use `contains` (O(1) on "
                            "average)." if method == "contains" else
                            f"Build a `HashMap` from each value of `{text(obj)}` to its position once before the "
                            "loop."),
                confidence=0.75, evidence=_short(node), symbol=info.qualified_name)


def _rebuilt_in(loop: Node, name: str) -> bool:
    """The loop reassigns the list (then it does not grow with the outer data)."""
    for node in syntax.walk(loop):
        if node.type == "assignment_expression" and text(node.child_by_field_name("left")) in {name, f"this.{name}"}:
            return True
    return False


def _index_loop(node: Node) -> tuple[str, str, str] | None:
    """(index, sequence, "array" | "list") for `for (int i = 0; i < xs.length; i++)` / `i < xs.size()`."""
    init, cond = node.child_by_field_name("init"), node.child_by_field_name("condition")
    update = node.child_by_field_name("update")
    if init is None or cond is None or update is None or init.type != "local_variable_declaration":
        return None
    declarators = init.children_by_field_name("declarator")
    if len(declarators) != 1:
        return None
    name, value = declarators[0].child_by_field_name("name"), declarators[0].child_by_field_name("value")
    if name is None or value is None or text(value) != "0":
        return None
    index = text(name)
    if cond.type != "binary_expression" or syntax.operator(cond) != "<" \
            or text(cond.child_by_field_name("left")) != index:
        return None
    if "".join(text(update).split()) not in {f"{index}++", f"++{index}", f"{index}+=1"}:
        return None
    bound = cond.child_by_field_name("right")
    if bound.type == "field_access" and text(bound.child_by_field_name("field")) == "length":
        seq = bound.child_by_field_name("object")
        return (index, text(seq), "array") if seq.type in {"identifier", "field_access"} else None
    if bound.type == "method_invocation" and syntax.method_name(bound) == "size" and not syntax.arguments(bound):
        seq = syntax.receiver(bound)
        return (index, text(seq), "list") if seq is not None and seq.type in {"identifier", "field_access"} else None
    return None


def _is_element_read(use: Node, seq: str, kind: str) -> bool:
    parent = use.parent
    if kind == "array":
        if parent is None or parent.type != "array_access" or parent.child_by_field_name("index") != use \
                or text(parent.child_by_field_name("array")) != seq:
            return False
        outer = parent.parent
        if outer is not None and outer.type == "assignment_expression" and outer.child_by_field_name("left") == parent:
            return False
        return not (outer is not None and outer.type == "update_expression")
    # `xs.get(i)`: the index is the only argument of a `get` on the sequence
    call = parent.parent if parent is not None and parent.type == "argument_list" else None
    return call is not None and call.type == "method_invocation" and syntax.method_name(call) == "get" \
        and len(syntax.arguments(call)) == 1 and syntax.receiver(call) is not None \
        and text(syntax.receiver(call)) == seq


@implements("CS009", *JAVA)
def index_only_loop(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type != "for_statement":
            continue
        match = _index_loop(node)
        if match is None:
            continue
        index, seq, kind = match
        body = node.child_by_field_name("body")
        uses = [n for n in syntax.walk(body) if n.type == "identifier" and text(n) == index] if body else []
        if not uses or not all(_is_element_read(u, seq, kind) for u in uses):
            continue
        element = f"{seq}[{index}]" if kind == "array" else f"{seq}.get({index})"
        yield ctx.finding(
            spec, node, severity=Severity.LOW,
            message=f"The loop uses `{index}` only to read `{element}`.",
            suggestion=f"Use an enhanced for loop: `for (var item : {seq})`; it states the intent and rules out "
                       "off-by-one errors" + (" (and is O(n) on a `LinkedList`, where `get(i)` makes it O(n²))."
                                              if kind == "list" else "."),
            confidence=0.7, evidence=ctx.snippet(node, 1))


# --------------------------------------------------------------------------------------------- patterns

def _local_declaration(stmt: Node) -> tuple[str, Node | None] | None:
    if stmt.type != "local_variable_declaration":
        return None
    declarators = stmt.children_by_field_name("declarator")
    if len(declarators) != 1:
        return None
    return text(declarators[0].child_by_field_name("name")), declarators[0].child_by_field_name("value")


PATTERN_SYNTAX = shared.PatternSyntax(
    loop=LOOP_SYNTAX,
    block_types=frozenset({"block"}),
    function_types=syntax.FUNCTION_TYPES,
    pure_types=frozenset({"identifier", "field_access", "array_access", "decimal_integer_literal", "this",
                          "parenthesized_expression"}),
    literal_types=frozenset({"decimal_integer_literal", "hex_integer_literal", "octal_integer_literal",
                             "binary_integer_literal", "decimal_floating_point_literal", "string_literal",
                             "character_literal", "true", "false", "null_literal"}),
    definition_types=frozenset(syntax.CLASS_TYPES | syntax.METHOD_TYPES | {"field_declaration"}),
    class_types=syntax.CLASS_TYPES,
    nan_checks=lambda expr, language: (f"Double.isNaN({expr})", f"!Double.isNaN({expr})"),
    local_declaration=_local_declaration,
)


@implements("CS018", *JAVA)
def single_iteration_loop(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.single_iteration_loops(ctx, spec, PATTERN_SYNTAX)


@implements("CS019", *JAVA)
def self_comparison(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.self_comparisons(ctx, spec, PATTERN_SYNTAX)


@implements("CS020", *JAVA)
def collapsible_if(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.collapsible_ifs(ctx, spec, PATTERN_SYNTAX)


@implements("CS021", *JAVA)
def banner_comments(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.banner_comments(ctx, spec, PATTERN_SYNTAX)


@implements("CS031", *JAVA)
def placeholder_code(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.placeholder_code(ctx, spec)


# --------------------------------------------------------------------------------------------- CS060

define("CS060", "string-reference-comparison", Dimension.RELIABILITY,
       "A `String` is compared with a string literal using `==` or `!=` (Java).",
       rationale=("`==` on objects compares references, not contents. It happens to work for literals the compiler "
                  "interned, then fails for the same text read from input, built at run time or returned by "
                  "`substring`, so the bug hides in tests and appears in production."))


def _string_literal(node: Node | None) -> bool:
    return node is not None and node.type in {"string_literal", "text_block"}


@implements("CS060", *JAVA)
def string_reference_comparison(ctx: TreeRuleContext, spec: RuleSpec) -> Iterator:
    for node in syntax.walk(ctx.root):
        if node.type != "binary_expression" or syntax.operator(node) not in {"==", "!="}:
            continue
        left, right = _unparen(node.child_by_field_name("left")), _unparen(node.child_by_field_name("right"))
        literal = left if _string_literal(left) else right if _string_literal(right) else None
        if literal is None:
            continue
        other = right if literal is left else left
        if other is None or other.type == "null_literal" or _string_literal(other):
            continue  # `"a" == "b"` compares two constants: odd, but not this bug
        negate = syntax.operator(node) == "!="
        call = f"{_short(literal, 40)}.equals({_short(other, 40)})"
        yield ctx.finding(
            spec, node, severity=Severity.HIGH,
            message=f"`{_short(node)}` compares references, not text: it can be false for equal strings.",
            suggestion=f"Use `{'!' if negate else ''}{call}` (the literal first, so a null `{_short(other, 40)}` "
                       "gives false instead of an exception), or `Objects.equals(a, b)`.",
            confidence=0.95, evidence=_short(node))


# --------------------------------------------------------------------------------------------- CS061

define("CS061", "print-stack-trace-handler", Dimension.RELIABILITY,
       "A `catch` block whose only handling is `e.printStackTrace()` (Java).",
       rationale=("Printing the stack trace to standard error and carrying on is the IDE's generated placeholder: "
                  "the program continues as if the call had worked, and the trace goes to a stream nobody "
                  "collects in a server or a GUI."))

_PRINTS = {"System.out.println", "System.err.println", "System.out.print", "System.err.print",
           "System.out.printf", "System.err.printf"}


def _is_stack_trace_call(stmt: Node, name: str) -> bool:
    if stmt.type != "expression_statement" or not stmt.named_children:
        return False
    call = stmt.named_children[0]
    if call.type != "method_invocation":
        return False
    obj = syntax.receiver(call)
    return syntax.method_name(call) == "printStackTrace" and obj is not None and text(obj) == name \
        and not syntax.arguments(call)


def _is_print(stmt: Node) -> bool:
    if stmt.type != "expression_statement" or not stmt.named_children:
        return False
    call = stmt.named_children[0]
    obj = syntax.receiver(call) if call.type == "method_invocation" else None
    return obj is not None and f"{text(obj)}.{syntax.method_name(call)}" in _PRINTS


@implements("CS061", *JAVA)
def print_stack_trace_handler(ctx: TreeRuleContext, spec: RuleSpec) -> Iterator:
    from ..placeholders import skips_file

    if skips_file(ctx.filename):
        return
    for node in syntax.walk(ctx.root):
        if node.type != "catch_clause":
            continue
        written, name = _catch_parameter(node)
        body = node.child_by_field_name("body")
        stmts = syntax.statements(body) if body is not None else []
        if not stmts or not any(_is_stack_trace_call(s, name) for s in stmts):
            continue
        if not all(_is_stack_trace_call(s, name) or _is_print(s) for s in stmts):
            continue
        func = _function_of(node)
        if func is not None and func.type == "method_declaration" and syntax.function_name(func) == "main":
            continue  # the end of a command-line program: printing the trace is the report
        yield ctx.finding(
            spec, node, severity=Severity.LOW,
            message=f"`catch ({written})` only prints the stack trace and carries on.",
            suggestion="Handle the failure: rethrow it wrapped (`throw new IllegalStateException(\"…\", "
                       f"{name});`), return an error to the caller, or log it with a logger and a message that "
                       "says what failed.",
            confidence=0.7, evidence=ctx.snippet(node, 3))


@implements("CS064", *JAVA)
def elided_code(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.elided_code(ctx, spec)


@implements("CS065", *JAVA)
def placeholder_credential(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.placeholder_credential(ctx, spec)
