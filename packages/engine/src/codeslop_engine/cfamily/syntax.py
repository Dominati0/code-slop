"""Tree-sitter node knowledge for C and C++ (tree-sitter-c and tree-sitter-cpp, whose C node types match)."""

from __future__ import annotations

from collections.abc import Iterator

from ..treesitter import nodes
from ..treesitter.metrics import TsFunction
from ..treesitter.nodes import (  # noqa: F401  (re-exported for the C/C++ modules)
    Node,
    enclosing,
    end_line_of,
    is_descendant,
    line_of,
    location_of,
    operator,
    snippet,
    text,
    walk,
)

FUNCTION_TYPES = frozenset({"function_definition", "lambda_expression"})
CLASS_TYPES = frozenset({"class_specifier", "struct_specifier", "union_specifier"})
SCOPE_TYPES = FUNCTION_TYPES | CLASS_TYPES
LOOP_TYPES = frozenset({"for_statement", "for_range_loop", "while_statement", "do_statement"})
BLOCK_TYPES = LOOP_TYPES | frozenset({"if_statement", "switch_statement", "try_statement"})
TERMINATOR_TYPES = frozenset({"return_statement", "break_statement", "continue_statement", "goto_statement",
                              "throw_statement"})
LOGICAL_OPERATORS = frozenset({"&&", "||", "and", "or"})
#: Declarations a terminator does not make dead: no runtime effect, or not code at all.
NOT_CODE_TYPES = frozenset({"comment", "type_definition", "struct_specifier", "enum_specifier",
                            "union_specifier", "class_specifier", "alias_declaration", "static_assert_declaration",
                            "using_declaration", "namespace_alias_definition", "template_declaration"})
#: Primitive types whose variables have no constructor or destructor side effects.
PRIMITIVE_TYPES = frozenset({"primitive_type", "sized_type_specifier"})


def walk_scope(node: Node) -> Iterator[Node]:
    """Like :func:`walk` but does not descend into nested functions, lambdas or classes (it yields them)."""
    return nodes.walk_scope(node, SCOPE_TYPES)


def statements(block: Node) -> list[Node]:
    """The statements of a compound statement, translation unit or `case`, without comments and labels'
    wrappers flattened (a labeled statement is a goto target, so it is kept as itself)."""
    if block.type == "case_statement":
        value = block.child_by_field_name("value")
        return [c for c in block.named_children if c != value and c.type != "comment"]
    return [c for c in block.named_children if c.type != "comment"]


def body_of(func: Node) -> Node | None:
    body = func.child_by_field_name("body")
    return body if body is not None and body.type == "compound_statement" else None


def function_declarator(func: Node) -> Node | None:
    """The `function_declarator` (or a lambda's `abstract_function_declarator`) under a definition."""
    current = func.child_by_field_name("declarator")
    while current is not None and current.type not in {"function_declarator", "abstract_function_declarator"}:
        current = current.child_by_field_name("declarator")
    return current


def parameters(func: Node) -> list[Node]:
    """Declared parameters; `(void)` means none."""
    declarator = function_declarator(func)
    params = declarator.child_by_field_name("parameters") if declarator is not None else None
    if params is None:
        return []
    out = [p for p in params.named_children if p.type != "comment"]
    if len(out) == 1 and out[0].type == "parameter_declaration" and text(out[0]).strip() == "void":
        return []
    return out


def parameter_name(param: Node) -> str | None:
    node = param.child_by_field_name("declarator")
    while node is not None and node.type not in {"identifier"}:
        inner = node.child_by_field_name("declarator")
        if inner is None:
            inner = next((c for c in node.named_children if c.type == "identifier"), None)
        node = inner
    return text(node) if node is not None else None


def declared_name(declarator: Node | None) -> Node | None:
    """The identifier a (possibly pointer / reference / array / init) declarator declares."""
    node = declarator
    while node is not None and node.type != "identifier":
        inner = node.child_by_field_name("declarator")
        if inner is None:
            inner = next((c for c in node.named_children if c.type == "identifier"), None)
        node = inner
    return node


def function_name(func: Node) -> tuple[str | None, str | None]:
    """(name, qualifying scope written in the name, e.g. `S` for `int S::get()`)."""
    if func.type == "lambda_expression":
        parent = func.parent
        if parent is not None and parent.type == "init_declarator":
            name = declared_name(parent.child_by_field_name("declarator"))
            return (text(name) if name is not None else None), None
        return None, None
    declarator = function_declarator(func)
    target = declarator.child_by_field_name("declarator") if declarator is not None else None
    if target is None:
        return None, None
    if target.type == "qualified_identifier":
        full = text(target)
        scope, _, name = full.rpartition("::")
        return name, scope or None
    return text(target), None


