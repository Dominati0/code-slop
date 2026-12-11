"""Tree-sitter parsing for Java.

Java has no preprocessor, so as for JavaScript any ERROR or MISSING node makes the file a syntax error: the
report says ``parsed: false`` and nothing is analysed from a guessed tree. The grammar (tree-sitter-java
0.23) reads Java 21, including records, sealed types, pattern matching and switch expressions.
"""

from __future__ import annotations

import importlib.util
from functools import cache
from typing import Any

from ..models import SyntaxErrorInfo
from ..treesitter.nodes import parse_with

JAVA_LANGUAGES = ("java",)
INSTALL_HINT = "Install the optional parser with `pip install codeslop-engine[java]`."


@cache
def available() -> bool:
    return all(importlib.util.find_spec(m) is not None for m in ("tree_sitter", "tree_sitter_java"))


@cache
def _parser() -> Any:
    import tree_sitter
    import tree_sitter_java as module

    return tree_sitter.Parser(tree_sitter.Language(module.language()))


def parse_java(source: str) -> tuple[Any | None, SyntaxErrorInfo | None]:
    """Return ``(tree, None)`` for valid source, or ``(None, error)`` for the first syntax error."""
    return parse_with([_parser()], source)
