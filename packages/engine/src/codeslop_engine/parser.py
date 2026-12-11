"""Language detection and parsing.

Python is parsed with the standard-library ``ast`` module. JavaScript and
TypeScript are parsed with Tree-sitter when the optional ``javascript`` extra is
installed, C and C++ when the optional ``cpp`` extra is, Java and Go when the
``java`` and ``go`` extras are. Every other language is reported as unsupported
rather than half-analysed.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import PurePath
from typing import Any

from .cfamily import parser as c_parser
from .golang import parser as go_parser
from .java import parser as java_parser
from .js import parser as js_parser
from .models import SyntaxErrorInfo

#: Languages this installation can analyse. Every language but Python needs an optional Tree-sitter extra.
SUPPORTED_LANGUAGES: tuple[str, ...] = (
    "python",
    *(js_parser.JS_LANGUAGES if js_parser.available() else ()),
    *(c_parser.C_LANGUAGES if c_parser.available() else ()),
    *(java_parser.JAVA_LANGUAGES if java_parser.available() else ()),
    *(go_parser.GO_LANGUAGES if go_parser.available() else ()),
)
_INSTALL_HINTS = {
    **dict.fromkeys(js_parser.JS_LANGUAGES, js_parser.INSTALL_HINT),
    **dict.fromkeys(c_parser.C_LANGUAGES, c_parser.INSTALL_HINT),
    **dict.fromkeys(java_parser.JAVA_LANGUAGES, java_parser.INSTALL_HINT),
    **dict.fromkeys(go_parser.GO_LANGUAGES, go_parser.INSTALL_HINT),
}

_EXTENSIONS = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".mts": "typescript",
    ".cts": "typescript",
    ".tsx": "typescript",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".c++": "cpp",
    ".hpp": "cpp",
    ".hh": "cpp",
    ".hxx": "cpp",
    ".h++": "cpp",
    ".ipp": "cpp",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
}


class UnsupportedLanguageError(ValueError):
    pass


def detect_language(filename: str | None = None, source: str | None = None) -> str:
    """Best-effort language detection: file extension first, then shebang."""
    if filename:
        lang = _EXTENSIONS.get(PurePath(filename).suffix.lower())
        if lang:
            return lang
    if source:
        first = source.lstrip().splitlines()[0] if source.strip() else ""
        if first.startswith("#!") and "python" in first:
            return "python"
        if first.startswith("#!") and ("node" in first or "deno" in first or "bun" in first):
            return "javascript"
    return "unknown"


@dataclass(frozen=True)
class ParseResult:
    language: str
    source: str
    tree: ast.Module | Any | None  # ast.Module for Python, a tree_sitter.Tree for the Tree-sitter languages
    error: SyntaxErrorInfo | None

    @property
    def ok(self) -> bool:
        return self.tree is not None


def parse(source: str, language: str, filename: str | None = None) -> ParseResult:
    if language not in SUPPORTED_LANGUAGES:
        hint = f" {_INSTALL_HINTS[language]}" if language in _INSTALL_HINTS else ""
        raise UnsupportedLanguageError(
            f"Language '{language}' is not supported yet. Supported: {', '.join(SUPPORTED_LANGUAGES)}.{hint}"
        )
    if language in js_parser.JS_LANGUAGES:
        tree, error = js_parser.parse_js(source, language, filename)
        return ParseResult(language=language, source=source, tree=tree, error=error)
    if language in c_parser.C_LANGUAGES:
        tree, error = c_parser.parse_c(source, language, filename)
        return ParseResult(language=language, source=source, tree=tree, error=error)
    if language in java_parser.JAVA_LANGUAGES:
        tree, error = java_parser.parse_java(source)
        return ParseResult(language=language, source=source, tree=tree, error=error)
    if language in go_parser.GO_LANGUAGES:
        tree, error = go_parser.parse_go(source)
        return ParseResult(language=language, source=source, tree=tree, error=error)
    try:
        tree = ast.parse(source, type_comments=False)
    except SyntaxError as exc:
        return ParseResult(
            language=language,
            source=source,
            tree=None,
            error=SyntaxErrorInfo(
                message=exc.msg,
                line=exc.lineno,
                column=exc.offset,
                text=exc.text.rstrip("\n") if exc.text else None,
            ),
        )
    return ParseResult(language=language, source=source, tree=tree, error=None)
