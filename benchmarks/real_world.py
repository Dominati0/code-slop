"""Calibrate rules and AI-style signals against real-world code: how often does each one fire, and where?

    uv run python benchmarks/real_world.py DIR [DIR ...]                 # counts per rule and signal
    uv run python benchmarks/real_world.py DIR --only CS044,AIS014 -n 20 # and up to 20 hits of each, to read
    uv run python benchmarks/real_world.py DIR --include-tests           # tests are skipped by default

Point it at shallow clones of well-maintained projects (Django, Flask, Express, Redis, …). A pattern that is
meant to catch slop should be rare there, and every hit should be worth reading: this is how the numbers in
docs/rules.md ("Real-world check: …") and docs/ai-style.md are produced.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

from codeslop_engine import analyze
from codeslop_engine.parser import _EXTENSIONS, SUPPORTED_LANGUAGES
from codeslop_engine.placeholders import skips_file

_SKIP_DIRS = {"node_modules", ".git", "dist", "build", "out", "vendor", "third_party", "third-party", ".venv",
              "compiled", "deps"}
MAX_BYTES = 300_000


def source_files(roots: list[Path], include_tests: bool):
    for root in roots:
        for path in sorted(root.rglob("*")):
            if _EXTENSIONS.get(path.suffix.lower()) not in SUPPORTED_LANGUAGES or not path.is_file():
                continue
            parts = set(path.relative_to(root).parts[:-1])
            if parts & _SKIP_DIRS or path.name.endswith((".min.js", ".d.ts")):
                continue
            if not include_tests and skips_file(str(path.relative_to(root))):
                continue
            if path.stat().st_size > MAX_BYTES:
                continue
            yield path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("roots", nargs="+", type=Path)
    parser.add_argument("--only", default="", help="comma-separated rule / signal IDs to list hits for")
    parser.add_argument("-n", type=int, default=10, help="hits to list per ID (with --only)")
    parser.add_argument("--include-tests", action="store_true")
    args = parser.parse_args(argv)
    only = {x.strip() for x in args.only.split(",") if x.strip()}

    files = 0
    rule_files: Counter[str] = Counter()
    rule_hits: Counter[str] = Counter()
    levels: Counter[str] = Counter()
    examples: dict[str, list[str]] = defaultdict(list)
    for path in source_files(args.roots, args.include_tests):
        try:
            source = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        report = analyze(source, filename=str(path))
        if not report.parsed:
            continue
        files += 1
        levels[report.ai_style.assessment] += 1
        seen: set[str] = set()
        for f in report.findings:
            rule_hits[f.rule_id] += 1
            seen.add(f.rule_id)
            if f.rule_id in only and len(examples[f.rule_id]) < args.n:
                examples[f.rule_id].append(f"{path}:{f.location.line}: {f.evidence.strip()[:120]}")
        for s in report.ai_style.signals:
            if s.signal_id.startswith("AIS"):
                rule_hits[s.signal_id] += len(s.lines)
                seen.add(s.signal_id)
                if s.signal_id in only and len(examples[s.signal_id]) < args.n:
                    shown = source.splitlines()[s.lines[0] - 1].strip()[:120] if s.lines else ""
                    examples[s.signal_id].append(f"{path}:{s.lines}: {shown}")
        rule_files.update(seen)

    print(f"{files} files parsed")
    print("assessment: " + ", ".join(f"{k} {v} ({v / max(files, 1):.1%})" for k, v in levels.most_common()))
    print(f"{'id':8} {'files':>7} {'hits':>7}")
    for rule_id in sorted(rule_files):
        if not only or rule_id in only:
            print(f"{rule_id:8} {rule_files[rule_id]:7} {rule_hits[rule_id]:7}")
    for rule_id in sorted(examples):
        print(f"\n== {rule_id}")
        for line in examples[rule_id]:
            print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
