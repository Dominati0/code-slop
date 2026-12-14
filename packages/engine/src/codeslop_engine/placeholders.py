"""Language-independent logic behind CS031 placeholder-code: comments inside a function that say its code is a
stand-in ("In a real application, you would…", "for demonstration purposes", "replace with actual …").

Only comments *inside* a function body are read: that is where a stub admits what it does not do. Comments on a
class or module ("This is a placeholder implementation used in the browser") describe a deliberate null object
and are left alone. Test, example and documentation files are skipped, because mock data and demonstrations are
their purpose.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import PurePath

#: Phrases that admit the surrounding code is not the real thing. Each was checked against CPython, Django,
#: Flask, requests, Express, lodash, axios, Next.js, VS Code, Redis, curl, Lua, fmt and nlohmann/json.
#: "placeholder value" (lodash's partial-application placeholders), "for illustration purposes" (docs) and
#: "for the sake of simplicity" (genuine design notes) are deliberately absent.
_PHRASES = [
    r"in a real[- ](?:world )?(?:application|implementation|app|scenario|system|project|production|environment|"
    r"program|codebase|use case|setting)\b[^.;]{0,40}?\b(?:you|we|this|it|one)(?:'d| would| should| might| could| "
    r"will| need)",
    r"for (?:demonstration|demo) purposes",
    r"for the sake of (?:this |the )?(?:example|demonstration|demo)\b",
    r"replace (?:this |these |it |them )?with (?:your |the |an? )?(?:actual|real)\b",
    r"(?:add|insert|put|implement|write) your (?:own )?(?:logic|code|implementation|business logic) here",
    r"(?:your|actual|real) (?:logic|code|implementation) goes here",
    r"placeholder (?:implementation|logic|data|response|function)\b",
    r"(?:mock|dummy|fake|hard-?coded) (?:data|implementation|response|value|result)s? (?:for now|for demonstration|"
    r"until|instead of)",
    r"(?:this is )?a (?:mock|dummy|stub|fake) implementation\b",
    r"simulat(?:e|es|ed|ing) (?:an? |the )?(?:api|network|database|db|http|server|external|remote|payment) "
    r"(?:call|request|response|delay|latency|lookup|query)",
    r"implement (?:the )?(?:actual|real) (?!time\b)\w+",
]
PLACEHOLDER = re.compile("|".join(f"(?:{p})" for p in _PHRASES), re.IGNORECASE)

_TEST_DIRS = {"test", "tests", "__tests__", "testing", "spec", "specs", "example", "examples", "demo", "demos",
              "doc", "docs", "fixtures", "mocks", "__mocks__", "stories", "sample", "samples"}
_TEST_NAME = re.compile(r"^(?:_?tests?(?:_.*|[a-z]*module)?|.*_test|.*[._-](?:test|spec|stories|mock|example|demo)"
                        r"|conftest)$", re.IGNORECASE)
#: JUnit naming: `ParserTest.java`, `ParserTests.java`, `ParserIT.java` (case matters: `Contest` is not a test).
_JAVA_TEST_NAME = re.compile(r"^[A-Z]\w*(?:Test|Tests|IT|TestCase)$")
_MARKERS = re.compile(r"^\s*(?:#+|//+|/\*+|\*+/?|\"\"\"|''')|(?:\*/|\"\"\"|''')\s*$")


def skips_file(filename: str | None) -> bool:
    """Test, example and documentation files, where mock data and demonstrations are the point."""
    if not filename:
        return False
    path = PurePath(filename.replace("\\", "/"))
    if any(part.lower() in _TEST_DIRS for part in path.parts[:-1]):
        return True
    return bool(_TEST_NAME.match(path.stem) or _JAVA_TEST_NAME.match(path.stem))


def comment_text(raw: str) -> str:
    """A comment block as one line of prose: markers stripped, lines joined."""
    lines = [_MARKERS.sub("", line).strip() for line in raw.splitlines()]
    return " ".join(line for line in lines if line)


def placeholder_phrase(raw: str) -> str | None:
    match = PLACEHOLDER.search(comment_text(raw))
    return match.group(0) if match else None


def first_placeholder(blocks: Iterable[tuple[int, str]]) -> tuple[int, str] | None:
    """The first ``(line, phrase)`` among comment blocks given as ``(line, raw_text)``."""
    for line, raw in blocks:
        phrase = placeholder_phrase(raw)
        if phrase:
            return line, phrase
    return None


def message(function: str, phrase: str) -> str:
    return (f"A comment in `{function}` says its code is a stand-in (\"{phrase}\"): it returns or does something "
            "other than the real work, and its callers cannot tell.")


SUGGESTIONS = {
    "python": "Implement the real behaviour (pass in the client, database or service it needs), or make the gap "
              "explicit with `raise NotImplementedError(...)` so a stub can never pass for a result.",
    "javascript": "Implement the real behaviour (pass in the client or service it needs), or make the gap explicit "
                  "with `throw new Error(\"not implemented\")` so a stub can never pass for a result.",
    "c": "Implement the real behaviour, or make the gap explicit: return an error code (or abort with a message) "
         "instead of a made-up value, so a stub can never pass for a result.",
}
SUGGESTIONS["java"] = ("Implement the real behaviour (inject the client, repository or service it needs), or make the "
                       "gap explicit with `throw new UnsupportedOperationException(\"not implemented\")` so a stub "
                       "can never pass for a result.")
SUGGESTIONS["go"] = ("Implement the real behaviour (pass in the client or store it needs), or make the gap explicit "
                     "by returning `errors.New(\"not implemented\")` so a stub can never pass for a result.")
SUGGESTIONS["typescript"] = SUGGESTIONS["javascript"]
SUGGESTIONS["cpp"] = SUGGESTIONS["c"]
