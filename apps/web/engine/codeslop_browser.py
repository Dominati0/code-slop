"""Run the Code Slop engine inside the browser (Pyodide) for the static GitHub Pages build.

Two parts:

1. A small, pure-Python stand-in for the parts of ``py-tree-sitter`` the engine uses. The browser parses
   with ``web-tree-sitter`` (the same grammar versions, compiled to WebAssembly), flattens the tree in one
   pass and hands it over; this module rebuilds nodes with the same attributes (``type``,
   ``child_by_field_name``, UTF-8 byte offsets, ...). The engine itself is unchanged.
2. The JSON answers of the HTTP API's read-only endpoints (``health``, ``methodology``, ``analyze``,
   ``compare``), built from the same engine calls. AI and benchmarks do not exist in the browser build.

Flattened tree format (see ``apps/web/src/lib/engine/flatten.ts``): a list of node type names, a list of
field names, and an int list with ``NODE_INTS`` ints per node in pre-order:
``type index, flags, start, end, start row, end row, parent index (-1 for the root), field index (-1)``.
``start``/``end`` are UTF-16 code-unit offsets when ``utf16`` is true (web-tree-sitter), else UTF-8 bytes.
"""

from __future__ import annotations

import importlib.machinery
import json
import sys
import types
from collections.abc import Callable, Sequence
from typing import Any

NODE_INTS = 8
FLAG_NAMED, FLAG_MISSING = 1, 2

#: Grammar names the browser can parse, by the module the engine imports.
GRAMMAR_MODULES = {
    "tree_sitter_javascript": {"language": "javascript"},
    "tree_sitter_typescript": {"language_typescript": "typescript", "language_tsx": "tsx"},
    "tree_sitter_c": {"language": "c"},
    "tree_sitter_cpp": {"language": "cpp"},
    "tree_sitter_java": {"language": "java"},
    "tree_sitter_go": {"language": "go"},
}

# A backend takes (grammar, source text) and returns (type names, field names, ints, utf16).
Backend = Callable[[str, str], tuple[Sequence[str], Sequence[str], Sequence[int], bool]]


class _Tree:
    __slots__ = (
        "_children",
        "_data",
        "_ecols",
        "_ends",
        "_fields",
        "_has_error",
        "_ints",
        "_nodes",
        "_scols",
        "_starts",
        "_types",
        "root_node",
    )

    def __init__(self, data: bytes, source: str, flat: tuple[Sequence[str], Sequence[str], Sequence[int], bool]):
        type_names, field_names, ints, utf16 = flat
        self._data, self._types, self._fields = data, list(type_names), list(field_names)
        self._ints = list(ints)
        count = len(self._ints) // NODE_INTS
        to_byte = _utf16_to_utf8(source) if utf16 else None
        line_starts = [0]
        line_starts.extend(i + 1 for i, b in enumerate(data) if b == 0x0A)
        starts, ends, scols, ecols = [0] * count, [0] * count, [0] * count, [0] * count
        children: list[list[int]] = [[] for _ in range(count)]
        ints_ = self._ints
        for i in range(count):
            base = i * NODE_INTS
            start, end = ints_[base + 2], ints_[base + 3]
            if to_byte is not None:
                start, end = to_byte[start], to_byte[end]
            starts[i], ends[i] = start, end
            scols[i] = start - line_starts[ints_[base + 4]]
            ecols[i] = end - line_starts[ints_[base + 5]]
            parent = ints_[base + 6]
            if parent >= 0:
                children[parent].append(i)
        has_error = [False] * count
        for i in range(count - 1, -1, -1):  # pre-order: every child comes after its parent
            base = i * NODE_INTS
            if (has_error[i] or self._types[ints_[base]] == "ERROR" or ints_[base + 1] & FLAG_MISSING):
                has_error[i] = True
                parent = ints_[base + 6]
                if parent >= 0:
                    has_error[parent] = True
        self._starts, self._ends, self._scols, self._ecols = starts, ends, scols, ecols
        self._children, self._has_error = children, has_error
        self._nodes: dict[int, Node] = {}
        self.root_node = self.node(0)

    def node(self, index: int) -> Node:
        found = self._nodes.get(index)
        if found is None:
            found = self._nodes[index] = Node(self, index)
        return found


def _utf16_to_utf8(source: str) -> list[int]:
    """UTF-8 byte offset for every UTF-16 code-unit offset of ``source`` (one past the end included)."""
    out: list[int] = []
    byte = 0
    for ch in source:
        code = ord(ch)
        if code < 0x80:
            out.append(byte)
            byte += 1
        elif code < 0x800:
            out.append(byte)
            byte += 2
        elif code < 0x10000:
            out.append(byte)
            byte += 3
        else:  # two UTF-16 code units, four UTF-8 bytes
            out.extend((byte, byte))
            byte += 4
    out.append(byte)
    return out


