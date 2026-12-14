"""Language-independent patterns behind the second round of rules and signals taught by the slop corpus:
CS064 elided-code, CS065 placeholder-credential and the AI-style signals AIS014 (comments addressed to the reader)
and AIS015 (example-usage blocks).

Each pattern was checked with benchmarks/real_world.py against 19,214 real-world files (Django, Flask, requests,
httpx, Rich, FastAPI, scikit-learn, TheAlgorithms, Express, axios, lodash, Next.js, VS Code, Redis, curl, Dear ImGui,
LevelDB); the numbers are in docs/rules.md and docs/ai-style.md, and the look-alikes found there are in
tests/unit/test_ai_slop_rules.py.
"""

from __future__ import annotations

import re

from .placeholders import comment_text

# ----------------------------------------------------------------------------------------------- CS064

_DOTS = r"(?:\.{2,}|…)"
_KINDS = (r"(?:code|implementation|function|method|class|file|logic|body|component|module|handlers?|routes?|"
          r"tests?|config(?:uration)?|setup|props|state|imports?|content|steps?|cases?)")
_PLURALS = (r"(?:methods|functions|fields|properties|props|routes|endpoints|cases|handlers|tests|imports|code|"
            r"logic|config(?:uration)?|settings|options|validations?|checks|components|helpers|utilities|"
            r"operations|commands|attributes|members|models|views|keys|entries|items|fixtures|styles)")
_ELISIONS = [
    # "... rest of the code ...", "...remaining implementation"
    rf"^{_DOTS}\s*\(?\s*(?:the\s+)?(?:rest|remainder)\s+of\s+(?:the\s+|your\s+|this\s+)?(?:\w+\s+){{0,2}}?{_KINDS}\b",
    # "... existing code ...", "...unchanged implementation"
    rf"^{_DOTS}\s*\(?\s*(?:existing|previous|unchanged|original|same|current)\s+(?:\w+\s+)?{_KINDS}\b",
    # "... other methods ...", "...more routes"
    rf"^{_DOTS}\s*\(?\s*(?:other|more|remaining|additional|similar)\s+(?:\w+\s+)?{_PLURALS}\b",
    # "... same as above", "... as before"
    rf"^{_DOTS}\s*\(?\s*(?:same\s+as|as)\s+(?:before|above|earlier|previously|in\s+the\s+original)\b",
    # "rest of the code unchanged", "existing code ..."
    rf"^(?:the\s+)?(?:rest|remainder)\s+of\s+(?:the\s+)?{_KINDS}\s+(?:remains?\s+|stays?\s+|is\s+)?"
    r"(?:unchanged|the\s+same|as\s+before|as\s+is)\b",
    rf"^(?:keep\s+)?(?:the\s+)?(?:existing|unchanged|previous)\s+{_KINDS}\s*(?:here\s*)?{_DOTS}?\s*$",
    # "implementation omitted for brevity", "(code omitted)"
    r"\b(?:omitted|elided|truncated|abbreviated|shortened|skipped)\s+for\s+(?:brevity|clarity|space|simplicity)\b",
    rf"^{_DOTS}?\s*\(?\s*(?:code|implementation|details|body|logic|rest)\s+(?:omitted|elided|truncated|"
    r"not\s+shown)\b",
]
ELISION = re.compile("|".join(f"(?:{p})" for p in _ELISIONS), re.IGNORECASE)
#: An elision is a short marker on its own line, not a sentence in documentation.
_MAX_ELISION = 90


def elision_phrase(raw: str) -> str | None:
    """The comment, if it stands in for code that was left out ("// ... existing code ...")."""
    body = comment_text(raw).strip()
    if not body or len(body) > _MAX_ELISION:
        return None
    match = ELISION.search(body)
    return body if match else None


ELISION_SUGGESTIONS = {
    "python": "Write out the code the comment stands for, or remove the comment if nothing is missing. If the "
              "part is genuinely not written yet, make it fail: `raise NotImplementedError(...)`.",
    "javascript": "Write out the code the comment stands for, or remove the comment if nothing is missing. If the "
                  "part is genuinely not written yet, make it fail: `throw new Error(\"not implemented\")`.",
    "c": "Write out the code the comment stands for, or remove the comment if nothing is missing. If the part is "
         "genuinely not written yet, return an error code instead of falling through.",
}
ELISION_SUGGESTIONS["typescript"] = ELISION_SUGGESTIONS["javascript"]
ELISION_SUGGESTIONS["cpp"] = ELISION_SUGGESTIONS["c"]
ELISION_SUGGESTIONS["java"] = ("Write out the code the comment stands for, or remove the comment if nothing is "
                               "missing. If the part is genuinely not written yet, make it fail: "
                               "`throw new UnsupportedOperationException(\"not implemented\")`.")
ELISION_SUGGESTIONS["go"] = ("Write out the code the comment stands for, or remove the comment if nothing is missing. "
                             "If the part is genuinely not written yet, return an error instead of falling through.")


def elision_message(phrase: str) -> str:
    shown = phrase if len(phrase) <= 60 else phrase[:57] + "..."
    return (f"The comment \"{shown}\" stands in for code that is not there: the file looks complete but part of "
            "it was left out.")


# ----------------------------------------------------------------------------------------------- CS065

_SECRET = (r"(?:api[_-]?key|apikey|secret(?:[_-]?key)?|access[_-]?(?:key(?:[_-]?id)?|token)|auth[_-]?token|"
           r"bearer[_-]?token|token|password|passwd|pwd|credentials?|client[_-]?secret|private[_-]?key|"
           r"webhook[_-]?secret|signing[_-]?key|jwt[_-]?secret)")
