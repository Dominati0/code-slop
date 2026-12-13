"""JavaScript / TypeScript registrations of the pattern rules (CS018–CS021); the logic is in
``treesitter.patterns``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..rules.base import RuleSpec, implements
from ..treesitter import patterns as shared
from . import syntax
from .complexity import LOOP_SYNTAX
from .syntax import Node, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

JS = ("javascript", "typescript")


def _local_declaration(stmt: Node) -> tuple[str, Node | None] | None:
    if stmt.type not in {"lexical_declaration", "variable_declaration"}:
        return None
    declarators = [c for c in stmt.named_children if c.type == "variable_declarator"]
    if len(declarators) != 1:
        return None
    name = declarators[0].child_by_field_name("name")
    if name is None or name.type != "identifier":
        return None
    return text(name), declarators[0].child_by_field_name("value")


SYNTAX = shared.PatternSyntax(
    loop=LOOP_SYNTAX,
    block_types=frozenset({"statement_block"}),
    function_types=syntax.FUNCTION_TYPES,
    pure_types=frozenset({"identifier", "member_expression", "property_identifier", "subscript_expression",
                          "number", "parenthesized_expression", "this", "private_property_identifier"}),
    literal_types=frozenset({"number", "string", "template_string", "true", "false", "null", "undefined"}),
    definition_types=frozenset({"function_declaration", "generator_function_declaration", "class_declaration",
                                "abstract_class_declaration", "lexical_declaration", "variable_declaration",
                                "export_statement", "interface_declaration", "type_alias_declaration",
                                "enum_declaration"}),
    class_types=frozenset({"class_declaration", "abstract_class_declaration", "class"}),
    nan_checks=lambda expr, language: (f"Number.isNaN({expr})", f"!Number.isNaN({expr})"),
    local_declaration=_local_declaration,
)


@implements("CS018", *JS)
def single_iteration_loop(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.single_iteration_loops(ctx, spec, SYNTAX)


@implements("CS019", *JS)
def self_comparison(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.self_comparisons(ctx, spec, SYNTAX)


@implements("CS020", *JS)
def collapsible_if(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.collapsible_ifs(ctx, spec, SYNTAX)


@implements("CS021", *JS)
def banner_comments(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.banner_comments(ctx, spec, SYNTAX)


@implements("CS031", *JS)
def placeholder_code(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.placeholder_code(ctx, spec)


@implements("CS044", *JS)
def elided_code(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.elided_code(ctx, spec)


@implements("CS045", *JS)
def placeholder_credential(ctx: TreeRuleContext, spec: RuleSpec):
    return shared.placeholder_credential(ctx, spec)
