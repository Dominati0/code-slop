"""Second round of rules and signals taught by the slop corpus: CS064 elided-code, CS065 placeholder-credential,
CS066 redundant-length-guard, and the AI-style signals AIS013 (JavaScript), AIS014, AIS015 and the tighter AIS007.

Every look-alike that must stay quiet below was found in real code (Django, Flask, VS Code, Next.js, Dear ImGui,
Lua, LevelDB) while calibrating with benchmarks/real_world.py.
"""

import textwrap

import pytest
from codeslop_engine import AnalysisReport, analyze
from codeslop_engine.aislop import chatty, elision_phrase, placeholder_credential
from codeslop_engine.rules import rule_languages

EVERY = ["python", "javascript", "typescript", "c", "cpp", "java", "go"]


def code(source: str, filename: str) -> AnalysisReport:
    report = analyze(textwrap.dedent(source), filename=filename)
    assert report.parsed, report.syntax_error
    return report


def lines(source: str, filename: str, rule_id: str) -> list[int]:
    return [f.location.line for f in code(source, filename).findings if f.rule_id == rule_id]


def signals(source: str, filename: str) -> dict[str, list[int]]:
    return {s.signal_id: s.lines for s in code(source, filename).ai_style.signals}


# CS064 elided-code -----------------------------------------------------------------------------------------

def test_cs044_languages():
    assert rule_languages("CS064") == EVERY


@pytest.mark.parametrize("comment", [
    "# ... existing code ...",
    "// ...existing code...",
    "// ... rest of the implementation",
    "# ... rest of your code ...",
    "/* ... other methods ... */",
    "// ... more routes",
    "# ... same as before",
    "// … remaining validation logic",
    "# Rest of the code remains unchanged",
    "// existing code ...",
    "# implementation omitted for brevity",
    "// (code omitted)",
    "# ... (previous imports)",
])
def test_cs044_elisions(comment):
    assert elision_phrase(comment)


@pytest.mark.parametrize("comment", [
    "// ...otherwise use results directly",                        # jQuery: a sentence continued from above
    "// ...other user-data-derived paths should already be enlisted from `main.js`",  # VS Code
    "# ... and the same for the reverse direction",
    "# Keep the existing value if the new one is empty",
    "/* The rest of the file handles Windows paths. */",
    "# See the rest of the docs for details",
    "// TODO: rest of the error codes",
    "# Truncated output is retried with a larger buffer",
    "...",
])
def test_cs044_ignores_ordinary_comments(comment):
    assert elision_phrase(comment) is None


@pytest.mark.parametrize(("source", "filename", "expected"), [
    ("def f(x):\n    check(x)\n    # ... existing code ...\n    return x\n", "a.py", [3]),
    ("class A:\n    def f(self):\n        return 1\n\n    # ... other methods ...\n", "a.py", [5]),
    ("function f(x) {\n  check(x);\n  // ... rest of the implementation\n  return x;\n}\n", "a.js", [3]),
    ("export class A {\n  f(): number { return 1; }\n  // ... other methods\n}\n", "a.ts", [3]),
    ("int f(int x) {\n    /* ... same as before ... */\n    return x;\n}\n", "a.c", [2]),
    ("struct A {\n    int f() const { return 1; }\n    // ... other members omitted for brevity\n};\n",
     "a.cpp", [3]),
])
def test_cs044_reports_elision_comments(source, filename, expected):
    assert lines(source, filename, "CS064") == expected


@pytest.mark.parametrize(("source", "filename"), [
    ("x = compute()  # ... existing code ...\n", "a.py"),  # trailing comment: annotates its own line
    ("const x = 1; // ... rest of the code\n", "a.js"),
    ("/**\n * Example:\n *   // ... rest of the function body\n */\nfunction f() {}\n", "a.ts"),  # inside JSDoc
    ("def f():\n    # ... existing code ...\n    return 1\n", "tests/test_a.py"),
    ("function f() {\n  // ...existing code...\n}\n", "src/codeMapper.spec.ts"),
])
def test_cs044_skips_trailing_doc_and_test_comments(source, filename):
    assert lines(source, filename, "CS064") == []


# CS065 placeholder-credential ------------------------------------------------------------------------------

def test_cs045_languages():
    assert rule_languages("CS065") == EVERY


@pytest.mark.parametrize("value", [
    "your_api_key_here", "YOUR_API_KEY", "YOUR-SECRET-KEY", "your-secret-key-change-in-production",
    "your_openai_api_key", "<your API key>", "<Your BBC News API key goes here>", "{YOUR_TOKEN}",
    "your api key here", "sk-xxxxxxxxxxxxxxxx", "sk-...", "sk-proj-xxxxxxxx", "ghp_xxxxxxxxxxxx",
    "insert-your-access-token", "your_client_secret_here", "YOUR_DB_PASSWORD",
])
def test_cs045_placeholders(value):
    assert placeholder_credential(value)


