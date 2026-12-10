"""Code Slop analysis engine.

The engine has no runtime dependencies and knows nothing about the CLI, the API
or the web app. Every interface calls :func:`analyze` and serialises the result
with :meth:`AnalysisReport.to_dict`.
"""

__version__ = "0.1.0.dev0"

from .analyzer import SourceTooLargeError, analyze
from .config import EngineConfig
from .models import AnalysisReport, Finding, Severity
from .parser import SUPPORTED_LANGUAGES, UnsupportedLanguageError, detect_language
from .rules import RuleSpec, all_rules, get_rule

__all__ = [
    "SUPPORTED_LANGUAGES",
    "AnalysisReport",
    "EngineConfig",
    "Finding",
    "RuleSpec",
    "Severity",
    "SourceTooLargeError",
    "UnsupportedLanguageError",
    "__version__",
    "all_rules",
    "analyze",
    "detect_language",
    "get_rule",
]
