"""Language-independent logic behind the pattern rules (CS018–CS021), shared by every language's implementation."""

from __future__ import annotations

import re
from dataclasses import dataclass

#: A run of this many identical decoration characters makes a comment line decorative (`/* ====== */`).
BANNER_RUN = 8
_BANNER = re.compile(r"([=\-*#~+_/<>])\1{" + str(BANNER_RUN - 1) + ",}")
#: Banner blocks needed before CS021 reports anything.
MIN_BANNERS = 3


def iterations(start: int, op: str, bound: int, step: int) -> int | None:
    """How many times `for (i = start; i <op> bound; i += step)` runs, for step ±1; None if unbounded."""
    if step == 1:
        if op == "<":
            return max(0, bound - start)
        if op == "<=":
            return max(0, bound - start + 1)
        if op == "!=":
            return bound - start if bound >= start else None
    elif step == -1:
        if op == ">":
            return max(0, start - bound)
        if op == ">=":
            return max(0, start - bound + 1)
        if op == "!=":
            return start - bound if start >= bound else None
    return None


def range_length(args: list[int]) -> int:
    """len(range(*args)) for one to three integer arguments."""
    return len(range(*args))


def loop_message(count: int, what: str) -> tuple[str, str]:
    """(message, suggestion) for a loop that runs ``count`` (0 or 1) times."""
    if count == 0:
        return (f"{what} never runs: its bounds allow zero iterations.",
                "Delete the loop, or fix its bounds if it was meant to run.")
    return (f"{what} runs exactly once.",
            "Remove the loop and keep its body; a one-iteration loop only adds a counter and a condition.")


def self_comparison_message(expr: str, op: str, is_nan: str, not_nan: str) -> tuple[str, str]:
    """(message, suggestion) for `x <op> x`. ``is_nan`` / ``not_nan`` are the language's NaN tests for `x`."""
    if op in {"<", ">"}:
        return (f"`{expr} {op} {expr}` compares a value with itself and is always false.",
                "Remove the comparison, or compare with the value that was intended.")
    if op in {"!=", "!=="}:
        return (f"`{expr} {op} {expr}` compares a value with itself: it is false unless the value is NaN.",
                f"If this is a NaN check, write `{is_nan}`; otherwise remove the comparison.")
    return (f"`{expr} {op} {expr}` compares a value with itself: it is true unless the value is NaN.",
            f"If this is a NaN check, write `{not_nan}`; otherwise remove the comparison.")


def collapsible_message(lines: list[int]) -> str:
    """For a chain of `if`s without `else`, each the only statement of the one before."""
    if len(lines) == 2:
        return (f"The `if` on line {lines[1]} is the only statement of the `if` on line {lines[0]}; both guard the "
                "same block.")
    shown = ", ".join(str(line) for line in lines)
    return f"{len(lines)} nested `if`s (lines {shown}), none with an `else`, guard the same block."


@dataclass(frozen=True)
class CommentBlock:
    """Consecutive comment lines (one block comment, or adjacent line comments)."""

    start_line: int
    end_line: int
    text: str


def is_banner(block: CommentBlock) -> bool:
    return any(_BANNER.search(line) for line in block.text.splitlines())


@dataclass(frozen=True)
class BannerReport:
    banners: int
    single: int  # banners whose section holds at most one definition
    first_line: int


def banner_report(blocks: list[CommentBlock], definition_lines: list[int]) -> BannerReport | None:
    """Decorative banners that each head a section of at most one definition.

    ``definition_lines`` are the first lines of every function and class (methods and nested ones included).
    Reported when there are at least :data:`MIN_BANNERS` banners, at least that many and at least half of them
    label a section holding a single definition (or none), and there is a banner for at least every second
    definition: a heading per function repeats what the function's name already says and adds lines of
    decoration. Banners that group several definitions, as long modules often use them, are left alone.
    """
    banners = sorted((b for b in blocks if is_banner(b)), key=lambda b: b.start_line)
    if len(banners) < MIN_BANNERS or 2 * len(banners) < len(definition_lines):
        return None
    single: list[CommentBlock] = []
    for index, banner in enumerate(banners):
        end = banners[index + 1].start_line if index + 1 < len(banners) else float("inf")
        inside = sum(1 for line in definition_lines if banner.end_line < line < end)
        if inside <= 1:
            single.append(banner)
    if len(single) < MIN_BANNERS or 2 * len(single) < len(banners):
        return None
    return BannerReport(len(banners), len(single), single[0].start_line)


def banner_message(report: BannerReport) -> tuple[str, str]:
    return (f"{report.banners} decorative banner comments; {report.single} of them head a section holding a "
            "single definition.",
            "Drop the banners: a function's name already labels it. Keep a heading only where it groups several "
            "related definitions, and prefer a plain one-line comment.")
