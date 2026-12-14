"""The single entry point every interface calls: ``analyze(source, ...)``."""

from __future__ import annotations

from . import __version__
from .cfamily import metrics as c_metrics
from .cfamily.parser import C_LANGUAGES, describe_unreadable
from .config import EngineConfig
from .golang import metrics as go_metrics
from .golang.parser import GO_LANGUAGES
from .java import metrics as java_metrics
from .java.parser import JAVA_LANGUAGES
from .js import metrics as js_metrics
from .js.parser import JS_LANGUAGES
from .metrics import compute_metrics
from .models import SCHEMA_VERSION, AnalysisReport, Finding, Strength
from .parser import detect_language, parse
from .rules import SPECS, RuleContext, rules_for
from .scoring import score
from .strengths import find_strengths
from .style import assess as assess_style
from .treesitter.context import TreeRuleContext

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
        language = "python"  # bare snippets without a language default to Python
    parsed = parse(source, language, filename)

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

    limitations: list[str] = []
    strengths: list[Strength] = []
    if language in JS_LANGUAGES:
        ctx = TreeRuleContext(tree=parsed.tree, source=source, config=config, language=language, filename=filename,
                              functions=list(js_metrics.DIALECT.iter_functions(parsed.tree.root_node)))
        metrics = js_metrics.compute_metrics(parsed.tree, source)
        limitations = [
            f"{len(rules_for(language))} of {len(SPECS)} rules are implemented for "
            "JavaScript/TypeScript; the others rest on Python-specific semantics (see docs/rules.md).",
        ]
    elif language in C_LANGUAGES:
        ctx = TreeRuleContext(tree=parsed.tree, source=source, config=config, language=language, filename=filename,
                              functions=list(c_metrics.DIALECT.iter_functions(parsed.tree.root_node)))
        metrics = c_metrics.compute_metrics(parsed.tree, source)
        limitations = [
            f"{len(rules_for(language))} of {len(SPECS)} rules are implemented for "
            f"{'C++' if language == 'cpp' else 'C'}; the others rest on semantics that do not carry over "
            "(see docs/rules.md).",
            "The file was read without the preprocessor: macros are not expanded, so calls to macros count as "
            "unknown calls and every `#if` branch is analysed.",
        ]
        unreadable = describe_unreadable(parsed.tree.root_node)
        if unreadable:
            limitations.append(unreadable)
        strengths = find_strengths(ctx, language)  # informational only: never passed to score()
    elif language in JAVA_LANGUAGES or language in GO_LANGUAGES:
        lang_metrics = java_metrics if language in JAVA_LANGUAGES else go_metrics
        ctx = TreeRuleContext(tree=parsed.tree, source=source, config=config, language=language, filename=filename,
                              functions=list(lang_metrics.DIALECT.iter_functions(parsed.tree.root_node)))
        metrics = lang_metrics.compute_metrics(parsed.tree, source)
        limitations = [
            f"{len(rules_for(language))} of {len(SPECS)} rules are implemented for "
            f"{'Java' if language == 'java' else 'Go'}; the others rest on semantics that do not carry over, or "
            "are already enforced by the compiler (see docs/rules.md).",
        ]
    else:
        ctx = RuleContext(tree=parsed.tree, source=source, config=config, filename=filename)
        metrics = compute_metrics(parsed.tree, source)
        if len(rules_for(language)) < len(SPECS):
            limitations = [
                f"{len(rules_for(language))} of {len(SPECS)} rules are implemented for Python; the others are "
                "specific to other languages (see docs/rules.md).",
            ]
    findings: list[Finding] = [f for _, check in rules_for(language) for f in check(ctx)]
    findings.sort(key=lambda f: (f.location.line, f.location.column, _SEVERITY_ORDER[f.severity.value], f.rule_id))

    return AnalysisReport(
        schema_version=SCHEMA_VERSION,
        engine_version=__version__,
        language=language,
        filename=filename,
        parsed=True,
        syntax_error=None,
        findings=findings,
        metrics=metrics,
        score=score(findings, metrics, source, extra_limitations=limitations),
        strengths=strengths,
        ai_style=assess_style(language, source, parsed.tree, findings, metrics.code_lines, filename),  # never scored
    )