def is_function(node: Node) -> bool:
    """A function definition or lambda with a body. `LOOP(n) { ... }`, a macro the parser reads as a
    declarator-less function definition, is not one."""
    if node.type not in FUNCTION_TYPES or body_of(node) is None:
        return False
    return node.type == "lambda_expression" or function_declarator(node) is not None


def _scope_name(node: Node) -> str | None:
    name = node.child_by_field_name("name")
    return text(name) if name is not None else None


def iter_functions(root: Node) -> Iterator[TsFunction]:
    """Function definitions (with a body), methods, and lambdas; `= default` / `= delete` are skipped."""

    def visit(node: Node, prefix: str, class_name: str | None) -> Iterator[TsFunction]:
        for child in node.named_children:
            if is_function(child):
                name, scope = function_name(child)
                label = name or f"<lambda@{line_of(child)}>"
                owner = scope.split("::")[-1] if scope else class_name
                qname = f"{prefix}{scope + '::' if scope else ''}{label}"
                yield TsFunction(child, label, qname, owner if child.type == "function_definition" else None)
                yield from visit(child, f"{qname}.<locals>.", None)
            elif child.type in CLASS_TYPES and child.child_by_field_name("body") is not None:
                cname = _scope_name(child) or "<anonymous>"
                yield from visit(child, f"{prefix}{cname}::", cname)
            elif child.type == "namespace_definition":
                ns = _scope_name(child)
                yield from visit(child, f"{prefix}{ns}::" if ns else prefix, class_name)
            else:
                yield from visit(child, prefix, class_name)

    yield from visit(root, "", None)


def _is_decision(node: Node) -> bool:
    kind = node.type
    if kind in LOOP_TYPES or kind in {"if_statement", "conditional_expression", "catch_clause"}:
        return True
    if kind == "case_statement":
        return node.child_by_field_name("value") is not None  # `default:` adds no path
    if kind == "binary_expression":
        return operator(node) in LOGICAL_OPERATORS
    return False


def cyclomatic_complexity(node: Node) -> int:
    """McCabe complexity: 1 + `if`, loops, `case`, `catch`, `?:`, `&&` and `||` in this scope."""
    return 1 + sum(1 for child in walk_scope(node) if _is_decision(child))


def child_blocks(stmt: Node) -> list[Node]:
    """Nodes nested one level under a block statement. `else if` is a sibling branch, not a deeper level."""
    kind = stmt.type
    if kind == "if_statement":
        blocks = [stmt.child_by_field_name("consequence")]
        alternative = stmt.child_by_field_name("alternative")
        while alternative is not None:
            inner = next((c for c in alternative.named_children if c.type != "comment"), None)
            if inner is not None and inner.type == "if_statement":
                blocks.append(inner.child_by_field_name("consequence"))
                alternative = inner.child_by_field_name("alternative")
            else:
                blocks.append(inner)
                alternative = None
        return [b for b in blocks if b is not None]
    if kind in LOOP_TYPES or kind == "switch_statement":
        body = stmt.child_by_field_name("body")
        return [body] if body is not None else []
    if kind == "try_statement":
        out = [stmt.child_by_field_name("body")]
        out += [c.child_by_field_name("body") for c in stmt.named_children if c.type == "catch_clause"]
        return [b for b in out if b is not None]
    return []


def deepest_block(node: Node) -> tuple[int, Node | None]:
    return nodes.deepest_block(node, block_types=BLOCK_TYPES, scope_types=SCOPE_TYPES, child_blocks=child_blocks)


def max_nesting_depth(node: Node) -> int:
    return deepest_block(node)[0]


def call_name(call: Node) -> str | None:
    """`f`, `std::sort` or `v.push_back` / `p->next` style name of a call's callee (templates stripped)."""
    callee = call.child_by_field_name("function")
    if callee is None:
        return None
    if callee.type == "template_function":
        callee = callee.child_by_field_name("name")
    if callee.type in {"identifier", "qualified_identifier"}:
        return text(callee).replace(" ", "")
    return None


def arguments(call: Node) -> list[Node]:
    args = call.child_by_field_name("arguments")
    return arguments_of(args) if args is not None else []


def arguments_of(argument_list: Node) -> list[Node]:
    return [a for a in argument_list.named_children if a.type != "comment"]