class Node:
    """The subset of ``tree_sitter.Node`` the engine uses, with the same semantics."""

    __slots__ = ("_index", "_tree")

    def __init__(self, tree: _Tree, index: int):
        self._tree, self._index = tree, index

    def _int(self, offset: int) -> int:
        return self._tree._ints[self._index * NODE_INTS + offset]

    @property
    def id(self) -> int:
        return self._index

    @property
    def type(self) -> str:
        return self._tree._types[self._int(0)]

    @property
    def grammar_name(self) -> str:
        return self.type

    @property
    def is_named(self) -> bool:
        return bool(self._int(1) & FLAG_NAMED)

    @property
    def is_missing(self) -> bool:
        return bool(self._int(1) & FLAG_MISSING)

    @property
    def is_error(self) -> bool:
        return self.type == "ERROR"

    @property
    def has_error(self) -> bool:
        return self._tree._has_error[self._index]

    @property
    def start_byte(self) -> int:
        return self._tree._starts[self._index]

    @property
    def end_byte(self) -> int:
        return self._tree._ends[self._index]

    @property
    def start_point(self) -> tuple[int, int]:
        return (self._int(4), self._tree._scols[self._index])

    @property
    def end_point(self) -> tuple[int, int]:
        return (self._int(5), self._tree._ecols[self._index])

    @property
    def text(self) -> bytes:
        return self._tree._data[self.start_byte:self.end_byte]

    @property
    def parent(self) -> Node | None:
        parent = self._int(6)
        return self._tree.node(parent) if parent >= 0 else None

    @property
    def children(self) -> list[Node]:
        return [self._tree.node(i) for i in self._tree._children[self._index]]

    @property
    def named_children(self) -> list[Node]:
        tree = self._tree
        return [tree.node(i) for i in tree._children[self._index] if tree._ints[i * NODE_INTS + 1] & FLAG_NAMED]

    @property
    def child_count(self) -> int:
        return len(self._tree._children[self._index])

    @property
    def named_child_count(self) -> int:
        return len(self.named_children)

    def child(self, index: int) -> Node | None:
        kids = self._tree._children[self._index]
        return self._tree.node(kids[index]) if 0 <= index < len(kids) else None

    def named_child(self, index: int) -> Node | None:
        kids = self.named_children
        return kids[index] if 0 <= index < len(kids) else None

    def _field_index(self, name: str) -> int:
        try:
            return self._tree._fields.index(name)
        except ValueError:
            return -2  # never matches a child (-1 means "no field")

    def child_by_field_name(self, name: str) -> Node | None:
        field = self._field_index(name)
        tree = self._tree
        for i in tree._children[self._index]:
            if tree._ints[i * NODE_INTS + 7] == field:
                return tree.node(i)
        return None

    def children_by_field_name(self, name: str) -> list[Node]:
        field = self._field_index(name)
        tree = self._tree
        return [tree.node(i) for i in tree._children[self._index] if tree._ints[i * NODE_INTS + 7] == field]

    def field_name_for_child(self, index: int) -> str | None:
        kids = self._tree._children[self._index]
        if not 0 <= index < len(kids):
            return None
        field = self._tree._ints[kids[index] * NODE_INTS + 7]
        return self._tree._fields[field] if field >= 0 else None

    def _sibling(self, step: int, named: bool) -> Node | None:
        parent = self._int(6)
        if parent < 0:
            return None
        kids = self._tree._children[parent]
        pos = kids.index(self._index) + step
        while 0 <= pos < len(kids):
            node = self._tree.node(kids[pos])
            if not named or node.is_named:
                return node
            pos += step
        return None

    @property
    def next_sibling(self) -> Node | None:
        return self._sibling(1, False)

    @property
    def prev_sibling(self) -> Node | None:
        return self._sibling(-1, False)

    @property
    def next_named_sibling(self) -> Node | None:
        return self._sibling(1, True)

    @property
    def prev_named_sibling(self) -> Node | None:
        return self._sibling(-1, True)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Node) and other._tree is self._tree and other._index == self._index

    def __hash__(self) -> int:
        return hash((id(self._tree), self._index))

    def __repr__(self) -> str:
        return f"<Node type={self.type} start_point={self.start_point} end_point={self.end_point}>"


class Language:
    def __init__(self, grammar: str):
        self.name = grammar


class Parser:
    backend: Backend | None = None

    def __init__(self, language: Language | None = None):
        self.language = language

    def parse(self, data: bytes) -> _Tree:
        if Parser.backend is None or self.language is None:
            raise RuntimeError("No Tree-sitter backend is installed.")
        source = data.decode("utf-8")
        return _Tree(data, source, Parser.backend(self.language.name, source))


