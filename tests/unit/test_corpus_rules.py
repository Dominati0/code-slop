"""Rules taught by the slop corpus (CS031 onwards): each fires on its pattern and stays quiet on look-alikes."""

import textwrap

import pytest
from codeslop_engine import AnalysisReport, analyze
from codeslop_engine.placeholders import placeholder_phrase, skips_file
from codeslop_engine.rules import rule_languages

EVERY = ["python", "javascript", "typescript", "c", "cpp", "java", "go"]


def code(source: str, filename: str) -> AnalysisReport:
    report = analyze(textwrap.dedent(source), filename=filename)
    assert report.parsed, report.syntax_error
    return report


def lines(source: str, filename: str, rule_id: str) -> list[int]:
    return [f.location.line for f in code(source, filename).findings if f.rule_id == rule_id]


# CS031 placeholder-code ------------------------------------------------------------------------------------

def test_cs031_languages():
    assert rule_languages("CS031") == EVERY


@pytest.mark.parametrize("comment", [
    "In a real application, you would query the database here.",
    "In a real-world scenario this would call the payment API",
    "For demonstration purposes, we return mock data.",
    "TODO: Replace with actual API call",
    "Add your logic here",
    "Placeholder implementation - replace with your email service",
    "Simulate API call",
    "Return dummy data for now",
    "This is a mock implementation",
    "TODO: implement actual sensor reading logic",
])
def test_cs031_phrases(comment):
    assert placeholder_phrase(f"# {comment}")


@pytest.mark.parametrize("comment", [
    "lodash placeholder value for partial application",
    "For the sake of simplicity we only support UTF-8.",
    "Array syntax is used in these examples for illustration purposes.",
    "In a real terminal the cursor is hidden.",
    "TODO: handle EINTR",
    "Mock the clock in tests",
])
def test_cs031_ignores_ordinary_comments(comment):
    assert placeholder_phrase(f"// {comment}") is None


def test_cs031_multi_line_comment_is_one_sentence():
    assert placeholder_phrase("# In a real application,\n# you would cache this.")


@pytest.mark.parametrize(("source", "filename", "expected"), [
    ("def f():\n    # For demonstration purposes, return a constant\n    return 42\n", "a.py", [2]),
    ('def f():\n    """In a real app, this would hit the API."""\n    return {}\n', "a.py", [2]),
    ("function f() {\n  // TODO: Replace with actual API call\n  return { ok: true };\n}\n", "a.js", [2]),
    ("const f = async () => {\n  // simulate network delay\n  return 1;\n};\n", "a.ts", [2]),
    ("int f(void) {\n    /* dummy value for now */\n    return 42;\n}\n", "a.c", [2]),
    ("int f() {\n    // In a real implementation we would read the sensor\n    return 0;\n}\n", "a.cpp", [2]),
])
def test_cs031_reports_comments_inside_functions(source, filename, expected):
    assert lines(source, filename, "CS031") == expected


def test_cs031_one_finding_per_function():
    source = ("def f():\n    # For demonstration purposes only\n    x = 1\n    # Replace with actual logic\n"
              "    return x\n")
    assert lines(source, "a.py", "CS031") == [2]


@pytest.mark.parametrize(("source", "filename"), [
    # outside a function: describes a deliberate null object or a module
    ("# Placeholder implementation used in the browser.\nclass Null:\n    def get(self):\n        return None\n",
     "a.py"),
    ("/** This is a placeholder implementation for platforms without support. */\n"
     "export class NullService { get() { return []; } }\n", "a.ts"),
])
def test_cs031_ignores_comments_outside_functions(source, filename):
    assert lines(source, filename, "CS031") == []


