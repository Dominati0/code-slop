"""Code Slop AI reasoning. Optional: static analysis never depends on it."""

__version__ = "0.1.0.dev0"

from .config import AIConfig, AINotConfiguredError
from .providers import Provider, ProviderError, RefusalError, create_provider
from .service import AI_STYLE_DISCLAIMER, explain, optimize

__all__ = [
    "AI_STYLE_DISCLAIMER",
    "AIConfig",
    "AINotConfiguredError",
    "Provider",
    "ProviderError",
    "RefusalError",
    "__version__",
    "create_provider",
    "explain",
    "optimize",
]