@pytest.mark.parametrize("value", [
    "Your password", "Enter your password", "Your API key is invalid", "Please enter your API key.",
    "your token has expired", "MY_API_KEY", "API_KEY", "your_name", "<your name>", "sk-", "secret",
    "Invalid token", "password123", "Your access token for the GitHub API (see docs)",
])
def test_cs045_ignores_ordinary_strings(value):
    assert not placeholder_credential(value)


@pytest.mark.parametrize(("source", "filename", "expected"), [
    ('API_KEY = "your_api_key_here"\n', "settings.py", [1]),
    ('client = Client(token="<your token>")\n', "a.py", [1]),
    ('const stripe = new Stripe("sk_test_your_secret_key_here");\n', "a.js", [1]),
    ('const cfg = { apiKey: "YOUR_API_KEY" };\n', "a.ts", [1]),
    ('static const char *TOKEN = "YOUR_AUTH_TOKEN";\n', "a.c", [1]),
    ('const std::string key = "your-api-key";\n', "a.cpp", [1]),
])
def test_cs045_reports_placeholder_secrets(source, filename, expected):
    assert lines(source, filename, "CS065") == expected


@pytest.mark.parametrize(("source", "filename"), [
    ('input.placeholder = "MY_API_KEY";\nbox.placeholder = "YOUR_API_KEY";\n', "a.ts"),  # VS Code: a hint
    ('const field = { label: "Token", placeholder: "<your token>" };\n', "a.js"),
    ('const el = <input placeholder="your_api_key_here" />;\n', "a.jsx"),
    ('field = forms.CharField(widget=forms.TextInput(attrs={"placeholder": "your_api_key_here"}))\n', "forms.py"),
    ('add_argument("--key", help="your_api_key_here")\n', "cli.py"),
    ('def f():\n    """Set API_KEY = "your_api_key_here" first."""\n', "a.py"),  # docstring
    ('API_KEY = "your_api_key_here"\n', "examples/weather.py"),
    ('const API_KEY = "YOUR_API_KEY";\n', "src/__tests__/client.test.ts"),
])
def test_cs045_skips_hints_docs_and_examples(source, filename):
    assert lines(source, filename, "CS065") == []


# CS066 redundant-length-guard ------------------------------------------------------------------------------

def test_cs046_languages():
    assert rule_languages("CS066") == ["python", "javascript", "typescript"]


@pytest.mark.parametrize("test", ["len(xs) > 0", "len(xs) != 0", "len(xs) >= 1", "0 < len(xs)", "len(xs)"])
def test_cs046_python_guards(test):
    assert lines(f"def f(xs):\n    if {test}:\n        for x in xs:\n            use(x)\n", "a.py", "CS066") == [2]


@pytest.mark.parametrize("source", [
    "def f(xs):\n    if xs:\n        for x in xs:\n            use(x)\n",            # also guards None
    "def f(xs):\n    if len(xs) > 0:\n        for x in xs:\n            use(x)\n    else:\n        empty()\n",
    "def f(xs):\n    if len(xs) > 0:\n        log(xs)\n        for x in xs:\n            use(x)\n",
    "def f(xs, ys):\n    if len(xs) > 0:\n        for y in ys:\n            use(y)\n",       # another collection
    "def f(xs):\n    if len(xs) > 0:\n        for x in xs:\n            use(x)\n        else:\n            done()\n",
    "def f(xs):\n    if len(xs) > 1:\n        for x in xs:\n            use(x)\n",
    "def f(o):\n    if len(o.get()) > 0:\n        for x in o.get():\n            use(x)\n",  # a call: two reads
])
def test_cs046_python_look_alikes(source):
    assert lines(source, "a.py", "CS066") == []


@pytest.mark.parametrize("source", [
    "function f(xs) {\n  if (xs.length > 0) {\n    for (const x of xs) use(x);\n  }\n}\n",
    "function f(xs) {\n  if (xs.length !== 0) xs.forEach((x) => use(x));\n}\n",
    "function f(o) {\n  if (o.items.length) {\n    for (const x of o.items) {\n      use(x);\n    }\n  }\n}\n",
    "function f(xs) {\n  if (0 < xs.length) {\n    for (let i = 0; i < xs.length; i++) use(xs[i], i);\n  }\n}\n",
])
def test_cs046_javascript_guards(source):
    assert lines(source, "a.js", "CS066") == [2]