@pytest.mark.parametrize("filename", [
    "tests/test_api.py", "src/api.test.ts", "src/__tests__/api.js", "examples/demo.c", "docs/snippet.py",
    "lib/user_test.py", "Modules/_testcapimodule.c", "src/api.spec.js", "conftest.py",
])
def test_cs031_skips_test_and_example_files(filename):
    assert skips_file(filename)
    ext = filename.rsplit(".", 1)[1]
    source = {"py": "def f():\n    # mock data for now\n    return 1\n",
              "c": "int f(void) {\n    /* mock data for now */\n    return 1;\n}\n"}.get(
        ext, "function f() {\n  // mock data for now\n  return 1;\n}\n")
    assert lines(source, filename, "CS031") == []


def test_cs031_keeps_ordinary_source_files():
    assert not skips_file("src/testament.py")
    assert not skips_file("src/latest.py")
    assert not skips_file("app/contest_results.js")


# CS023 redundant-temporary (Python and JavaScript ports) ---------------------------------------------------

@pytest.mark.parametrize(("source", "filename", "expected"), [
    ("def f(a):\n    result = a + 1\n    return result\n", "a.py", [2]),
    ("def f(a):\n    if a:\n        x = g(a)\n        return x\n    return None\n", "a.py", [3]),
    ("async def f(c):\n    data = await c.get()\n    return data\n", "a.py", [2]),
    ("function f(a) {\n  const r = a + 1;\n  return r;\n}\n", "a.js", [2]),
    ("const f = (a) => {\n  let r = a.trim();\n  return r;\n};\n", "a.ts", [2]),
    ("class A { m() {\n  const v = this.x * 2;\n  return v;\n} }\n", "a.js", [2]),
])
def test_cs023_reports_value_assigned_then_returned(source, filename, expected):
    assert lines(source, filename, "CS023") == expected


@pytest.mark.parametrize(("source", "filename"), [
    ("def f(x):\n    x = x + 1\n    return x\n", "a.py"),  # the old value is part of the expression
    ("def f():\n    global n\n    n = 1\n    return n\n", "a.py"),
    ("def f():\n    v = 1\n    def g():\n        return v\n    v = 2\n    return v\n", "a.py"),  # closure
    ("def f(a):\n    r = a + 1\n    log(r)\n    return r\n", "a.py"),
    ("def f(a):\n    x: int = a\n    return x\n", "a.py"),  # annotated: the type may be the point
    ("def f(a):\n    a.b = 1\n    return a\n", "a.py"),
    ("function f(a) {\n  const r: number = a;\n  return r;\n}\n", "a.ts"),  # typed declaration
    ("function f() {\n  const self = { get: () => self };\n  return self;\n}\n", "a.js"),
    ("function f() {\n  const [a] = g();\n  return a;\n}\n", "a.js"),
    ("function f(a) {\n  r = a + 1;\n  return r;\n}\n", "a.js"),  # assignment to an outer variable
    ("async function f() {\n  await using res = open();\n  return res;\n}\n", "a.ts"),
])
def test_cs023_ignores_look_alikes(source, filename):
    assert lines(source, filename, "CS023") == []


# CS032 useless-catch ---------------------------------------------------------------------------------------

def test_cs032_languages():
    assert rule_languages("CS032") == ["python", "javascript", "typescript", "cpp", "java"]


@pytest.mark.parametrize(("source", "filename", "expected"), [
    ("def f():\n    try:\n        g()\n    except Exception as e:\n        raise e\n", "a.py", [4]),
    ("def f():\n    try:\n        g()\n    except ValueError:\n        raise\n    except KeyError:\n        raise\n",
     "a.py", [4]),
    ("def f():\n    try:\n        g()\n    except ValueError:\n        raise\n    finally:\n        h()\n",
     "a.py", [4]),
    ("function f() {\n  try {\n    g();\n  } catch (err) {\n    throw err;\n  }\n}\n", "a.js", [4]),
    ("async function f() {\n  try { await g(); } catch (e) { throw e; } finally { h(); }\n}\n", "a.ts", [2]),
    ("void f() {\n  try { g(); } catch (...) { throw; }\n}\n", "a.cpp", [2]),
    ("void f() {\n  try { g(); }\n  catch (const std::exception& e) { throw e; }\n}\n", "a.cpp", [3]),
])
def test_cs032_reports_handlers_that_only_rethrow(source, filename, expected):
    assert lines(source, filename, "CS032") == expected


