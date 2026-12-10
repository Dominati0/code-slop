"""JavaScript and TypeScript support, parsed with Tree-sitter.

Tree-sitter is an optional dependency (``pip install codeslop-engine[javascript]``) so the core engine keeps
zero runtime dependencies. Without it, JavaScript and TypeScript are reported as unsupported.
"""

from .parser import available

__all__ = ["available"]
