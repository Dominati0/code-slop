"""Code Slop analysis engine.

The core engine has no runtime dependencies (JavaScript / TypeScript support needs
the optional ``javascript`` extra) and knows nothing about the CLI, the API or the
web app. Every interface calls :func:`analyze` and serialises the result
with :meth:`AnalysisReport.to_dict`.
"""

__version__ = "0.3.0"

from .analyzer import SourceTooLargeError, analyze
from .compare import Comparison, ValidationStatus, compare
from .config import EngineConfig
from .models import AnalysisReport, Finding, Severity
from .parser import SUPPORTED_LANGUAGES, UnsupportedLanguageError, detect_language
from .rules import RuleSpec, all_rules, get_rule, rule_languages

__all__ = [
    "SUPPORTED_LANGUAGES",
    "AnalysisReport",
    "Comparison",
    "EngineConfig",
    "Finding",
    "RuleSpec",
    "Severity",
    "SourceTooLargeError",
    "UnsupportedLanguageError",
    "ValidationStatus",
    "__version__",
    "all_rules",
    "analyze",
    "compare",
    "detect_language",
    "get_rule",
    "rule_languages",
]