@pytest.mark.parametrize(("source", "filename"), [
    # a re-raising handler that shields a broader one is meaningful
    ("def f():\n    try:\n        g()\n    except ValueError:\n        raise\n    except Exception:\n        log()\n",
     "a.py"),
    ("def f():\n    try:\n        g()\n    except Exception as e:\n        raise RuntimeError('x') from e\n", "a.py"),
    ("def f():\n    try:\n        g()\n    except Exception as e:\n        log(e)\n        raise\n", "a.py"),
    ("def f(other):\n    try:\n        g()\n    except Exception:\n        raise other\n", "a.py"),
    ("function f() {\n  try { g(); } catch (e) { throw new Error('x', { cause: e }); }\n}\n", "a.js"),
    ("function f() {\n  try { g(); } catch (e) { console.error(e); throw e; }\n}\n", "a.js"),
    ("function f(x) {\n  try { g(); } catch (e) { throw x; }\n}\n", "a.js"),
    ("void f() {\n  try { g(); } catch (const A&) { throw; } catch (...) { handle(); }\n}\n", "a.cpp"),
    ("void f() {\n  try { g(); } catch (...) { cleanup(); throw; }\n}\n", "a.cpp"),
])
def test_cs032_ignores_handlers_that_do_something(source, filename):
    assert lines(source, filename, "CS032") == []


# CS033 strlen-in-loop-condition ----------------------------------------------------------------------------

def test_cs033_languages():
    assert rule_languages("CS033") == ["c", "cpp"]


@pytest.mark.parametrize(("source", "filename", "expected"), [
    ("int f(const char *s) {\n  int n = 0;\n  for (size_t i = 0; i < strlen(s); i++) n += s[i] == 'a';\n"
     "  return n;\n}\n", "a.c", [3]),
    ("void f(char *s) {\n  for (int i = 0; i < (int)strlen(s); i++)\n    s[i] = toupper(s[i]);\n}\n", "a.c", [2]),
    ("void f(char *s) {\n  int i = 0;\n  while (i < strlen(s)) { putchar(s[i]); i++; }\n}\n", "a.c", [3]),
    ("void f(const char *s) {\n  for (size_t i = 0; i < std::strlen(s); ++i) log(s);\n}\n", "a.cpp", [2]),
    ("int f(struct S *p) {\n  int n = 0;\n  for (int i = 0; i < strlen(p->name); i++) n++;\n  return n;\n}\n",
     "a.c", [3]),
])
def test_cs033_reports_strlen_in_condition(source, filename, expected):
    assert lines(source, filename, "CS033") == expected


@pytest.mark.parametrize(("body", "severity", "confidence"), [
    ("s[i] = 'x';", "medium", 0.9),  # a write: the compiler cannot hoist strlen
    ("g(s[i]);", "medium", 0.9),  # an opaque call: neither
    ("n += isdigit(s[i]);", "low", 0.6),  # read-only with pure calls: -O2 hoists it
])
def test_cs033_severity_follows_whether_a_compiler_can_hoist_the_call(body, severity, confidence):
    report = code(f"void f(char *s) {{\n  int n = 0;\n  for (int i = 0; i < strlen(s); i++) {body}\n}}\n", "a.c")
    (finding,) = [f for f in report.findings if f.rule_id == "CS033"]
    assert (finding.severity.value, finding.confidence) == (severity, confidence)


