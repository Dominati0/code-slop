"""``analyze --watch``: analyse again every time a watched file is saved.

Polling the files' modification time and size keeps this dependency-free and works the same on every system and
editor (including editors that save by replacing the file). New files in a watched folder are picked up; deleted
ones are dropped. Only the files that changed are analysed again.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from .files import InputError, collect_files

Stamp = tuple[int, int]  # (mtime_ns, size)


def snapshot(paths: list[Path]) -> dict[Path, Stamp]:
    stamps = {}
    for path in collect_files(paths):
        try:
            st = path.stat()
        except OSError:
            continue  # deleted between listing and stat: picked up on the next poll
        stamps[path] = (st.st_mtime_ns, st.st_size)
    return stamps


def changed(before: dict[Path, Stamp], after: dict[Path, Stamp]) -> list[Path]:
    return [p for p, stamp in after.items() if before.get(p) != stamp]


def watch(paths: list[Path], on_change: Callable[[list[Path], list[Path], list[Path]], None],
          on_error: Callable[[str], None], *, interval: float = 0.5, max_cycles: int | None = None,
          sleep: Callable[[float], None] = time.sleep) -> None:
    """Call ``on_change(changed, removed, all_files)`` at start and after every save, until interrupted.

    ``max_cycles`` (tests) stops after that many polls. A Ctrl+C ends the loop quietly.
    """
    previous: dict[Path, Stamp] = {}
    error: str | None = None
    cycles = 0
    try:
        while max_cycles is None or cycles < max_cycles:
            cycles += 1
            try:
                current = snapshot(paths)
            except InputError as exc:
                if str(exc) != error:  # say it once, not on every poll
                    error = str(exc)
                    on_error(error)
                sleep(interval)
                continue
            error = None
            updated = changed(previous, current)
            removed = [p for p in previous if p not in current]
            if updated or removed:
                # a save can arrive in several writes: wait until the file stops changing before reading it
                sleep(min(interval, 0.15))
                try:
                    settled = snapshot(paths)
                except InputError:
                    settled = current
                if settled != current:
                    continue
                on_change(updated, removed, sorted(current))
            previous = current
            sleep(interval)
    except KeyboardInterrupt:
        return
