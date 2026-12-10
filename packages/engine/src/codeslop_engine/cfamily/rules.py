"""C and C++ implementations of the language-agnostic rules.

Each implementation reuses the rule's id, name, dimension and rationale from the Python definition and only
reports what C/C++ semantics support. Files are read without the preprocessor, so the rules stay away from
anything a macro could change. Rules whose premise does not hold are deliberately not ported (see
docs/rules.md, "C and C++"):

* CS003 duplicate-expression and CS006 loop-invariant-computation need purity knowledge of calls (and of
  macros) that a single-file view without the preprocessor cannot provide.
* CS007 single-method-class: function objects with one `operator()` or `run()` are idiomatic C++.
* CS010 string concatenation: `std::string::operator+=` appends in amortised O(1).
* CS011 trivial-wrapper: thin wrappers are how C keeps ABIs and how headers expose inline APIs.
* CS014 mutable-default-argument: C++ evaluates default arguments on every call.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

from ..models import Severity
from ..rules.base import RuleSpec, implements
from . import syntax
from .syntax import Node, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

C_FAMILY = ("c", "cpp")

_WRITE_PARENTS = {"assignment_expression", "update_expression"}
_COMPARISONS = {"==", "!=", "<", "<=", ">", ">=", "&&", "||", "and", "or"}
_SCANNING_ALGORITHMS = {"find", "count"}
_SEQUENCE_TYPES = {"vector", "deque", "list", "forward_list"}


# --------------------------------------------------------------------------------------------- redundancy

def _plain_type(declaration: Node) -> bool:
    """Primitive types without attributes, `extern` or `[[maybe_unused]]`: unused means truly unused."""
    type_node = declaration.child_by_field_name("type")
    if type_node is None or type_node.type not in syntax.PRIMITIVE_TYPES:
        return False
    for child in declaration.children:
        if child.type in {"attribute_declaration", "attribute_specifier", "ms_declspec_modifier"}:
            return False
        if child.type == "storage_class_specifier" and text(child) in {"extern", "register"}:
            return False
    return True


def _declared_names(declaration: Node) -> Iterator[Node]:
    """Names declared by value: a reference (`int& r = a[i]`) writes through to another object."""
    for decl in declaration.children_by_field_name("declarator"):
        if any(n.type == "reference_declarator" for n in [decl, *syntax.walk(decl)]):
            continue
        name = syntax.declared_name(decl)
        if name is not None:
            yield name


def _is_write_only(node: Node) -> bool:
    """True for the target of a stand-alone assignment, compound assignment or increment statement."""
    parent = node.parent
    if parent is None or parent.type not in _WRITE_PARENTS:
        return False
    target = parent.child_by_field_name("left") or parent.child_by_field_name("argument")
    return target == node and parent.parent is not None and parent.parent.type == "expression_statement"


@implements("CS001", *C_FAMILY)
def unused_variable(ctx: TreeRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        func = info.node
        if func.has_error:
            continue  # an unreadable spot (usually a macro) may hide a use
        everything = list(syntax.walk(func))
        if any(n.type in {"gnu_asm_expression", "asm_statement"} for n in everything):
            continue  # inline assembly can read locals by name
        declared: dict[str, Node] = {}
        bindings: set[int] = set()
        for node in syntax.walk_scope(func):
            if node.type != "declaration" or not _plain_type(node):
                continue
            for name_node in _declared_names(node):
                bindings.add(name_node.id)
                declared.setdefault(text(name_node), name_node)
        if not declared:
            continue
        # `T obj(name);` parses as a function declaration whose "parameter" `name` is a type_identifier.
        reads = {text(n) for n in everything if n.type in {"identifier", "type_identifier"}
                 and n.id not in bindings and not _is_write_only(n)}
        for name, node in sorted(declared.items(), key=lambda item: item[1].start_byte):
            if name in reads or name.startswith("_"):
                continue
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"Local variable `{name}` is declared but its value is never read.",
                suggestion=f"Remove `{name}`; keep the initialiser only if it has side effects.",
                confidence=0.85,  # a macro defined elsewhere could still name it
                evidence=ctx.snippet(node, 1),
                symbol=info.qualified_name,
            )


def _blocks(root: Node) -> Iterator[Node]:
    for node in syntax.walk(root):
        if node.type in {"compound_statement", "case_statement"}:
            yield node


@implements("CS002", *C_FAMILY)
def unreachable_code(ctx: TreeRuleContext, spec: RuleSpec):
    for block in _blocks(ctx.root):
        if block.has_error:
            continue
        stmts = syntax.statements(block)
        for index, stmt in enumerate(stmts[:-1]):
            if stmt.type not in syntax.TERMINATOR_TYPES:
                continue
            dead: list[Node] = []
            for follower in stmts[index + 1:]:
                if follower.type in {"labeled_statement", "case_statement"} or follower.type.startswith("preproc"):
                    break  # a label or `case` is a jump target; the preprocessor may change what follows
                if follower.type not in syntax.NOT_CODE_TYPES and not _is_declaration_only(follower):
                    dead.append(follower)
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


def _is_declaration_only(stmt: Node) -> bool:
    """A declaration without initialisers: a `goto` past it may still use the name."""
    return stmt.type == "declaration" and not any(
        d.type == "init_declarator" for d in stmt.children_by_field_name("declarator"))


# --------------------------------------------------------------------------------------------- structure

@implements("CS004", *C_FAMILY)
def excessive_nesting(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.max_nesting_depth
    for info in ctx.functions:
        body = syntax.body_of(info.node)
        depth, node = syntax.deepest_block(body) if body is not None else (0, None)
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


@implements("CS005", *C_FAMILY)
def high_complexity(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.max_cyclomatic_complexity
    for info in ctx.functions:
        cc = syntax.cyclomatic_complexity(info.node)
        if cc > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.HIGH if cc > 2 * limit else Severity.MEDIUM,
                message=f"`{info.name}` has cyclomatic complexity {cc} (limit {limit}).",
                suggestion="Split the function by responsibility, replace condition chains with a lookup table, "
                           "or return early to remove branches.",
                confidence=1.0,
                evidence=f"{cc} independent paths through `{info.qualified_name}`",
                symbol=info.qualified_name,
            )


@implements("CS015", *C_FAMILY)
def long_function(ctx: TreeRuleContext, spec: RuleSpec):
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


@implements("CS016", *C_FAMILY)
def too_many_parameters(ctx: TreeRuleContext, spec: RuleSpec):
    limit = ctx.config.max_parameters
    for info in ctx.functions:
        params = syntax.parameters(info.node)
        if len(params) > limit:
            yield ctx.finding(
                spec, info.node,
                severity=Severity.LOW,
                message=f"`{info.name}` takes {len(params)} parameters (limit {limit}).",
                suggestion="Group related parameters into a struct passed by (const) pointer or reference, "
                           "or split the function.",
                confidence=0.9,
                evidence=f"{info.name}({', '.join(' '.join(text(p).split()) for p in params)})",
                symbol=info.qualified_name,
            )


# --------------------------------------------------------------------------------------------- simplicity

def _returned_bool(stmt: Node | None) -> bool | None:
    """True/False when ``stmt`` is `return true;` / `return false;` (possibly inside a one-statement block)."""
    if stmt is None:
        return None
    if stmt.type == "compound_statement":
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


def _condition(node: Node) -> Node:
    cond = node.child_by_field_name("condition")
    while cond is not None and cond.type in {"condition_clause", "parenthesized_expression"}:
        inner = cond.child_by_field_name("value") or next(
            (c for c in cond.named_children if c.type != "comment"), None)
        if inner is None:
            break
        cond = inner
    return cond


def _is_boolean(expr: Node) -> bool:
    if expr.type == "binary_expression":
        return syntax.operator(expr) in _COMPARISONS
    if expr.type == "unary_expression":
        return syntax.operator(expr) in {"!", "not"}
    return expr.type in {"true", "false"}


def _as_bool(cond: Node, language: str, negate: bool) -> str:
    shown = " ".join(text(cond).split())
    if _is_boolean(cond):
        return f"!({shown})" if negate else shown
    if negate:
        return f"!({shown})"
    return f"static_cast<bool>({shown})" if language == "cpp" else f"({shown}) != 0"


@implements("CS012", *C_FAMILY)
def redundant_boolean(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.has_error:
            continue
        if node.type == "if_statement":
            if any(c.type in {"constexpr", "consteval"} for c in node.children):
                continue
            then = _returned_bool(node.child_by_field_name("consequence"))
            other = _returned_bool(_else_body(node))
            if then is None or other is None or then == other:
                continue
            cond = _condition(node)
            if cond is None or cond.type in {"declaration", "init_statement"}:
                continue
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message="An if/else only returns true or false.",
                suggestion=f"Replace the whole statement with `return {_as_bool(cond, ctx.language, not then)};`.",
                confidence=0.95,
                evidence=ctx.snippet(node, 4),
            )
        elif node.type == "conditional_expression":
            consequence, alternative = node.child_by_field_name("consequence"), node.child_by_field_name("alternative")
            if consequence is None or alternative is None or {consequence.type, alternative.type} != {"true", "false"}:
                continue
            cond = _condition(node)
            yield ctx.finding(
                spec, node,
                severity=Severity.LOW,
                message=f"`{' '.join(text(node).split())}` spells out a boolean conversion.",
                suggestion=f"Use `{_as_bool(cond, ctx.language, consequence.type == 'false')}`.",
                confidence=0.9,
                evidence=" ".join(text(node).split()),
            )
        # `x == true` is not redundant in C/C++: for an integer `x == 2` it is false, so it is left alone.


# --------------------------------------------------------------------------------------------- reliability

def _catch_parameters(clause: Node) -> str:
    params = clause.child_by_field_name("parameters")
    return " ".join(text(params).split()) if params is not None else ""


def _rethrows(body: Node) -> bool:
    return any(n.type == "throw_statement" for n in syntax.walk_scope(body))


@implements("CS013", "cpp")
def catch_all(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type != "catch_clause" or node.has_error or _catch_parameters(node).replace(" ", "") != "(...)":
            continue
        body = node.child_by_field_name("body")
        if body is None or _rethrows(body) or not syntax.statements(body):
            continue  # an empty handler is reported by CS017; a rethrowing one only cleans up
        yield ctx.finding(
            spec, node,
            severity=Severity.MEDIUM,
            message="`catch (...)` swallows every exception, including ones it cannot know how to handle.",
            suggestion="Catch the specific exception types you can handle (e.g. `const std::exception&`), or end "
                       "the handler with `throw;` after cleaning up.",
            confidence=0.8,
            evidence=ctx.snippet(node, 2),
        )


@implements("CS017", "cpp")
def silenced_exception(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type != "catch_clause" or node.has_error:
            continue
        body = node.child_by_field_name("body")
        if body is None or syntax.statements(body):
            continue
        commented = any(c.type == "comment" for c in body.named_children)
        yield ctx.finding(
            spec, node,
            severity=Severity.LOW,
            message=f"`catch {_catch_parameters(node)}` block silently ignores the error.",
            suggestion="Log the error or handle it; if ignoring it is intended, say why in a comment.",
            confidence=0.5 if commented else 0.8,
            evidence=ctx.snippet(node, 2),
        )


# --------------------------------------------------------------------------------------------- efficiency

def _loop_body_containing(node: Node) -> Node | None:
    """The closest enclosing loop whose repeated part contains ``node``; stops at function boundaries."""
    child = node
    current = node.parent
    while current is not None:
        kind = current.type
        if kind in syntax.LOOP_TYPES:
            repeated = [current.child_by_field_name("body")]
            if kind in {"while_statement", "do_statement", "for_statement"}:
                repeated += current.children_by_field_name("condition")
            if kind == "for_statement":
                repeated.append(current.child_by_field_name("update"))
            if any(r is not None and r == child for r in repeated):
                return current
        elif kind in syntax.SCOPE_TYPES:
            return None
        child, current = current, current.parent
    return None


def _sequence_declarations(func: Node) -> dict[str, Node]:
    """Locals and parameters of ``func`` declared as `std::vector` / `std::deque` / `std::list`."""
    out: dict[str, Node] = {}
    candidates = [*syntax.parameters(func), *(n for n in syntax.walk_scope(func) if n.type == "declaration")]
    for node in candidates:
        type_node = node.child_by_field_name("type")
        if type_node is None:
            continue
        written = text(type_node).replace(" ", "")
        base = written.removeprefix("std::").split("<")[0]
        if base not in _SEQUENCE_TYPES or "::" in base:
            continue
        for decl in node.children_by_field_name("declarator"):
            name = syntax.declared_name(decl)
            if name is not None:
                out[text(name)] = node
    return out


def _range_of(call: Node) -> str | None:
    """`v` for `std::find(v.begin(), v.end(), x)`, else None."""
    args = syntax.arguments(call)
    if len(args) < 3:
        return None
    names = []
    for arg, method in ((args[0], {"begin", "cbegin"}), (args[1], {"end", "cend"})):
        callee = arg.child_by_field_name("function") if arg.type == "call_expression" else None
        if callee is None or callee.type != "field_expression" \
                or text(callee.child_by_field_name("field")) not in method:
            return None
        names.append(text(callee.child_by_field_name("argument")))
    return names[0] if names[0] == names[1] else None


@implements("CS008", "cpp")
def list_membership_in_loop(ctx: TreeRuleContext, spec: RuleSpec):
    for info in ctx.functions:
        if info.node.type != "function_definition":
            continue
        sequences = _sequence_declarations(info.node)
        if not sequences:
            continue
        for node in syntax.walk_scope(info.node):
            if node.type != "call_expression" or node.has_error:
                continue
            name = syntax.call_name(node)
            if name is None or name.removeprefix("std::") not in _SCANNING_ALGORITHMS or not name.startswith("std::"):
                continue
            target = _range_of(node)
            if target is None or target not in sequences:
                continue
            loop = _loop_body_containing(node)
            if loop is None or syntax.is_descendant(sequences[target], loop):
                continue  # a container rebuilt on every iteration does not grow with the loop
            yield ctx.finding(
                spec, node,
                severity=Severity.MEDIUM,
                message=f"`{name}` scans `{target}` on every iteration of the loop (O(n) per lookup).",
                suggestion=f"Build a `std::unordered_set` from `{target}` once before the loop and use `.count()` "
                           "(or `.contains()` in C++20) for O(1) average lookups.",
                confidence=0.75,
                evidence=f"`{target}` is a sequence container; lookup is inside the loop on line "
                         f"{syntax.line_of(loop)}",
                symbol=info.qualified_name,
            )


@implements("CS009", "cpp")
def index_only_loop(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type != "for_statement" or node.has_error:
            continue
        match = _counted_size_loop(node)
        if match is None:
            continue
        index, seq = match
        body = node.child_by_field_name("body")
        uses = [n for n in syntax.walk(body) if n.type == "identifier" and text(n) == index] if body else []
        if not uses or not all(_is_read_of_element(u, seq) for u in uses):
            continue
        yield ctx.finding(
            spec, node,
            severity=Severity.LOW,
            message=f"The loop uses `{index}` only to read `{seq}[{index}]`.",
            suggestion=f"Use `for (const auto& item : {seq})`; it states the intent and rules out off-by-one "
                       "and signedness errors.",
            confidence=0.7,  # index loops are sometimes kept on purpose
            evidence=ctx.snippet(node, 1),
        )


def _counted_size_loop(node: Node) -> tuple[str, str] | None:
    """(index, sequence) for `for (size_t i = 0; i < seq.size(); ++i)`, else None."""
    init = node.child_by_field_name("initializer")
    cond = next((c for c in node.children_by_field_name("condition") if c.is_named), None)
    update = node.child_by_field_name("update")
    if init is None or init.type != "declaration" or cond is None or update is None:
        return None
    declarators = init.children_by_field_name("declarator")
    if len(declarators) != 1 or declarators[0].type != "init_declarator":
        return None
    name_node, value = declarators[0].child_by_field_name("declarator"), declarators[0].child_by_field_name("value")
    if name_node is None or name_node.type != "identifier" or value is None or text(value) != "0":
        return None
    index = text(name_node)
    if cond.type != "binary_expression" or syntax.operator(cond) != "<" \
            or text(cond.child_by_field_name("left")) != index:
        return None
    bound = cond.child_by_field_name("right")
    if bound.type == "cast_expression":
        bound = bound.child_by_field_name("value")
    callee = bound.child_by_field_name("function") if bound.type == "call_expression" else None
    if callee is None or callee.type != "field_expression" or text(callee.child_by_field_name("field")) != "size" \
            or syntax.arguments(bound) or text(callee).find("->") != -1:
        return None
    seq = callee.child_by_field_name("argument")
    if seq.type not in {"identifier", "field_expression"}:
        return None
    if "".join(text(update).split()) not in {f"{index}++", f"++{index}", f"{index}+=1"}:
        return None
    return index, text(seq)


def _is_read_of_element(use: Node, seq: str) -> bool:
    parent = use.parent
    if parent is None or parent.type != "subscript_argument_list" or len(parent.named_children) != 1:
        return False
    subscript = parent.parent
    if subscript is None or subscript.type != "subscript_expression" \
            or text(subscript.child_by_field_name("argument")) != seq:
        return False
    outer = subscript.parent
    if outer is not None and outer.type in _WRITE_PARENTS:
        target = outer.child_by_field_name("left") or outer.child_by_field_name("argument")
        if target == subscript:
            return False  # `seq[i] = ...` writes the element; a `const auto&` loop cannot
    # `&seq[i]` takes an address, which a range-for element reference would not give the same way.
    return not (outer is not None and outer.type == "pointer_expression" and syntax.operator(outer) == "&")
