"""Tree-sitter node knowledge for Java (tree-sitter-java)."""

from __future__ import annotations

from collections.abc import Iterator

from ..treesitter import nodes
from ..treesitter.metrics import TsFunction
from ..treesitter.nodes import (  # noqa: F401  (re-exported for the Java modules)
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

METHOD_TYPES = frozenset({"method_declaration", "constructor_declaration", "compact_constructor_declaration"})
FUNCTION_TYPES = METHOD_TYPES | frozenset({"lambda_expression"})
CLASS_TYPES = frozenset({"class_declaration", "interface_declaration", "enum_declaration", "record_declaration",
                         "annotation_type_declaration"})
#: Class bodies: named classes, and the anonymous ones of `new T() { … }` and enum constants.
CLASS_BODY_TYPES = frozenset({"class_body", "interface_body", "enum_body", "annotation_type_body"})
SCOPE_TYPES = FUNCTION_TYPES | CLASS_TYPES | frozenset({"class_body"})
LOOP_TYPES = frozenset({"for_statement", "enhanced_for_statement", "while_statement", "do_statement"})
BLOCK_TYPES = LOOP_TYPES | frozenset({"if_statement", "switch_expression", "try_statement",
                                      "try_with_resources_statement", "synchronized_statement"})
TERMINATOR_TYPES = frozenset({"return_statement", "throw_statement", "break_statement", "continue_statement",
                              "yield_statement"})
COMMENT_TYPES = frozenset({"line_comment", "block_comment"})
LOGICAL_OPERATORS = frozenset({"&&", "||"})
BLOCK = "block"


def statements(block: Node) -> list[Node]:
    return [c for c in block.named_children if c.type not in COMMENT_TYPES]


def walk_scope(node: Node) -> Iterator[Node]:
    """Like :func:`walk` but does not descend into nested methods, lambdas or classes (it yields them)."""
    return nodes.walk_scope(node, SCOPE_TYPES)


def body_of(func: Node) -> Node | None:
    body = func.child_by_field_name("body")
    return body if body is not None and body.type in {"block", "constructor_body"} else None


def parameters(func: Node) -> list[Node]:
    params = func.child_by_field_name("parameters")
    if params is None:
        return []
    if params.type == "identifier":  # `x -> …`
        return [params]
    return [p for p in params.named_children if p.type not in COMMENT_TYPES and p.type != "receiver_parameter"]


def parameter_name(param: Node) -> str | None:
    if param.type == "identifier":
        return text(param)
    name = param.child_by_field_name("name")
    if name is None:  # `int... rest`
        declarator = next((c for c in param.named_children if c.type == "variable_declarator"), None)
        name = declarator.child_by_field_name("name") if declarator is not None else None
    return text(name) if name is not None else None


def parameter_type(param: Node) -> Node | None:
    if param.type == "spread_parameter":
        return None
    return param.child_by_field_name("type")


def function_name(func: Node) -> str | None:
    if func.type == "lambda_expression":
        parent = func.parent
        if parent is not None and parent.type == "variable_declarator":
            return text(parent.child_by_field_name("name"))
        return None
    name = func.child_by_field_name("name")
    return text(name) if name is not None else None


def is_function(node: Node) -> bool:
    """Methods and constructors with a body, and lambdas with a block body (`x -> x + 1` belongs to the
    enclosing function, as a Python lambda does)."""
    if node.type in METHOD_TYPES:
        return body_of(node) is not None
    return node.type == "lambda_expression" and body_of(node) is not None


def iter_functions(root: Node) -> Iterator[TsFunction]:
    """Methods, constructors and block lambdas, qualified by their classes (`Outer.Inner.method`)."""

    def visit(node: Node, prefix: str, class_name: str | None) -> Iterator[TsFunction]:
        for child in node.named_children:
            if is_function(child):
                name = function_name(child)
                label = name or f"<lambda@{line_of(child)}>"
                qname = f"{prefix}{label}"
                yield TsFunction(child, label, qname, class_name if child.type in METHOD_TYPES else None)
                yield from visit(child, f"{qname}.<locals>.", None)
            elif child.type in CLASS_TYPES:
                cname = text(child.child_by_field_name("name"))
                yield from visit(child, f"{prefix}{cname}.", cname)
            elif child.type == "class_body" and child.parent is not None and child.parent.type in {
                    "object_creation_expression", "enum_constant"}:
                yield from visit(child, f"{prefix}<anonymous@{line_of(child)}>.", f"<anonymous@{line_of(child)}>")
            else:
                yield from visit(child, prefix, class_name)

    yield from visit(root, "", None)


def _is_decision(node: Node) -> bool:
    kind = node.type
    if kind in LOOP_TYPES or kind in {"if_statement", "ternary_expression", "catch_clause"}:
        return True
    if kind == "switch_label":
        return bool(node.named_children)  # `default` adds no path
    if kind == "binary_expression":
        return operator(node) in LOGICAL_OPERATORS
    return False


def cyclomatic_complexity(node: Node) -> int:
    """McCabe complexity: 1 + `if`, loops, `case`, `catch`, `?:`, `&&` and `||` in this scope (as PMD and
    Checkstyle count them; `default` adds no path)."""
    return 1 + sum(1 for child in walk_scope(node) if _is_decision(child))


def child_blocks(stmt: Node) -> list[Node]:
    """Nodes nested one level under a block statement. `else if` is a sibling branch, not a deeper level."""
    kind = stmt.type
    if kind == "if_statement":
        blocks = [stmt.child_by_field_name("consequence")]
        alternative = stmt.child_by_field_name("alternative")
        while alternative is not None:
            if alternative.type == "if_statement":
                blocks.append(alternative.child_by_field_name("consequence"))
                alternative = alternative.child_by_field_name("alternative")
            else:
                blocks.append(alternative)
                alternative = None
        return [b for b in blocks if b is not None]
    if kind in LOOP_TYPES or kind in {"switch_expression", "synchronized_statement"}:
        body = stmt.child_by_field_name("body") or next(
            (c for c in stmt.named_children if c.type == "block"), None)
        return [body] if body is not None else []
    if kind in {"try_statement", "try_with_resources_statement"}:
        out = [stmt.child_by_field_name("body")]
        for clause in stmt.named_children:
            if clause.type == "catch_clause":
                out.append(clause.child_by_field_name("body"))
            elif clause.type == "finally_clause":
                out.append(next((c for c in clause.named_children if c.type == "block"), None))
        return [b for b in out if b is not None]
    return []


def deepest_block(node: Node) -> tuple[int, Node | None]:
    return nodes.deepest_block(node, block_types=BLOCK_TYPES, scope_types=SCOPE_TYPES, child_blocks=child_blocks)


def max_nesting_depth(node: Node) -> int:
    return deepest_block(node)[0]


def method_name(call: Node) -> str | None:
    name = call.child_by_field_name("name")
    return text(name) if name is not None else None


def receiver(call: Node) -> Node | None:
    return call.child_by_field_name("object")


def arguments(call: Node) -> list[Node]:
    args = call.child_by_field_name("arguments")
    return [a for a in args.named_children if a.type not in COMMENT_TYPES] if args is not None else []


def type_name(type_node: Node | None) -> str | None:
    """`List` for `List<String>` / `java.util.List<String>`; `int[]` stays `int[]`; None for `var`."""
    if type_node is None:
        return None
    if type_node.type == "generic_type":
        inner = next((c for c in type_node.named_children if c.type in {"type_identifier", "scoped_type_identifier"}),
                     None)
        return type_name(inner)
    if type_node.type == "scoped_type_identifier":
        return text(type_node).rsplit(".", 1)[-1]
    if type_node.type == "array_type":
        return "[]"
    shown = text(type_node)
    return None if shown == "var" else shown


def local_declarations(scope: Node) -> Iterator[tuple[Node, Node, Node | None]]:
    """(declaration, name node, value) for each local variable declared in ``scope`` (not nested scopes)."""
    for node in walk_scope(scope):
        if node.type == "local_variable_declaration":
            for decl in node.children_by_field_name("declarator"):
                name = decl.child_by_field_name("name")
                if name is not None:
                    yield node, name, decl.child_by_field_name("value")