@pytest.mark.parametrize("source", [
    # the loop truncates the string
    "void f(char *s) {\n  for (int i = 0; i < strlen(s); i++) if (s[i] == ',') s[i] = '\\0';\n}\n",
    # the string is replaced
    "void f(char *s) {\n  while (strlen(s) > 3) s = s + 1;\n}\n",
    "void f(char *s) {\n  while (strlen(s) > 3) s++;\n}\n",
    # passed to a function that may change it
    "void f(char *s) {\n  for (int i = 0; i < strlen(s); i++) trim(s);\n}\n",
    "void f(char *s) {\n  while (strlen(s) > 0) strcpy(s, s + 1);\n}\n",
    # a field, and a call that may reach it
    "void f(struct S *p) {\n  for (int i = 0; i < strlen(p->name); i++) refresh();\n}\n",
    # the length is computed once
    "void f(const char *s) {\n  for (size_t i = 0, n = strlen(s); i < n; i++) g(s[i]);\n}\n",
    "void f(const char *s) {\n  size_t n = strlen(s);\n  for (size_t i = 0; i < n; i++) g(s[i]);\n}\n",
])
def test_cs033_ignores_loops_that_may_change_the_length(source):
    assert lines(source, "a.c", "CS033") == []


def test_cs033_const_string_passed_to_unknown_function_is_still_reported():
    source = "void f(const char *mode) {\n  for (int i = 0; i < strlen(mode); i++) report(mode, i);\n}\n"
    assert lines(source, "a.c", "CS033") == [2]


# CS008 list scans (count / index) --------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "expected"), [
    ("def f(items):\n    items = list(items)\n    return {x: items.count(x) for x in items}\n", [3]),
    ("def f():\n    xs = [3, 1, 2]\n    for v in g():\n        print(xs.index(v))\n", [4]),
])
def test_cs008_reports_count_and_index_in_loops(source, expected):
    assert lines(source, "a.py", "CS008") == expected


@pytest.mark.parametrize("source", [
    "def f(xs):\n    for v in g():\n        print(xs.count(v))\n",  # not provably a list
    "def f():\n    xs = []\n    for v in g():\n        xs.append(v)\n        print(xs.count(v))\n",  # changes
    "def f():\n    xs = [1]\n    for v in g():\n        xs[0] = v\n        print(xs.index(v))\n",
    "def f():\n    xs = [1, 2]\n    print(xs.count(1))\n",  # not in a loop
    "def f():\n    s = 'abc'\n    for v in g():\n        print(s.count(v))\n",  # a string
])
def test_cs008_ignores_scans_that_cannot_be_hoisted(source):
    assert lines(source, "a.py", "CS008") == []


# CS034 list-as-queue ---------------------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "expected"), [
    ("def f(start):\n    queue = [start]\n    while queue:\n        node = queue.pop(0)\n        g(node)\n", [4]),
    ("def f(xs):\n    out = []\n    for x in xs:\n        out.insert(0, x)\n    return out\n", [4]),
])
def test_cs034_reports_front_operations_in_loops(source, expected):
    assert lines(source, "a.py", "CS034") == expected


@pytest.mark.parametrize("source", [
    "def f(q):\n    while q:\n        g(q.pop(0))\n",  # not provably a list (may already be a deque-like)
    "def f():\n    q = [1, 2]\n    return q.pop(0)\n",  # not in a loop
    "def f():\n    q = [1, 2]\n    while q:\n        g(q.pop())\n",  # pop from the end is O(1)
    "def f(rows):\n    for r in rows:\n        v = list(r)\n        g(v.pop(0))\n",  # rebuilt each iteration
    "def f():\n    q = [1]\n    while q:\n        g(q.pop(i))\n",
])
def test_cs034_ignores_other_pops(source):
    assert lines(source, "a.py", "CS034") == []


