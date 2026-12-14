"""Score the slop corpus: each entry's slop and clean version, and the rules that fire on each.

    uv run python benchmarks/slop_corpus.py            # table on stdout
    uv run python benchmarks/slop_corpus.py --json     # machine-readable
    uv run python benchmarks/slop_corpus.py --readme   # regenerate the corpus README from corpus.json

The corpus and what each entry teaches are described in tests/fixtures/slop-corpus/README.md.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from codeslop_engine import analyze

CORPUS = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "slop-corpus"


def load_manifest() -> list[dict]:
    return json.loads((CORPUS / "corpus.json").read_text())["entries"]


LANGUAGES = {"python": "Python", "javascript": "JavaScript", "typescript": "TypeScript", "c": "C", "cpp": "C++",
             "java": "Java", "go": "Go"}

README_HEAD = """\
# Slop corpus

Annotated examples of the code that coding assistants (and people in a hurry) tend to write, each next to a
clean rewrite. The corpus is what Code Slop's rules and its AI-style heuristic are checked against: every
entry says **why** the code is slop, **how** to fix it, and **how** Code Slop detects it.

Nothing here claims who wrote a piece of code. These patterns are common in generated code, but people
write them too, and a finding is about the code, never its author.

This file is generated from `corpus.json` by `uv run python benchmarks/slop_corpus.py --readme`.

## Layout

```
slop-corpus/
  corpus.json              # the index below, machine-readable (the tests read it)
  <language>/<entry>/
    slop.<ext>             # the pattern, written the way it shows up in practice
    clean.<ext>            # the same behaviour, written plainly
```

Each entry in `corpus.json` has `why`, `fix`, a `category` and a `detection`:

| Detection | Meaning |
|---|---|
| `rule` | The static rules listed in `rules` fire on `slop` and not on `clean` \
(enforced by `tests/integration/test_slop_corpus.py`). |
| `planned` | A rule is being written for it. |
| `estimate` | No rule: the pattern shows up in the per-function complexity estimate (for example O(n²)) \
rather than as a finding, because a rule could not tell it from legitimate code. |
| `heuristic` | Only a stylistic signal (`signals`), reported by the AI-style assessment as uncertain and \
never part of the quality score. |

Categories: `slop` (noise, ceremony, placeholder code), `efficiency` (work that a simple rewrite avoids) and
`reliability` (code that fails in ways the slop version hides).

Score the whole corpus with:

```bash
uv run python benchmarks/slop_corpus.py
```

## Index
"""


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _detected_by(e: dict) -> str:
    rules = ", ".join(e["rules"])
    extra = {"heuristic": "heuristic: " + ", ".join(e["signals"]), "estimate": "complexity estimate",
             "planned": "planned rule"}.get(e["detection"], "")
    return "; ".join(part for part in (rules, extra) if part)


def render_readme(entries: list[dict]) -> str:
    """The corpus README, generated from corpus.json so the two cannot drift apart."""
    out = [README_HEAD]
    for lang, name in LANGUAGES.items():
        rows = [e for e in entries if e["language"] == lang]
        if not rows:
            continue
        out += [f"\n### {name}\n", "| Entry | Category | Why it is slop | Fix | Detected by |", "|---|---|---|---|---|"]
        out += [f"| [{_cell(e['title'])}]({e['path']}/) | {e['category']} | {_cell(e['why'])} | {_cell(e['fix'])} "
                f"| {_detected_by(e)} |" for e in rows]
    measured = [e for e in entries if e.get("bench")]
    if measured:
        out += ["\n## Measured\n",
                "Efficiency entries are backed by measurements, not only by the complexity argument. Python entries "
                "were run with `codeslop bench <entry>/slop.py -F <function> -a <entry>/clean.py` on generated "
                "inputs; times are medians on one machine, so read the ratio, not the absolute numbers.\n",
                "| Entry | Tool | Function, input, n | Slop | Clean | Speed-up | Notes |",
                "|---|---|---|---|---|---|---|"]
        for e in measured:
            b = e["bench"]
            out.append(f"| [{_cell(e['title'])}]({e['path']}/) | {b['tool']} | `{b['function']}`, {b['input']}, "
                       f"{b['n']:,} | {b['slop']} | {b['clean']} | {b['speedup']} | {_cell(b['growth'])} |")
    return "\n".join(out) + "\n"


def score_entry(entry: dict) -> dict:
    out = {"id": entry["id"]}
    for variant in ("slop", "clean"):
        path = CORPUS / entry["path"] / entry[variant]
        report = analyze(path.read_text(), filename=path.name)
        out[variant] = {
            "score": round(report.score.overall, 1),
            "rules": sorted({f.rule_id for f in report.findings}),
        }
    return out


def main(argv: list[str]) -> int:
    if "--readme" in argv:
        (CORPUS / "README.md").write_text(render_readme(load_manifest()))
        return 0
    rows = [score_entry(e) for e in load_manifest()]
    if "--json" in argv:
        print(json.dumps(rows, indent=1))
        return 0
    print(f"{'entry':42} {'slop':>6} {'clean':>6}  rules on slop")
    for r in rows:
        print(f"{r['id']:42} {r['slop']['score']:>6} {r['clean']['score']:>6}  {', '.join(r['slop']['rules']) or '-'}")
    slop_avg = sum(r["slop"]["score"] for r in rows) / len(rows)
    clean_avg = sum(r["clean"]["score"] for r in rows) / len(rows)
    caught = sum(1 for r in rows if r["slop"]["rules"])
    print(f"\n{len(rows)} entries: mean slop score {slop_avg:.1f}, mean clean score {clean_avg:.1f}, "
          f"{caught} slop versions with at least one finding")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
