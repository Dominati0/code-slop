"""Tree-sitter parsing for Go.

Go has no preprocessor, so as for JavaScript and Java any ERROR or MISSING node makes the file a syntax
error: nothing is analysed from a guessed tree. The grammar (tree-sitter-go 0.25) reads Go 1.24, generics
included.
"""

from __future__ import annotations

import importlib.util
from functools import cache
from typing import Any

from ..models import SyntaxErrorInfo
from ..treesitter.nodes import parse_with

GO_LANGUAGES = ("go",)
INSTALL_HINT = "Install the optional parser with `pip install codeslop-engine[go]`."


@cache
def available() -> bool:
    return all(importlib.util.find_spec(m) is not None for m in ("tree_sitter", "tree_sitter_go"))


@cache
def _parser() -> Any:
    import tree_sitter
    import tree_sitter_go as module

    return tree_sitter.Parser(tree_sitter.Language(module.language()))


def parse_go(source: str) -> tuple[Any | None, SyntaxErrorInfo | None]:
    """Return ``(tree, None)`` for valid source, or ``(None, error)`` for the first syntax error."""
    return parse_with([_parser()], source)