# CS035 sort-for-min-max ------------------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "replacement"), [
    ("def f(xs):\n    return sorted(xs)[0]\n", "min(xs)"),
    ("def f(xs):\n    return sorted(xs)[-1]\n", "max(xs)"),
    ("def f(xs):\n    return sorted(xs, reverse=True)[0]\n", "max(xs)"),
    ("def f(es):\n    return sorted(es, key=lambda e: e.t)[-1]\n", "max(es, key=lambda e: e.t)"),
])
def test_cs035_suggests_min_or_max(source, replacement):
    (finding,) = [f for f in code(source, "a.py").findings if f.rule_id == "CS035"]
    assert f"`{replacement}`" in finding.suggestion


def test_cs035_warns_about_ties_with_a_key():
    (finding,) = [f for f in code("def f(es):\n    return sorted(es, key=len)[-1]\n", "a.py").findings
                  if f.rule_id == "CS035"]
    assert "equal keys" in finding.suggestion


@pytest.mark.parametrize("source", [
    "def f(xs):\n    return sorted(xs)[1]\n",  # the second element
    "def f(xs):\n    return sorted(xs)[:3]\n",
    "def f(xs, r):\n    return sorted(xs, reverse=r)[0]\n",  # direction unknown
    "def sorted(xs):\n    return xs\n\ndef f(xs):\n    return sorted(xs)[0]\n",  # shadowed
    "def f(xs):\n    ys = sorted(xs)\n    return ys[0], ys[-1], ys\n",
])
def test_cs035_ignores_other_uses_of_sorted(source):
    assert lines(source, "a.py", "CS035") == []


# CS036 spread-accumulator ----------------------------------------------------------------------------------

def test_cs036_languages():
    assert rule_languages("CS036") == ["javascript", "typescript"]


@pytest.mark.parametrize(("source", "filename"), [
    ("const f = (xs) => xs.reduce((acc, x) => ({ ...acc, [x.id]: x }), {});\n", "a.js"),
    ("const f = (xs) => xs.reduce((acc, x) => [...acc, x.name], []);\n", "a.js"),
    ("function f(xs) {\n  return xs.reduce(function (m, x) {\n    return { ...m, [x]: true };\n  }, {});\n}\n", "a.js"),
    ("const f = (xs: X[]) => xs.reduce((acc, x) => ({ ...acc, [x.k]: x }) as Rec, {} as Rec);\n", "a.ts"),
    ("const f = (xs) => xs.reduceRight((acc, x) => Object.assign({}, acc, { [x]: 1 }), {});\n", "a.js"),
])
def test_cs036_reports_spread_accumulators(source, filename):
    assert len(lines(source, filename, "CS036")) == 1


@pytest.mark.parametrize("source", [
    "const f = (xs) => xs.reduce((acc, x) => { acc[x.id] = x; return acc; }, {});\n",
    "const f = (xs) => xs.reduce((acc, x) => acc + x, 0);\n",
    "const f = (xs) => xs.reduce((acc, x) => ({ ...x, total: acc.total + x.n }), { total: 0 });\n",
    "const f = (xs) => xs.map((x) => ({ ...x, done: true }));\n",
    "const f = (xs, base) => xs.reduce((acc, x) => [...base, x], []);\n",
    "const f = (xs) => xs.reduce((acc, x) => Object.assign(acc, { [x]: 1 }), {});\n",  # mutates: fine
])
def test_cs036_ignores_other_reducers(source):
    assert lines(source, "a.js", "CS036") == []


def test_cs036_safety_note_depends_on_the_initial_value():
    fresh = code("const f = (xs) => xs.reduce((a, x) => [...a, x], []);\n", "a.js").findings
    shared = code("const f = (xs, init) => xs.reduce((a, x) => [...a, x], init);\n", "a.js").findings
    assert "safe" in fresh[0].suggestion
    assert "not shared" in shared[0].suggestion


# CS037 needless-copy ---------------------------------------------------------------------------------------

def test_cs037_cs038_languages():
    assert rule_languages("CS037") == rule_languages("CS038") == ["cpp"]


