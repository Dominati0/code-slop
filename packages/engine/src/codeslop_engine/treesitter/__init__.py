"""Shared Tree-sitter support for the languages parsed with it (JavaScript/TypeScript, C/C++).

Each language package (``js``, ``cfamily``) supplies its grammar loading, node-type knowledge, rules and
complexity estimator; this package holds what they share: node helpers, syntax-error reporting, the metrics
computation and the rule context. Nothing here imports ``tree_sitter`` itself, so the core engine still
imports without the optional extras.
"""
