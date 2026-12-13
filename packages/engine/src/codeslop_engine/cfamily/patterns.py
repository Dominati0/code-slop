"""C and C++ registrations of the pattern rules (CS018–CS021); the logic is in ``treesitter.patterns``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..rules.base import RuleSpec, implements
from ..treesitter import patterns as shared
from . import syntax
from .complexity import LOOP_SYNTAX
from .syntax import Node, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

C_FAMILY = ("c", "cpp")


def _local_declaration(stmt: Node) -> tuple[str, Node | None] | None:
    if stmt.type != "declaration":
        return None
    declarators = stmt.children_by_field_name("declarator")
    if len(declarators) != 1 or declarators[0].type != "init_declarator":
        return None
    name = declarators[0].child_by_field_name("declarator")
    if name is None or name.type != "identifier":
        return None
    if any(c.type == "storage_class_specifier" and text(c) in {"static", "extern"} for c in stmt.children):
        return None  # a static local keeps its value between calls
    return text(name), declarators[0].child_by_field_name("value")


def address_taken(scope: Node, name: str) -> bool:
    """`&name` anywhere in ``scope``: a pointer may then change or read the variable behind the rule's back."""
    for node in syntax.walk(scope):
        if node.type == "pointer_expression" and syntax.operator(node) == "&":
            arg = node.child_by_field_name("argument")
            if arg is not None and syntax.text(arg).split("[")[0].split(".")[0].strip() == name:
                return True
    return False


def _unmergeable_if(node: Node) -> bool:
    if any(c.type in {"constexpr", "consteval"} for c in node.children):
        return True
    cond = node.child_by_field_name("condition")
    return cond is not None and cond.type == "condition_clause" and (
        cond.child_by_field_name("initializer") is not None
        or any(c.type == "declaration" for c in cond.named_children))


def _nan_checks(expr: str, language: str) -> tuple[str, str]:
    fn = "std::isnan" if language == "cpp" else "isnan"
    return f"{fn}({expr})", f"!{fn}({expr})"


SYNTAX = shared.PatternSyntax(
    loop=LOOP_SYNTAX,
    block_types=frozenset({"compound_statement"}),
    function_types=syntax.FUNCTION_TYPES,
    pure_types=frozenset({"identifier", "field_expression", "field_identifier", "subscript_expression",
                          "subscript_argument_list", "number_literal", "parenthesized_expression", "this",
                          "pointer_expression", "qualified_identifier", "namespace_identifier"}),
    literal_types=frozenset({"number_literal", "string_literal", "char_literal", "true", "false", "null",
                             "nullptr"}),
    definition_types=frozenset({"function_definition", "type_definition", "struct_specifier", "enum_specifier",
                                "union_specifier", "class_specifier", "template_declaration",
                                "namespace_definition"}),
    class_types=frozenset({"class_specifier"}),
    nan_checks=_nan_checks,
    local_declaration=_local_declaration,
    address_taken=address_taken,
    unmergeable_if=_unmergeable_if,
)


@implements("CS018", *C_FAMILY)
def single_iteration_loop(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.single_iteration_loops(ctx, spec, SYNTAX)


@implements("CS019", *C_FAMILY)
def self_comparison(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.self_comparisons(ctx, spec, SYNTAX)


@implements("CS020", *C_FAMILY)
def collapsible_if(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.collapsible_ifs(ctx, spec, SYNTAX)


@implements("CS021", *C_FAMILY)
def banner_comments(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.banner_comments(ctx, spec, SYNTAX)


@implements("CS031", *C_FAMILY)
def placeholder_code(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.placeholder_code(ctx, spec)


@implements("CS044", *C_FAMILY)
def elided_code(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.elided_code(ctx, spec)


@implements("CS045", *C_FAMILY)
def placeholder_credential(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.placeholder_credential(ctx, spec)