@pytest.mark.parametrize(("source", "expected"), [
    ("int f(std::vector<int> v) {\n  return v.size() + v[0];\n}\n", [1]),
    ("bool f(std::map<std::string, int> m,\n       std::string k) {\n  return m.find(k) != m.end();\n}\n", [1, 2]),
    ("int f(const std::vector<std::string>& ws) {\n  int n = 0;\n  for (auto w : ws) n += w.size();\n"
     "  return n;\n}\n", [3]),
    ("void f(const std::vector<std::string>& ws) {\n  for (const std::string w : ws) g(w.c_str());\n}\n", [2]),
    ("using namespace std;\nint f(string s) {\n  int n = 0;\n  for (char c : s) n += c == 'a';\n  return n;\n}\n",
     [2]),
])
def test_cs037_reports_copies_that_are_only_read(source, expected):
    assert lines(source, "a.cpp", "CS037") == expected


@pytest.mark.parametrize("source", [
    "void f(std::vector<int> v) {\n  v.push_back(1);\n  g(v);\n}\n",  # modified
    "std::vector<int> f(std::vector<int> v) {\n  std::sort(v.begin(), v.end());\n  return v;\n}\n",  # returned
    "void f(std::string s) {\n  store(std::move(s));\n}\n",  # a sink
    "void f(std::string s) {\n  g(s);\n}\n",  # passed on: g may take it by value
    "int f(std::map<int, int> m) {\n  return m[0];\n}\n",  # operator[] inserts
    "void f(std::vector<int> v) {\n  v[0] = 1;\n  h(v.size());\n}\n",
    "int f(std::string_view s) {\n  return s.size();\n}\n",  # cheap to copy
    "int f(const std::string& s) {\n  return s.size();\n}\n",
    "struct A : B {\n  int f(std::string s) override {\n    return s.size();\n  }\n};\n",  # signature fixed
    "int f(const std::vector<std::string>& ws) {\n  int n = 0;\n  for (auto w : ws) { w += 'x'; n += w.size(); }\n"
    "  return n;\n}\n",
    "int f(const std::vector<int>& v) {\n  int n = 0;\n  for (auto x : v) n += x;\n  return n;\n}\n",  # cheap
    "int f(string s) {\n  return s.size();\n}\n",  # `string` without `using namespace std` may be anything
])
def test_cs037_ignores_copies_that_are_needed_or_cheap(source):
    assert lines(source, "a.cpp", "CS037") == []


# CS038 endl-in-loop ----------------------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "expected"), [
    ("void f(const std::vector<int>& v) {\n  for (int x : v)\n    std::cout << x << std::endl;\n}\n", [3]),
    ("using namespace std;\nvoid f(int n) {\n  while (n--) {\n    cout << n << endl;\n    cerr << endl;\n  }\n}\n",
     [4]),  # one finding per loop
])
def test_cs038_reports_endl_in_loops(source, expected):
    assert lines(source, "a.cpp", "CS038") == expected


@pytest.mark.parametrize("source", [
    "void f() {\n  std::cout << \"done\" << std::endl;\n}\n",
    "void f(const std::vector<int>& v) {\n  for (int x : v) std::cout << x << '\\n';\n  std::cout << std::endl;\n}\n",
    "void f() {\n  for (;;) { auto g = [] { std::cout << std::endl; }; g(); }\n}\n",  # in a lambda, not the loop
    "void f(int n) {\n  while (n--) cout << endl;\n}\n",  # `endl` without `using namespace std`
])
def test_cs038_ignores_endl_outside_loops(source):
    assert lines(source, "a.cpp", "CS038") == []


