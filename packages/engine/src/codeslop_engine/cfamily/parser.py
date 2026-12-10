"""Tree-sitter parsing for C and C++.

Files are analysed one at a time without running the preprocessor, as Tree-sitter reads them: macros are
not expanded and `#if` branches are all parsed. Real C and C++ code is full of macros the grammar cannot
read (`LUA_API int f(void)`, `class EXPORT Name`, `GUARDED_BY(mu)`), so unlike JavaScript a tree with a few
unreadable spots is still analysed: Tree-sitter isolates each spot in an ERROR node, the report lists them
as a limitation, and every function containing one gets an "unknown" complexity estimate. A file whose
unreadable spots cover more than :data:`MAX_ERROR_SHARE` of its text is reported as a syntax error.
"""

from __future__ import annotations

import importlib.util
from functools import cache
from pathlib import PurePath
from typing import Any

from ..models import SyntaxErrorInfo
from ..treesitter.nodes import Node, iter_problems, line_of, syntax_error

C_LANGUAGES = ("c", "cpp")
INSTALL_HINT = "Install the optional parser with `pip install codeslop-engine[cpp]`."
#: Above this share of unreadable bytes the tree is not trusted at all.
MAX_ERROR_SHARE = 0.25


@cache
def available() -> bool:
    return all(importlib.util.find_spec(m) is not None for m in ("tree_sitter", "tree_sitter_c", "tree_sitter_cpp"))


@cache
def _parser(grammar: str) -> Any:
    import tree_sitter

    if grammar == "c":
        import tree_sitter_c as module
    else:
        import tree_sitter_cpp as module
    return tree_sitter.Parser(tree_sitter.Language(module.language()))


def _grammars(language: str, filename: str | None) -> list[str]:
    """A `.h` header may be C or C++: it is tried with the C grammar, then the C++ one."""
    if language == "cpp":
        return ["cpp"]
    suffix = PurePath(filename).suffix.lower() if filename else ""
    return ["c", "cpp"] if suffix == ".h" else ["c"]


def _error_bytes(root: Node) -> int:
    return sum(max(1, n.end_byte - n.start_byte) for n in iter_problems(root))


def parse_c(source: str, language: str, filename: str | None) -> tuple[Any | None, SyntaxErrorInfo | None]:
    """The tree with the fewest unreadable bytes among the candidate grammars, or a syntax error when even
    that tree is mostly unreadable."""
    data = source.encode("utf-8")
    best: tuple[int, Any] | None = None
    for grammar in _grammars(language, filename):
        tree = _parser(grammar).parse(data)
        if not tree.root_node.has_error:
            return tree, None
        bad = _error_bytes(tree.root_node)
        if best is None or bad < best[0]:
            best = (bad, tree)
    assert best is not None
    bad, tree = best
    if tree.root_node.is_error or bad > MAX_ERROR_SHARE * max(1, len(data)):
        return None, syntax_error(tree.root_node, source)
    return tree, None


def unreadable_spots(root: Node) -> list[Node]:
    """ERROR / MISSING nodes left in an analysed tree (usually macros the grammar cannot read)."""
    return list(iter_problems(root)) if root.has_error else []


def describe_unreadable(root: Node) -> str | None:
    """A limitation line for the report, or None when the whole file was readable."""
    spots = unreadable_spots(root)
    if not spots:
        return None
    lines = sorted({line_of(n) for n in spots})
    shown = ", ".join(str(n) for n in lines[:5]) + (", …" if len(lines) > 5 else "")
    return (f"Tree-sitter could not read {len(spots)} spot(s) without the preprocessor (line(s) {shown}), usually "
            "macros; functions containing one get an unknown complexity estimate and rules skip them.")
