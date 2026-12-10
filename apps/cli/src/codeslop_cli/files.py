"""Turning command-line paths into the list of files to analyse."""

from __future__ import annotations

from pathlib import Path

from codeslop_engine import SUPPORTED_LANGUAGES, detect_language

SKIP_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__", "build", "dist", ".tox",
             "coverage", ".next", ".nuxt", "out"}
#: Generated or declaration-only files skipped when walking a directory (still analysed when named explicitly).
SKIP_SUFFIXES = (".min.js", ".d.ts", ".d.mts", ".d.cts", ".bundle.js")


class InputError(Exception):
    """A path the user gave cannot be analysed. Maps to exit code 2."""


def collect_files(paths: list[Path]) -> list[Path]:
    """Expand directories recursively; explicit files must be in a supported language."""
    files: list[Path] = []
    for path in paths:
        if not path.exists():
            raise InputError(f"{path}: no such file or directory")
        if path.is_dir():
            files.extend(_walk(path))
        else:
            language = detect_language(path.name)
            if language not in SUPPORTED_LANGUAGES:
                supported = ", ".join(SUPPORTED_LANGUAGES)
                raise InputError(f"{path}: language '{language}' is not supported yet (supported: {supported})")
            files.append(path)
    unique = list(dict.fromkeys(files))
    if not unique:
        raise InputError("no supported source files found in the given paths")
    return unique


def _walk(root: Path) -> list[Path]:
    found = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).parts
        if any(part in SKIP_DIRS or part.startswith(".") for part in relative[:-1]):
            continue
        if path.name.endswith(SKIP_SUFFIXES):
            continue
        if path.is_file() and detect_language(path.name) in SUPPORTED_LANGUAGES:
            found.append(path)
    return found


def read_source(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise InputError(f"{path}: not valid UTF-8 text") from exc
    except OSError as exc:
        raise InputError(f"{path}: {exc.strerror}") from exc