# CS039 redundant-null-check --------------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "filename"), [
    ("void f(char *p) {\n  if (p) free(p);\n}\n", "a.c"),
    ("void f(char *p) {\n  if (p != NULL) {\n    free(p);\n  }\n}\n", "a.c"),
    ("void f(struct S *s) {\n  if (NULL != s->buf) {\n    free(s->buf);\n    s->buf = NULL;\n  }\n}\n", "a.c"),
    ("void f(int *p) {\n  if (p != nullptr) delete p;\n}\n", "a.cpp"),
    ("void f(int *p) {\n  if (p) { delete[] p; p = nullptr; }\n}\n", "a.cpp"),
])
def test_cs039_reports_null_checks_before_free_and_delete(source, filename):
    assert lines(source, filename, "CS039") == [2]


@pytest.mark.parametrize(("source", "filename"), [
    ("void f(FILE *fp) {\n  if (fp) fclose(fp);\n}\n", "a.c"),  # fclose(NULL) is undefined
    ("void f(char *p) {\n  if (p) { free(p); count--; }\n}\n", "a.c"),  # does more than free
    ("void f(char *p, char *q) {\n  if (p) free(q);\n}\n", "a.c"),
    ("void f(char *p) {\n  if (p) free(p); else log_missing();\n}\n", "a.c"),
    ("void f(char *p) {\n  if (p == NULL) free(p);\n}\n", "a.c"),
    ("void f(char *p) {\n  if (p && owned) free(p);\n}\n", "a.c"),
    ("void f(int *p) {\n  if (p) release(p);\n}\n", "a.cpp"),
])
def test_cs039_ignores_other_guards(source, filename):
    assert lines(source, filename, "CS039") == []


# CS040 unused-import ---------------------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "expected"), [
    ("import os\nimport sys\n\nprint(sys.argv)\n", [1]),
    ("from typing import Any, Dict, List\n\ndef f(x: Dict[str, int]) -> int:\n    return len(x)\n", [1]),
    ("import os.path\n\nx = 1\n", [1]),
    ("from json import loads as parse\n\nx = 1\n", [1]),
])
def test_cs040_reports_unused_imports(source, expected):
    assert lines(source, "mod.py", "CS040") == expected


def test_cs040_names_only_the_unused_part_of_an_import():
    (finding,) = [f for f in code("from typing import Any, Dict\n\nx: Dict = {}\n", "m.py").findings
                  if f.rule_id == "CS040"]
    assert "`Any`" in finding.message and "Dict" not in finding.message
    assert finding.suggestion.startswith("Remove `Any`")


@pytest.mark.parametrize(("source", "filename"), [
    ("import os\n\nprint(os.sep)\n", "m.py"),
    ("import os.path\n\nprint(os.path.sep)\n", "m.py"),
    ("from typing import Optional\n\ndef f(x: 'Optional[int]'):\n    return x\n", "m.py"),  # string annotation
    ("from .core import thing\n\n__all__ = ['thing']\n", "m.py"),
    ("from .core import thing as thing\n", "m.py"),  # explicit re-export
    ("import readline  # noqa: F401\n", "m.py"),
    ("import readline  # imported for its side effects\n", "m.py"),
    ("from __future__ import annotations\n", "m.py"),
    ("try:\n    import ujson as json\nexcept ImportError:\n    import json\n", "m.py"),  # availability check
    ("from _speedups import fast\n", "m.py"),  # accelerator re-export
    ("from .core import thing\n", "__init__.py"),
    ("from collections import OrderedDict\n", "pkg/compat.py"),
    ("import os\n\ndef f():\n    return eval('os.sep')\n", "m.py"),
    ("from typing import (\n    Any,  # noqa: F401\n)\n", "m.py"),
])
def test_cs040_ignores_used_or_deliberate_imports(source, filename):
    assert lines(source, filename, "CS040") == []