@pytest.mark.parametrize("source", [
    "function f(d) {\n  if (d.calls?.length) {\n    for (const c of d.calls) use(c);\n  }\n}\n",  # VS Code
    "function f(xs) {\n  if (xs.length > 0) {\n    for (const x of xs) use(x);\n  } else {\n    none();\n  }\n}\n",
    "function f(xs) {\n  if (xs.length > 0) {\n    log(xs);\n    xs.forEach(use);\n  }\n}\n",
    "function f(xs) {\n  if (xs.length > 0) {\n    for (const k in xs) use(k);\n  }\n}\n",
    "function f(xs) {\n  if (xs.length > 0) {\n    xs.map(use);\n  }\n}\n",
])
def test_cs046_javascript_look_alikes(source):
    assert lines(source, "a.ts", "CS066") == []


# AI-style signals -----------------------------------------------------------------------------------------

_FILLER = "".join(f"v{i} = {i}\n" for i in range(8))


@pytest.mark.parametrize("comment", [
    "Feel free to adjust the timeout",
    "Adjust these values as needed",
    "Customize this to fit your needs",
    "Modify as needed depending on your use case",
    "Replace this with your own implementation",
    "Make sure to install the requests library",
    "This is a simple implementation of a cache",
    "You can easily extend this to support more formats",
])
def test_ais014_chatty_phrases(comment):
    assert chatty(comment)


@pytest.mark.parametrize("comment", [
    "You can use unmodified imgui_impl_* files in your project.",              # Dear ImGui's headers
    "so you may wish to adjust this parameter to control memory usage.",       # LevelDB
    "when you want to use the secure cookie for instance.",                    # Flask
    "IF YOU FEEL YOU NEED TO MAKE ANY CHANGES TO THIS CODE, please share them",
    "Make sure the lock is held before calling this.",
    "Change this if the protocol version changes.",
])
def test_ais014_ignores_documentation_for_users(comment):
    assert not chatty(comment)


def test_ais014_needs_two_comments():
    one = "# Feel free to adjust this as needed\n" + _FILLER
    two = one + "# You can easily customize this\n"
    assert "AIS014" not in signals(one, "a.py")
    assert signals(two, "a.py")["AIS014"] == [1, 10]


@pytest.mark.parametrize(("source", "filename", "flagged"), [
    ("def f():\n    return 1\n\n\nif __name__ == '__main__':\n    # Example usage:\n    print(f())\n", "a.py", True),
    ("def f():\n    return 1\n\n\n# Example usage\nprint(f())\n", "a.py", True),
    ("def f():\n    # Example usage of the cache below\n    return 1\n", "a.py", False),  # inside a function
    ("def f():\n    return 1\n\n\n# Example usage\nprint(f())\n", "examples/demo.py", False),
    ("function f() { return 1; }\n// Example usage:\nconsole.log(f());\n", "a.js", True),
    ("int f(void) { return 1; }\nint main(void) {\n    // Usage example\n    return f();\n}\n", "a.c", True),
])
def test_ais015_example_usage(source, filename, flagged):
    found = "AIS015" in signals(source, filename)
    assert found == flagged


@pytest.mark.parametrize(("body", "flagged"), [
    ("console.error('Error fetching user:', error);\n    return null;", True),
    ("console.log(error);\n    return [];", True),
    ("logger.warn('failed', error);\n    return false;", True),
    ("console.error(error);", False),                        # logs and carries on: common in scripts
    ("console.error(error);\n    throw error;", False),
    ("console.error(error);\n    return fallback;", False),
    ("return null;", False),
    ("reportError(error);\n    return null;", False),
])
def test_ais013_javascript_swallowed_errors(body, flagged):
    source = f"async function f() {{\n  try {{\n    return await load();\n  }} catch (error) {{\n    {body}\n  }}\n}}\n"
    assert ("AIS013" in signals(source + "const a = 1;\n" * 8, "a.js")) == flagged


@pytest.mark.parametrize(("loop", "flagged"), [
    ("for (const id of ids) {\n    out.push(await api.get(`/w/${id}`));\n  }", True),
    ("for (let i = 0; i < ids.length; i++) {\n    out.push(await fetchOne(ids[i]));\n  }", True),
    ("for (const id of ids) {\n    await sleep(100);\n  }", False),                 # a pause on purpose
    ("for await (const chunk of stream) {\n    out.push(await parse(chunk));\n  }", False),
    ("while (cursor) {\n    cursor = await next(cursor);\n  }", False),            # pagination
    ("for (const id of ids) {\n    out.push(await api.get('/status'));\n  }", False),  # not per item
])
def test_ais007_counts_only_independent_per_item_awaits(loop, flagged):
    source = (f"async function f(api, ids, stream, cursor) {{\n  const out = [];\n  {loop}\n  return out;\n}}\n"
              + "const a = 1;\n" * 8)
    assert ("AIS007" in signals(source, "a.ts")) == flagged