_SECRET_WORDS = r"(?:api\s?key|key|secret|token|password|passphrase|credentials?)"
_CREDENTIALS = [
    # your_api_key_here, YOUR-SECRET-KEY, your-secret-key-change-in-production (no spaces: an identifier-like value)
    rf"^(?:your|insert[_-]your|put[_-]your|add[_-]your|replace[_-]with[_-]your)[_-](?:[a-z0-9]+[_-]){{0,3}}?"
    rf"{_SECRET}(?:[_-][a-z0-9]+){{0,5}}$",
    # <your API key>, <Your BBC News API key goes here>, {YOUR_TOKEN}
    rf"^[<{{\[]\s*(?:insert\s+|enter\s+|put\s+)?your[\s_-][^<>{{}}\[\]]{{0,40}}?(?<![a-z]){_SECRET_WORDS}(?![a-z])"
    r"[^<>{}\[\]]{0,25}[>}\]]$",
    # "your api key here", "insert your token here"
    rf"^(?:insert\s+|enter\s+|put\s+|add\s+|paste\s+)?(?:your|my)\s+(?:\w+\s+){{0,3}}?{_SECRET_WORDS}\s+"
    r"(?:goes\s+)?here\W*$",
    # sk-xxxx, sk-..., sk-your-key, ghp_xxxxxxxx
    r"^(?:sk|pk|rk)[_-](?:proj[_-]|live[_-]|test[_-])?(?:x{4,}|\*{4,}|\.{3}|your(?![a-z]))",
    r"^(?:ghp|gho|xox[bp])[_-](?:x{6,}|\*{6,}|your\b)",
]
CREDENTIAL = re.compile("|".join(f"(?:{p})" for p in _CREDENTIALS), re.IGNORECASE)


#: Where a placeholder is the point: hint text shown in a form field, or an example of the format.
SHOWN_AS_HINT = re.compile(r"placeholder|hint|example|sample|template|prompt|label|help|description|doc",
                           re.IGNORECASE)


def placeholder_credential(value: str) -> bool:
    """Whether a string literal's value is a placeholder for a secret ("your_api_key_here", "<your token>")."""
    value = value.strip()
    return 0 < len(value) <= 80 and bool(CREDENTIAL.search(value))


def credential_message(value: str) -> str:
    return (f"\"{value}\" is a placeholder for a secret: the code cannot work as written, and filling it in here "
            "would put the secret in the source.")


CREDENTIAL_SUGGESTIONS = {
    "python": "Read the secret from the environment or a secrets manager (`os.environ[\"API_KEY\"]`), and fail "
              "with a clear message when it is missing.",
    "javascript": "Read the secret from the environment or a secrets manager (`process.env.API_KEY`), and fail "
                  "with a clear message when it is missing.",
    "c": "Read the secret from the environment (`getenv(\"API_KEY\")`) or a configuration file outside the "
         "source, and fail with a clear message when it is missing.",
}
CREDENTIAL_SUGGESTIONS["typescript"] = CREDENTIAL_SUGGESTIONS["javascript"]
CREDENTIAL_SUGGESTIONS["cpp"] = CREDENTIAL_SUGGESTIONS["c"]
CREDENTIAL_SUGGESTIONS["java"] = ("Read the secret from the environment or a secrets manager "
                                  "(`System.getenv(\"API_KEY\")`), and fail with a clear message when it is missing.")
CREDENTIAL_SUGGESTIONS["go"] = ("Read the secret from the environment or a secrets manager (`os.Getenv(\"API_KEY\")`), "
                                "and fail with a clear message when it is missing.")

# ----------------------------------------------------------------------------------------------- AIS014

_CHATTY = [
    r"\bfeel free to\b",
    r"\bdon'?t forget to (?:replace|add|install|set|update|change|configure|handle)\b",
    r"\b(?:adjust|modify|customi[sz]e|tweak|change|update|configure|extend) (?:(?:this|these|it|them|the)(?: \w+)? )?"
    r"(?:as needed|as required|as necessary|accordingly|to (?:fit|suit|match) your)\b",
    r"\b(?:depending on|based on|according to|to fit|to suit|for) your (?:specific |own |particular )?"
    r"(?:needs|use[- ]case|requirements|preferences?)\b",
    r"\b(?:replace|swap|update) (?:this|these|it|them) with your (?:own|actual|real)\b",
    r"\bmake sure (?:you|to) (?:have |install|replace|update|configure|set up)\b",
    r"\bthis (?:is a|provides a) (?:simple|basic|simplified|minimal) (?:example|implementation|version|approach)\b",
    r"\byou (?:can|could|may|might) (?:also )?(?:easily )?(?:customi[sz]e|tweak|extend) (?:this|it|the)\b",
]
CHATTY = re.compile("|".join(f"(?:{p})" for p in _CHATTY), re.IGNORECASE)


def chatty(comment: str) -> bool:
    """A comment addressed to the reader of a tutorial rather than to a maintainer ("feel free to adjust")."""
    return len(comment) <= 240 and bool(CHATTY.search(comment))


# ----------------------------------------------------------------------------------------------- AIS015

EXAMPLE_USAGE = re.compile(r"^\W*(?:example|sample|demo)\s+usage\b|^\W*usage\s+example\b|^\W*how\s+to\s+use\b",
                           re.IGNORECASE)
