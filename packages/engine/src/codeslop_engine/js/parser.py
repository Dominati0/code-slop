"""Tree-sitter parsing for JavaScript and TypeScript.

Tree-sitter always produces a tree, inserting ERROR and MISSING nodes where the source is invalid. The
engine treats any such node as a syntax error, exactly like a Python ``SyntaxError``: the report says
``parsed: false`` and nothing is analysed from a guessed tree.
"""

from __future__ import annotations

import importlib.util
from functools import cache
from pathlib import PurePath
from typing import Any

from ..models import SyntaxErrorInfo

JS_LANGUAGES = ("javascript", "typescript")
INSTALL_HINT = "Install the optional parser with `pip install codeslop-engine[javascript]`."


@cache
def available() -> bool:
    """True when the Tree-sitter runtime and both grammars are importable."""
    return all(importlib.util.find_spec(m) is not None
               for m in ("tree_sitter", "tree_sitter_javascript", "tree_sitter_typescript"))


@cache
def _parser(grammar: str) -> Any:
    import tree_sitter

    if grammar == "javascript":
        import tree_sitter_javascript as module

        capsule = module.language()
    else:
        import tree_sitter_typescript as module

        capsule = module.language_tsx() if grammar == "tsx" else module.language_typescript()
    return tree_sitter.Parser(tree_sitter.Language(capsule))


def _grammars(language: str, filename: str | None) -> list[str]:
    """Grammars to try, in order. TypeScript and TSX disagree on `<T>expr` casts versus JSX, so a TypeScript
    snippet without a telling extension is tried with both."""
    if language == "javascript":
        return ["javascript"]  # this grammar also accepts JSX
    suffix = PurePath(filename).suffix.lower() if filename else ""
    if suffix == ".tsx":
        return ["tsx"]
    if suffix in {".ts", ".mts", ".cts"}:
        return ["typescript"]
    return ["typescript", "tsx"]


def parse_js(source: str, language: str, filename: str | None) -> tuple[Any | None, SyntaxErrorInfo | None]:
    """Return ``(tree, None)`` for valid source, or ``(None, error)`` for the first syntax error."""
    data = source.encode("utf-8")
    first_error: SyntaxErrorInfo | None = None
    for grammar in _grammars(language, filename):
        tree = _parser(grammar).parse(data)
        if not tree.root_node.has_error:
            return tree, None
        if first_error is None:
            first_error = _syntax_error(tree.root_node, source)
    return None, first_error


def _syntax_error(root: Any, source: str) -> SyntaxErrorInfo:
    node = _first_problem(root) or root
    row, col = node.start_point
    lines = source.splitlines()
    line_text = lines[row] if row < len(lines) else None
    if node.is_missing:
        message = f"expected `{node.type}`"
    else:
        text = node.text.decode("utf-8", "replace").strip().splitlines()
        snippet = text[0][:30] if text else ""
        message = f"unexpected `{snippet}`" if snippet else "invalid syntax"
    return SyntaxErrorInfo(message=message, line=row + 1, column=col + 1, text=line_text)


def _first_problem(root: Any) -> Any | None:
    """The first ERROR or MISSING node in document order."""
    stack = [root]
    while stack:
        node = stack.pop()
        if node.is_error or node.is_missing:
            return node
        if node.has_error:
            stack.extend(reversed(node.children))
    return None
