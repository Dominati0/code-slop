"""Score history: how each file's quality score changes over time (``analyze --record`` and ``codeslop history``).

Every ``analyze --record`` appends one line per analysed file to a JSON Lines file, by default
``.codeslop/history.jsonl`` in the current directory (``--history`` or ``$CODESLOP_HISTORY`` to change it). A file
is stored by its path relative to the folder that holds ``.codeslop``, so the history moves with the project. A
run whose file content and engine version are the same as the last entry for that file and tag adds nothing:
re-running on unchanged code does not pad the trend.

The optional tag groups runs, for example by assignment (``--tag tugas-3``). Nothing leaves the machine.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from codeslop_engine import AnalysisReport

DEFAULT_PATH = Path(".codeslop") / "history.jsonl"
SPARK = "▁▂▃▄▅▆▇█"


class HistoryError(Exception):
    """The history file cannot be read or written."""


def history_path(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit
    env = os.environ.get("CODESLOP_HISTORY")
    return Path(env) if env else DEFAULT_PATH


def _root(path: Path) -> Path:
    """The folder file paths are stored relative to: the parent of `.codeslop`, else the history file's folder."""
    parent = path.resolve().parent
    return parent.parent if parent.name == ".codeslop" else parent


def file_key(filename: str, path: Path) -> str:
    resolved = Path(filename).resolve()
    try:
        return resolved.relative_to(_root(path)).as_posix()
    except ValueError:
        return resolved.as_posix()


def load(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    entries = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HistoryError(f"cannot read {path}: {exc.strerror}") from None
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            raise HistoryError(f"{path}, line {number}: not valid JSON") from None
        if isinstance(entry, dict) and "file" in entry and "score" in entry:
            entries.append(entry)
    return entries


def entry_for(report: AnalysisReport, source: str, path: Path, tag: str | None, now: datetime | None = None,
              ) -> dict[str, Any] | None:
    if not report.parsed or report.score is None or report.filename is None:
        return None
    counts = {s: 0 for s in ("high", "medium", "low", "info")}
    for f in report.findings:
        counts[f.severity.value] += 1
    return {
        "time": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "file": file_key(report.filename, path),
        "tag": tag,
        "language": report.language,
        "score": report.score.overall,
        "dimensions": {d.dimension.value: round(d.score, 1) for d in report.score.dimensions},
        "findings": len(report.findings),
        "severity": counts,
        "code_lines": report.metrics.code_lines if report.metrics else None,
        "sha256": hashlib.sha256(source.encode()).hexdigest()[:16],
        "engine_version": report.engine_version,
    }


@dataclass
class RecordResult:
    added: list[dict[str, Any]]
    unchanged: list[str]
    previous: dict[str, float]  # file -> score of the entry before this one


def record(reports: list[AnalysisReport], sources: list[str], path: Path, tag: str | None = None,
           now: datetime | None = None) -> RecordResult:
    """Append one entry per changed file. Unchanged files (same content, engine and tag) are skipped."""
    existing = load(path)
    last: dict[tuple[str, str | None], dict[str, Any]] = {}
    for entry in existing:
        last[(entry["file"], entry.get("tag"))] = entry
    result = RecordResult([], [], {})
    for report, source in zip(reports, sources, strict=True):
        entry = entry_for(report, source, path, tag, now)
        if entry is None:
            continue
        before = last.get((entry["file"], tag))
        if before is not None:
            result.previous[entry["file"]] = before["score"]
            if before.get("sha256") == entry["sha256"] and before.get("engine_version") == entry["engine_version"]:
                result.unchanged.append(entry["file"])
                continue
        last[(entry["file"], tag)] = entry
        result.added.append(entry)
    if result.added:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                for entry in result.added:
                    fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError as exc:
            raise HistoryError(f"cannot write {path}: {exc.strerror}") from None
    return result


def select(entries: list[dict[str, Any]], files: list[str] | None = None, tag: str | None = None,
           ) -> dict[str, list[dict[str, Any]]]:
    """Entries grouped by file, oldest first, optionally only some files (keys or path prefixes) or one tag."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        if tag is not None and entry.get("tag") != tag:
            continue
        if files and not any(entry["file"] == f or entry["file"].startswith(f.rstrip("/") + "/") for f in files):
            continue
        grouped.setdefault(entry["file"], []).append(entry)
    for runs in grouped.values():
        runs.sort(key=lambda e: e["time"])
    return dict(sorted(grouped.items()))


def sparkline(scores: list[float], width: int = 24) -> str:
    """Scores 0–100 as block characters, the most recent ``width`` runs."""
    return "".join(SPARK[min(len(SPARK) - 1, int(s / 100 * len(SPARK)))] for s in scores[-width:])


def summary(runs: list[dict[str, Any]]) -> dict[str, Any]:
    scores = [r["score"] for r in runs]
    return {
        "runs": len(runs),
        "first": scores[0],
        "last": scores[-1],
        "best": max(scores),
        "change": round(scores[-1] - scores[0], 1),
        "first_time": runs[0]["time"],
        "last_time": runs[-1]["time"],
        "tags": sorted({r["tag"] for r in runs if r.get("tag")}),
    }
