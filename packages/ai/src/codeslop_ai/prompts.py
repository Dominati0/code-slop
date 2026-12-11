"""Structured prompts. The model sees the engine's evidence and is told to stay within it."""

from __future__ import annotations

import json
from typing import Any

from codeslop_engine import AnalysisReport

GROUND_RULES = """\
You are the reasoning layer of Code Slop, a code-quality tool. A deterministic static analysis engine has already \
analysed the code; its findings and metrics are given to you as JSON. Your job is to explain and improve, not to \
re-score.

Rules you must follow:
- Base every statement on the code and the engine evidence provided. Refer to engine findings by their numeric id.
- Never invent compiler errors, test results, benchmark numbers or performance measurements.
- Only state a Big-O complexity if the engine reported it for that function. If the engine says "unknown", say the \
complexity is not established statically rather than guessing.
- Do not produce a quality score.
- Line numbers refer to the numbered source provided.
- Be concise and concrete. Prefer the simplest correct fix."""

AI_STYLE_RULES = """\
For the AI-style pattern assessment: you cannot know who or what wrote this code, and you must not claim it was \
AI-generated. Report only observable stylistic signals that are commonly associated with machine-generated code. \
The engine has already detected some deterministically (engine_evidence.style_signals); confirm the ones the code \
supports, cite their lines, and drop any you find unconvincing. Other signals worth checking, each only when you can \
point to the line: comments that restate the next line; Args/@param docs that only repeat the parameter names; \
"In a real application…" / "for demonstration purposes" comments over stub code returning mock data; isinstance \
checks repeating a type annotation; Manager/Service/Handler classes or singletons wrapping one function; result \
structs with both a success flag and an error code; "Step 1:" narration; emoji in log strings; names such as \
"Enterprise" or "Ultimate"; values stored in a variable only to be returned; handlers that only rethrow; `any` \
with casts. Efficiency problems are not authorship signals. Choose "insufficient_evidence" when signals are weak \
or the snippet is short. This assessment is separate from code quality and never changes the score."""


def numbered_source(source: str) -> str:
    return "\n".join(f"{i:>4} | {line}" for i, line in enumerate(source.splitlines(), 1))


def engine_context(report: AnalysisReport) -> dict[str, Any]:
    """The subset of the report the model needs, with stable finding ids."""
    metrics = report.metrics
    return {
        "findings": [
            {
                "id": i,
                "rule": f.rule_id,
                "name": f.name,
                "severity": f.severity.value,
                "line": f.location.line,
                "message": f.message,
                "suggestion": f.suggestion,
                "confidence": f.confidence,
            }
            for i, f in enumerate(report.findings)
        ],
        "functions": [
            {
                "name": fn.qualified_name,
                "line": fn.location.line,
                "cyclomatic_complexity": fn.cyclomatic_complexity,
                "max_nesting_depth": fn.max_nesting_depth,
                "time_complexity": fn.time_complexity.notation or "unknown",
                "space_complexity": fn.space_complexity.notation or "unknown",
                "complexity_reasoning": fn.time_complexity.reasons,
            }
            for fn in (metrics.functions if metrics else [])
        ],
        "quality_score": round(report.score.overall, 1) if report.score else None,
        "style_signals": [
            {"id": s.signal_id, "name": s.name, "message": s.message, "lines": s.lines}
            for s in (report.ai_style.signals if report.ai_style else [])
        ],
    }


def explain_prompt(source: str, report: AnalysisReport) -> tuple[str, str]:
    system = f"{GROUND_RULES}\n\n{AI_STYLE_RULES}"
    user = (
        "Explain the engine's findings for this Python code, point out contextual over-engineering the rules may "
        "have missed, discuss algorithmic trade-offs for functions where they matter, and assess AI-style "
        "patterns.\n\n"
        f"<source>\n{numbered_source(source)}\n</source>\n\n"
        f"<engine_evidence>\n{json.dumps(engine_context(report), indent=1)}\n</engine_evidence>"
    )
    return system, user


def optimize_prompt(source: str, report: AnalysisReport) -> tuple[str, str]:
    system = (
        f"{GROUND_RULES}\n\nWhen proposing code: keep every public function and class name and signature unchanged, "
        "keep behaviour identical for all valid inputs, return the complete file, and do not add dependencies. "
        "If nothing is worth changing, return the original code and say so."
    )
    user = (
        "Propose a simpler, more efficient version of this Python code that addresses the engine's findings. "
        "List each change and the finding ids it addresses.\n\n"
        f"<source>\n{numbered_source(source)}\n</source>\n\n"
        f"<engine_evidence>\n{json.dumps(engine_context(report), indent=1)}\n</engine_evidence>"
    )
    return system, user
