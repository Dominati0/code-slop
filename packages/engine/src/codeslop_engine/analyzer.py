"""The single entry point every interface calls: ``analyze(source, ...)``."""

from __future__ import annotations

from . import __version__
from .config import EngineConfig
from .metrics import compute_metrics
from .models import SCHEMA_VERSION, AnalysisReport, Finding
from .parser import detect_language, parse
from .rules import REGISTRY, RuleContext
from .scoring import score

_SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}


class SourceTooLargeError(ValueError):
    pass


def analyze(
    source: str,
    *,
    filename: str | None = None,
    language: str | None = None,
    config: EngineConfig | None = None,
) -> AnalysisReport:
    """Analyse one source file.

    Raises ``UnsupportedLanguageError`` for languages without a parser and
    ``SourceTooLargeError`` above ``config.max_source_bytes``. A syntax error is
    *not* an exception: it is returned in the report with ``parsed=False``.
    """
    config = config or EngineConfig()
    size = len(source.encode("utf-8"))
    if size > config.max_source_bytes:
        raise SourceTooLargeError(f"Source is {size} bytes; the limit is {config.max_source_bytes}.")

    language = language or detect_language(filename, source)
    if language == "unknown" and filename is None:
        language = "python"  # bare snippets default to Python, the only supported language today
    parsed = parse(source, language)

    if not parsed.ok:
        return AnalysisReport(
            schema_version=SCHEMA_VERSION,
            engine_version=__version__,
            language=language,
            filename=filename,
            parsed=False,
            syntax_error=parsed.error,
            findings=[],
            metrics=None,
            score=None,
        )

    ctx = RuleContext(tree=parsed.tree, source=source, config=config)
    findings: list[Finding] = [f for _, check in REGISTRY for f in check(ctx)]
    findings.sort(key=lambda f: (f.location.line, f.location.column, _SEVERITY_ORDER[f.severity.value], f.rule_id))
    metrics = compute_metrics(parsed.tree, source)

    return AnalysisReport(
        schema_version=SCHEMA_VERSION,
        engine_version=__version__,
        language=language,
        filename=filename,
        parsed=True,
        syntax_error=None,
        findings=findings,
        metrics=metrics,
        score=score(findings, metrics, source),
    )
