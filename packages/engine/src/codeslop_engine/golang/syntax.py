"""Tree-sitter node knowledge for Go (tree-sitter-go)."""

from __future__ import annotations

from collections.abc import Iterator

from ..treesitter import nodes
from ..treesitter.metrics import TsFunction
from ..treesitter.nodes import (  # noqa: F401  (re-exported for the Go modules)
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

FUNCTION_TYPES = frozenset({"function_declaration", "method_declaration", "func_literal"})
CLASS_TYPES = frozenset({"type_declaration"})
SCOPE_TYPES = FUNCTION_TYPES
LOOP_TYPES = frozenset({"for_statement"})
SWITCH_TYPES = frozenset({"expression_switch_statement", "type_switch_statement", "select_statement"})
CASE_TYPES = frozenset({"expression_case", "type_case", "communication_case", "default_case"})
BLOCK_TYPES = LOOP_TYPES | SWITCH_TYPES | frozenset({"if_statement"})
TERMINATOR_TYPES = frozenset({"return_statement", "break_statement", "continue_statement", "goto_statement"})
COMMENT_TYPES = frozenset({"comment"})
LOGICAL_OPERATORS = frozenset({"&&", "||"})


def statements(block: Node) -> list[Node]:
    """The statements of a block or case (Go wraps them in a `statement_list`), without comments."""
    out: list[Node] = []
    for child in block.named_children:
        if child.type == "statement_list":
            out.extend(c for c in child.named_children if c.type not in COMMENT_TYPES)
        elif child.type not in COMMENT_TYPES and not (block.type in CASE_TYPES and child.type in {
                "expression_list"} | _CASE_PARTS):
            out.append(child)
    return out


#: Parts of a `case` that are not statements: the matched types, or a `select` case's communication.
_CASE_PARTS = frozenset({"type_identifier", "qualified_type", "pointer_type", "slice_type", "map_type",
                         "generic_type", "send_statement", "receive_statement", "interface_type", "func_type",
                         "channel_type", "array_type"})


def walk_scope(node: Node) -> Iterator[Node]:
    """Like :func:`walk` but does not descend into nested function literals (it yields them)."""
    return nodes.walk_scope(node, SCOPE_TYPES)


def body_of(func: Node) -> Node | None:
    body = func.child_by_field_name("body")
    return body if body is not None and body.type == "block" else None


def parameters(func: Node) -> list[Node]:
    """Declared parameters, one per name: `a, b int` is two parameters, as Go's own tools count them."""
    params = func.child_by_field_name("parameters")
    if params is None:
        return []
    out: list[Node] = []
    for decl in params.named_children:
        if decl.type not in {"parameter_declaration", "variadic_parameter_declaration"}:
            continue
        names = decl.children_by_field_name("name")
        out.extend(names or [decl])
    return out


def parameter_types(func: Node) -> dict[str, Node]:
    """Each named parameter (and the receiver) with its type node."""
    out: dict[str, Node] = {}
    for field in ("receiver", "parameters"):
        params = func.child_by_field_name(field)
        if params is None:
            continue
        for decl in params.named_children:
            type_node = decl.child_by_field_name("type")
            for name in decl.children_by_field_name("name"):
                if type_node is not None:
                    out[text(name)] = type_node
            if decl.type == "variadic_parameter_declaration" and type_node is not None:
                for name in decl.children_by_field_name("name"):
                    out[text(name)] = decl  # a variadic parameter is a slice
    return out


def receiver_type(func: Node) -> str | None:
    """`T` for `func (t *T) m()` / `func (t T[K]) m()`."""
    receiver = func.child_by_field_name("receiver")
    if receiver is None:
        return None
    decl = next((c for c in receiver.named_children if c.type == "parameter_declaration"), None)
    type_node = decl.child_by_field_name("type") if decl is not None else None
    while type_node is not None and type_node.type in {"pointer_type", "generic_type", "parenthesized_type"}:
        type_node = next((c for c in type_node.named_children if c.type != "type_arguments"), None)
    return text(type_node) if type_node is not None else None


def function_name(func: Node) -> str | None:
    if func.type == "func_literal":
        parent = func.parent
        if parent is not None and parent.type == "expression_list" and parent.parent is not None \
                and parent.parent.type in {"short_var_declaration", "var_spec", "assignment_statement"}:
            left = parent.parent.child_by_field_name("left") or parent.parent.child_by_field_name("name")
            values = [c for c in parent.named_children]
            names = [c for c in left.named_children] if left is not None and left.type == "expression_list" \
                else [left] if left is not None else []
            if len(values) == len(names) and func in values:
                return text(names[values.index(func)])
        return None
    name = func.child_by_field_name("name")
    return text(name) if name is not None else None


def iter_functions(root: Node) -> Iterator[TsFunction]:
    """Functions, methods (qualified by their receiver type, `T.Method`) and function literals with a body."""

    def visit(node: Node, prefix: str) -> Iterator[TsFunction]:
        for child in node.named_children:
            if child.type in FUNCTION_TYPES and body_of(child) is not None:
                name = function_name(child)
                label = name or f"<func@{line_of(child)}>"
                owner = receiver_type(child) if child.type == "method_declaration" else None
                qname = f"{prefix}{owner + '.' if owner else ''}{label}"
                yield TsFunction(child, label, qname, owner)
                yield from visit(child, f"{qname}.<locals>.")
            else:
                yield from visit(child, prefix)

    yield from visit(root, "")


def _is_decision(node: Node) -> bool:
    kind = node.type
    if kind in LOOP_TYPES or kind == "if_statement":
        return True
    if kind in {"expression_case", "type_case", "communication_case"}:
        return True  # `default` adds no path
    if kind == "binary_expression":
        return operator(node) in LOGICAL_OPERATORS
    return False


def cyclomatic_complexity(node: Node) -> int:
    """McCabe complexity: 1 + `if`, `for`, `case`, `&&` and `||` in this scope (as gocyclo counts it)."""
    return 1 + sum(1 for child in walk_scope(node) if _is_decision(child))


def child_blocks(stmt: Node) -> list[Node]:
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
    if kind in LOOP_TYPES:
        body = stmt.child_by_field_name("body")
        return [body] if body is not None else []
    if kind in SWITCH_TYPES:
        return [c for c in stmt.named_children if c.type in CASE_TYPES]
    return []


def deepest_block(node: Node) -> tuple[int, Node | None]:
    return nodes.deepest_block(node, block_types=BLOCK_TYPES, scope_types=SCOPE_TYPES, child_blocks=child_blocks)


def max_nesting_depth(node: Node) -> int:
    return deepest_block(node)[0]


def call_name(call: Node) -> str | None:
    """`f`, or `pkg.F` / `x.Method` for a selector callee."""
    callee = call.child_by_field_name("function")
    if callee is None:
        return None
    if callee.type == "generic_type":  # `f[int](x)`
        callee = callee.child_by_field_name("type") or callee
    if callee.type in {"identifier", "selector_expression"}:
        return text(callee)
    return None


def arguments(call: Node) -> list[Node]:
    args = call.child_by_field_name("arguments")
    return [a for a in args.named_children if a.type not in COMMENT_TYPES] if args is not None else []


def imports(root: Node) -> dict[str, str]:
    """Local package name → import path (`fmt` → `fmt`, `str` → `strings` for `import str "strings"`)."""
    out: dict[str, str] = {}
    for spec in walk(root):
        if spec.type != "import_spec":
            continue
        path_node = spec.child_by_field_name("path")
        path = text(path_node).strip('"`') if path_node is not None else ""
        alias = spec.child_by_field_name("name")
        local = text(alias) if alias is not None else path.rsplit("/", 1)[-1]
        out[local] = path
    return out