# CS041 redundant-conversion --------------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "replacement"), [
    ("def f(xs):\n    return int(len(xs))\n", "len(xs)"),
    ("def f(n):\n    return str(f'{n} items')\n", "f'{n} items'"),
    ("def f(xs):\n    return list(sorted(xs))\n", "sorted(xs)"),
    ("def f(x, xs):\n    return bool(x in xs)\n", "x in xs"),
    ("def f(x):\n    return bool(not x)\n", "not x"),
    ("def f(xs):\n    return sorted(list(xs))\n", "sorted(xs)"),
    ("def f(xs):\n    return set(tuple(xs))\n", "set(xs)"),
    ("def f(x):\n    return bool(isinstance(x, int))\n", "isinstance(x, int)"),
])
def test_cs041_reports_conversions_to_the_same_type(source, replacement):
    (finding,) = [f for f in code(source, "a.py").findings if f.rule_id == "CS041"]
    assert finding.suggestion == f"Write `{replacement}`."


@pytest.mark.parametrize("source", [
    "def f(a, b):\n    return bool(a > b)\n",  # `>` may return a non-bool (NumPy arrays, SQLAlchemy columns)
    "def f(x):\n    return str(x)\n",
    "def f(xs):\n    return list(xs)\n",  # a copy may be the point
    "def f(xs):\n    return len(list(xs))\n",  # a generator has no len()
    "def f():\n    return str('literal'), float(1e309)\n",  # literals: defeat constant folding in tests
    "def len(x):\n    return 3.5\n\ndef f(xs):\n    return int(len(xs))\n",  # shadowed builtin
    "def f(xs):\n    return int(xs.count(1))\n",
])
def test_cs041_ignores_conversions_that_may_matter(source):
    assert lines(source, "a.py", "CS041") == []


# CS042 async-callback-not-awaited --------------------------------------------------------------------------

@pytest.mark.parametrize(("source", "filename"), [
    ("async function f(xs) {\n  xs.forEach(async (x) => { await g(x); });\n}\n", "a.js"),
    ("function f(m: Map<string, number>) {\n  m.forEach(async function (v) { await g(v); });\n}\n", "a.ts"),
    ("function f() {\n  return new Promise(async (resolve) => { resolve(await g()); });\n}\n", "a.js"),
])
def test_cs042_reports_ignored_async_callbacks(source, filename):
    assert lines(source, filename, "CS042") == [2]


@pytest.mark.parametrize("source", [
    "async function f(xs) {\n  for (const x of xs) await g(x);\n}\n",
    "async function f(xs) {\n  await Promise.all(xs.map(async (x) => g(x)));\n}\n",
    "function f(xs) {\n  xs.forEach((x) => g(x));\n}\n",
    "function f() {\n  return new Promise((resolve) => setTimeout(resolve, 10));\n}\n",
])
def test_cs042_ignores_awaited_or_synchronous_callbacks(source):
    assert lines(source, "a.js", "CS042") == []


# CS043 request-without-timeout -----------------------------------------------------------------------------

@pytest.mark.parametrize("source", [
    "import requests\n\ndef f(u):\n    return requests.get(u).json()\n",
    "import requests as rq\n\ndef f(u, d):\n    return rq.post(u, json=d)\n",
    "from requests import get\n\ndef f(u):\n    return get(u, stream=True)\n",
])
def test_cs043_reports_requests_without_timeout(source):
    assert lines(source, "client.py", "CS043") == [4]


@pytest.mark.parametrize(("source", "filename"), [
    ("import requests\n\ndef f(u):\n    return requests.get(u, timeout=5)\n", "client.py"),
    ("import requests\n\ndef f(u, **kw):\n    return requests.get(u, **kw)\n", "client.py"),
    ("import httpx\n\ndef f(u):\n    return httpx.get(u)\n", "client.py"),  # httpx has a default timeout
    ("def f(session, u):\n    return session.get(u)\n", "client.py"),
    ("import requests\n\ndef test_f(u):\n    requests.get(u)\n", "tests/test_client.py"),
])
def test_cs043_ignores_calls_with_a_timeout_or_other_clients(source, filename):
    assert lines(source, filename, "CS043") == []