def install(backend: Backend) -> None:
    """Make ``import tree_sitter`` and the grammar modules resolve to this stand-in, parsing with ``backend``."""
    Parser.backend = backend
    core = types.ModuleType("tree_sitter")
    core.Parser, core.Language, core.Node = Parser, Language, Node
    modules = {"tree_sitter": core}
    for name, functions in GRAMMAR_MODULES.items():
        module = types.ModuleType(name)
        for function, grammar in functions.items():
            setattr(module, function, (lambda g: lambda: g)(grammar))
        modules[name] = module
    for name, module in modules.items():
        module.__spec__ = importlib.machinery.ModuleSpec(name, None)
        sys.modules[name] = module


# --- The API's read-only endpoints, as JSON strings -------------------------------------------------------

class EngineError(Exception):
    """An error the web app shows like an HTTP error: ``status`` and a message."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status


def _guarded(fn: Callable[[], Any]) -> str:
    from codeslop_engine import SourceTooLargeError, UnsupportedLanguageError

    try:
        return json.dumps({"ok": True, "body": fn()})
    except SourceTooLargeError as exc:
        return json.dumps({"ok": False, "status": 413, "detail": str(exc)})
    except UnsupportedLanguageError as exc:
        return json.dumps({"ok": False, "status": 400, "detail": str(exc)})


def health() -> str:
    import codeslop_engine

    return _guarded(lambda: {
        "status": "ok",
        "api_version": codeslop_engine.__version__,
        "engine_version": codeslop_engine.__version__,
        "supported_languages": list(codeslop_engine.SUPPORTED_LANGUAGES),
        "ai": {"enabled": False, "provider": None, "model": None, "destination": None},
        "benchmarks": {"enabled": False, "network_isolated": None, "input_kinds": [], "max_n": 0},
    })


def methodology() -> str:
    from codeslop_engine import all_rules, rule_languages
    from codeslop_engine.complexity import BASE_ASSUMPTION, SPACE_ASSUMPTION
    from codeslop_engine.scoring import FORMULA, LIMITATIONS, SEVERITY_POINTS, WEIGHTS

    return _guarded(lambda: {
        "formula": FORMULA,
        "weights": {d.value: w for d, w in WEIGHTS.items()},
        "severity_points": {s.value: p for s, p in SEVERITY_POINTS.items()},
        "limitations": LIMITATIONS,
        "complexity_assumptions": [BASE_ASSUMPTION, SPACE_ASSUMPTION],
        "rules": [{"rule_id": r.rule_id, "name": r.name, "dimension": r.dimension.value,
                   "description": r.description, "rationale": r.rationale, "languages": rule_languages(r.rule_id)}
                  for r in all_rules()],
    })


MAX_SOURCE_BYTES = 200_000
_GRAMMARS = {"javascript": ["javascript"], "typescript": ["typescript", "tsx"], "c": ["c", "cpp"], "cpp": ["cpp"],
             "java": ["java"], "go": ["go"]}


def grammars_for(source: str, filename: str | None, language: str | None) -> list[str]:
    """The grammars a request may need, so the browser can load them before the (synchronous) analysis."""
    from codeslop_engine import detect_language

    if not language:
        language = detect_language(filename, source) if filename else "python"
    return _GRAMMARS.get(language, [])


def analyze(source: str, filename: str | None, language: str | None) -> str:
    from codeslop_engine import EngineConfig
    from codeslop_engine import analyze as run

    language = language or ("python" if not filename else None)
    config = EngineConfig(max_source_bytes=MAX_SOURCE_BYTES)
    return _guarded(lambda: run(source, filename=filename, language=language, config=config).to_dict())


def compare(original: str, proposed: str, filename: str | None) -> str:
    from codeslop_engine import EngineConfig
    from codeslop_engine import compare as run

    config = EngineConfig(max_source_bytes=MAX_SOURCE_BYTES)
    return _guarded(lambda: run(original, proposed, filename=filename, config=config).to_dict())


def fix(source: str, filename: str | None, language: str | None) -> str:
    """Plan, apply and verify the automatic fixes (the CLI's ``--fix``), without writing anything."""
    from codeslop_engine import EngineConfig
    from codeslop_engine.fixes import fix_payload

    language = language or ("python" if not filename else None)
    config = EngineConfig(max_source_bytes=MAX_SOURCE_BYTES)
    return _guarded(lambda: fix_payload(source, filename=filename, language=language, config=config))


def lessons(rule_ids: str, language: str | None, lang: str | None) -> str:
    """The ``--learn`` lessons for a comma-separated list of rule ids, in English (``en``) or Indonesian (``id``)."""
    from codeslop_engine.lessons import lessons_payload

    return _guarded(lambda: lessons_payload([r for r in (rule_ids or "").split(",") if r], language or "python",
                                            lang or "en"))
