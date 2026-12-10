"""Language detection and parsing.

Python is parsed with the standard-library ``ast`` module. Other languages
will be parsed with Tree-sitter in a later phase; until then they are reported
as unsupported rather than half-analysed.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import PurePath

from .models import SyntaxErrorInfo

SUPPORTED_LANGUAGES = ("python",)

_EXTENSIONS = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".hpp": "cpp",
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
    return "unknown"


@dataclass(frozen=True)
class ParseResult:
    language: str
    source: str
    tree: ast.Module | None
    error: SyntaxErrorInfo | None

    @property
    def ok(self) -> bool:
        return self.tree is not None


def parse(source: str, language: str) -> ParseResult:
    if language not in SUPPORTED_LANGUAGES:
        raise UnsupportedLanguageError(
            f"Language '{language}' is not supported yet. Supported: {', '.join(SUPPORTED_LANGUAGES)}."
        )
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
