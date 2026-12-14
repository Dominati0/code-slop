"""Run the engine test suite with the browser's Tree-sitter stand-in in place of py-tree-sitter.

The stand-in gets its trees from real py-tree-sitter here, flattened the same way the browser flattens
web-tree-sitter trees, so any attribute the engine needs and the stand-in lacks fails a test.

    uv run python apps/web/engine/check_shim.py [pytest args]
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import tree_sitter
import tree_sitter_c
import tree_sitter_cpp
import tree_sitter_go
import tree_sitter_java
import tree_sitter_javascript
import tree_sitter_typescript

sys.path.insert(0, str(Path(__file__).parent))
import codeslop_browser

_CAPSULES = {
    "javascript": tree_sitter_javascript.language,
    "typescript": tree_sitter_typescript.language_typescript,
    "tsx": tree_sitter_typescript.language_tsx,
    "c": tree_sitter_c.language,
    "cpp": tree_sitter_cpp.language,
    "java": tree_sitter_java.language,
    "go": tree_sitter_go.language,
}
_PARSERS: dict[str, tree_sitter.Parser] = {}


def flatten(grammar: str, source: str):
    """Same format as apps/web/src/lib/engine/flatten.ts, with UTF-8 byte offsets."""
    parser = _PARSERS.get(grammar)
    if parser is None:
        parser = _PARSERS[grammar] = tree_sitter.Parser(tree_sitter.Language(_CAPSULES[grammar]()))
    tree = parser.parse(source.encode("utf-8"))
    types: dict[str, int] = {}
    fields: dict[str, int] = {}
    ints: list[int] = []
    cursor = tree.walk()
    parents = [-1]
    count = 0
    while True:
        node = cursor.node
        field = cursor.field_name
        flags = (codeslop_browser.FLAG_NAMED if node.is_named else 0) | (
            codeslop_browser.FLAG_MISSING if node.is_missing else 0)
        ints += [types.setdefault(node.type, len(types)), flags, node.start_byte, node.end_byte,
                 node.start_point[0], node.end_point[0], parents[-1],
                 fields.setdefault(field, len(fields)) if field else -1]
        index = count
        count += 1
        if cursor.goto_first_child():
            parents.append(index)
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                return list(types), list(fields), ints, False
            parents.pop()


if __name__ == "__main__":
    codeslop_browser.install(flatten)
    assert sys.modules["tree_sitter"].Parser is codeslop_browser.Parser
    root = Path(__file__).resolve().parents[3]
    sys.exit(pytest.main([str(root / "tests"), "-q", "-p", "no:cacheprovider", *sys.argv[1:]]))
