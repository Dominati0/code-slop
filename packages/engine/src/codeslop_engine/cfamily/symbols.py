"""What one C file says about its variables: declared type, pointer level, array dimensions, initialiser.

Used by the lab rules (``cfamily.lab``). Only plain declarators are understood (`int x`, `char *p`,
`int m[3][4]`, `double v = 0`); anything more involved (function pointers, `(*p)[10]`) is left out, so the
rules make no claim about it. A name that is declared more than once in a function (shadowing, or two blocks
each with their own `i`) is ambiguous and resolves to nothing.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import buffers, syntax
from .buffers import ArraySize
from .syntax import Node, text

INTEGER_WORDS = frozenset({"int", "short", "long", "unsigned", "signed", "char", "size_t", "ssize_t", "_Bool",
                           "bool", "int8_t", "int16_t", "int32_t", "int64_t", "uint8_t", "uint16_t", "uint32_t",
                           "uint64_t", "ptrdiff_t"})
FLOAT_WORDS = frozenset({"float", "double"})


@dataclass(frozen=True)
class Var:
    name: str
    type: str  # the declared base type, spaces normalised: `int`, `long long`, `double`, `struct node`
    pointer: int  # levels of `*`
    dims: tuple[ArraySize | None, ...]  # array dimensions, first one first: `int m[3][4]` -> (3, 4)
    declaration: Node  # the declaration or parameter_declaration
    declarator: Node  # the declarator as written (an init_declarator when there is an initialiser)
    ident: Node  # the declared identifier
    init: Node | None
    param: bool
    storage: str | None  # `static`, `extern`, `register` or None

    @property
    def scalar(self) -> bool:
        return self.pointer == 0 and not self.dims

    @property
    def is_float(self) -> bool:
        words = self.type.split()
        return bool(words) and words[-1] in FLOAT_WORDS

    @property
    def is_integer(self) -> bool:
        words = self.type.split()
        return bool(words) and all(w in INTEGER_WORDS for w in words)

    @property
    def is_char(self) -> bool:
        return self.type.split()[-1:] == ["char"]

    @property
    def primitive(self) -> bool:
        return self.is_float or self.is_integer


def _type_of(declaration: Node) -> str | None:
    node = declaration.child_by_field_name("type")
    if node is None:
        return None
    return " ".join(text(node).split())


def _storage(declaration: Node) -> str | None:
    for child in declaration.children:
        if child.type == "storage_class_specifier":
            return text(child)
    return None


def _unwrap(declarator: Node, defines: dict[str, int]) -> tuple[Node, int, tuple, Node | None] | None:
    """(identifier, pointer level, dims, initialiser) of a plain declarator, or None."""
    init = None
    if declarator.type == "init_declarator":
        init = declarator.child_by_field_name("value")
        declarator = declarator.child_by_field_name("declarator")
    pointer, dims = 0, []
    node = declarator
    while node is not None and node.type != "identifier":
        if node.type == "pointer_declarator":
            if dims:
                return None  # `int (*p)[3]`-like shapes: not plain
            pointer += 1
        elif node.type == "array_declarator":
            size = node.child_by_field_name("size")
            dims.append(ArraySize(text(size), buffers.const_value(size, defines)) if size is not None else None)
        else:
            return None
        node = node.child_by_field_name("declarator")
    if node is None:
        return None
    return node, pointer, tuple(reversed(dims)), init


def _vars_of(declaration: Node, *, param: bool, defines: dict[str, int]) -> list[Var]:
    type_ = _type_of(declaration)
    if type_ is None:
        return []
    storage = _storage(declaration)
    out = []
    declarators = declaration.children_by_field_name("declarator")
    for declarator in declarators:
        unwrapped = _unwrap(declarator, defines)
        if unwrapped is None:
            continue
        ident, pointer, dims, init = unwrapped
        out.append(Var(text(ident), type_, pointer, dims, declaration, declarator, ident, init, param, storage))
    return out


def function_vars(func: Node, defines: dict[str, int]) -> dict[str, list[Var]]:
    """Every parameter and local of `func`, by name."""
    out: dict[str, list[Var]] = {}
    for param in syntax.parameters(func):
        if param.type == "parameter_declaration":
            for var in _vars_of(param, param=True, defines=defines):
                out.setdefault(var.name, []).append(var)
    body = syntax.body_of(func)
    if body is not None:
        for node in syntax.walk_scope(body):
            if node.type == "declaration":
                for var in _vars_of(node, param=False, defines=defines):
                    out.setdefault(var.name, []).append(var)
    return out


def global_vars(root: Node, defines: dict[str, int]) -> dict[str, list[Var]]:
    out: dict[str, list[Var]] = {}
    for node in root.named_children:
        if node.type == "declaration":
            for var in _vars_of(node, param=False, defines=defines):
                out.setdefault(var.name, []).append(var)
    return out


class Symbols:
    """Name lookup for one file: a function's own single declaration wins, then a single global one."""

    def __init__(self, root: Node) -> None:
        self.root = root
        self.defines = buffers.numeric_defines(root)
        self.globals = global_vars(root, self.defines)
        self._functions: dict[int, dict[str, list[Var]]] = {}

    def of_function(self, func: Node) -> dict[str, list[Var]]:
        if func.id not in self._functions:
            self._functions[func.id] = function_vars(func, self.defines)
        return self._functions[func.id]

    def lookup(self, name: str, at: Node) -> Var | None:
        func = buffers.enclosing_function(at)
        if func is not None:
            local = self.of_function(func).get(name)
            if local:
                return local[0] if len(local) == 1 else None
        found = self.globals.get(name)
        return found[0] if found and len(found) == 1 else None


def subscript_chain(node: Node) -> tuple[Node | None, list[Node]]:
    """`m[i][j]` -> (`m`, [`i`, `j`]): the base expression and the indices, first one first."""
    indices = []
    while node.type == "subscript_expression":
        index = node.child_by_field_name("index")
        if index is None:  # the C++ grammar: subscript_argument_list
            args = node.child_by_field_name("indices")
            if args is None or len(args.named_children) != 1:
                return None, []
            index = args.named_children[0]
        indices.append(index)
        node = node.child_by_field_name("argument")
        if node is None:
            return None, []
    return node, list(reversed(indices))
