"""Big-O estimation for C / C++: estimates where the evidence supports one, unknown otherwise."""

import textwrap

import pytest
from codeslop_engine import analyze
from codeslop_engine.models import ValueKind


def estimates(source: str, filename: str = "a.cpp") -> dict[str, tuple[str, str]]:
    report = analyze(textwrap.dedent(source), filename=filename)
    assert report.parsed, report.syntax_error
    label = lambda e: e.notation if e.kind is ValueKind.ESTIMATED else "unknown"  # noqa: E731
    return {f.qualified_name: (label(f.time_complexity), label(f.space_complexity)) for f in report.metrics.functions}


def reasons(source: str, name: str, filename: str = "a.cpp", space: bool = False) -> list[str]:
    report = analyze(textwrap.dedent(source), filename=filename)
    fn = next(f for f in report.metrics.functions if f.qualified_name == name)
    return (fn.space_complexity if space else fn.time_complexity).reasons


PRELUDE = "#include <vector>\n"
SIGNATURE = ("int f(std::vector<int>& v, std::vector<int>& w, std::unordered_set<int>& h, std::set<int>& t, "
             "std::string& s, std::list<int>& l, char* p, int n) {\n")


@pytest.mark.parametrize(("body", "time"), [
    ("return n + 1;", "O(1)"),
    ("int s = 0; for (int i = 0; i < n; i++) s += i; return s;", "O(n)"),
    ("int s = 0; for (size_t i = 0; i < v.size(); ++i) s += v[i]; return s;", "O(n)"),
    ("int s = 0; for (int i = (int)v.size() - 1; i >= 0; i--) s += v[i]; return s;", "O(n)"),
    ("int s = 0; for (int i = 0; i < 16; i++) s += i; return s;", "O(1)"),
    ("int s = 0; for (int i = 1; i < n; i *= 2) s++; return s;", "O(log n)"),
    ("int s = 0; for (int i = n; i > 0; i >>= 1) s++; return s;", "O(log n)"),
    ("int s = 0; for (int x : v) s += x; return s;", "O(n)"),
    ("int s = 0; for (int x : {1, 2, 3}) s += x; return s;", "O(1)"),
    ("int s = 0; for (int x : v) for (int y : w) s += x * y; return s;", "O(n^2)"),
    ("int s = 0; for (int i = 0; i < n; i++) for (int j = i + 1; j < n; j++) s++; return s;", "O(n^2)"),
    ("int s = 0; for (int i = 0; i < n; i++) for (int j = i; j > 0; j--) s++; return s;", "O(n^2)"),
    ("int s = 0; for (int i = 0; i < n * n; i++) s++; return s;", "unknown"),  # n * n is not linear
    ("int s = 0; while (n > 0) { n--; s++; } return s;", "unknown"),
    ("int s = 0; do { s++; } while (s < n); return s;", "unknown"),
    ("int s = 0; for (;;) { if (s++ > n) break; } return s;", "unknown"),
    ("int s = 0; for (int i = 0; i < n; i++) { i += 2; s++; } return s;", "unknown"),
    ("int s = 0; for (auto& row : v) for (int i = 0; i < row; i++) s++; return s;", "unknown"),
    ("std::sort(v.begin(), v.end()); return 0;", "O(n log n)"),
    ("std::sort(v.begin(), v.end(), [](int a, int b) { return a > b; }); return 0;", "O(n log n)"),
    ("return std::binary_search(v.begin(), v.end(), n) ? 1 : 0;", "O(log n)"),
    ("return (int)std::count(v.begin(), v.end(), n);", "O(n)"),
    ("int s = 0; for (int x : w) s += (int)std::count(v.begin(), v.end(), x); return s;", "O(n^2)"),
    ("int s = 0; for (int x : w) s += (int)h.count(x); return s;", "O(n)"),
    ("int s = 0; for (int x : w) s += (int)t.count(x); return s;", "O(n log n)"),
    ("for (int x : w) v.push_back(x); return 0;", "O(n)"),
    ("for (int x : w) v.insert(v.begin(), x); return 0;", "O(n^2)"),
    ("for (int x : w) l.push_front(x); return 0;", "O(n)"),
    ("return (int)s.find('x');", "O(n)"),
    ("return (int)strlen(p);", "O(n)"),
    ("int s = 0; for (int i = 0; i < strlen(p); i++) s++; return s;", "O(n^2)"),
    ("int s = 0; for (int i = 0, m = strlen(p); i < m; i++) s++; return s;", "unknown"),  # two declarators
    ("printf(\"%d\", n); return 0;", "O(1)"),
    ("return helper(n);", "unknown"),  # not visible
    ("return MACRO_CALL(n);", "unknown"),
    ("int (*fp)(int) = 0; return fp(n);", "unknown"),
    ("return v.frobnicate();", "unknown"),  # not a modelled std::vector method
    ("std::vector<int> copy(v); return (int)copy.size();", "O(n)"),
    ("std::vector<int> grid(n, 0); return (int)grid.size();", "O(n)"),
    ("int buffer[64]; for (int x : buffer) n += x; return n;", "O(1)"),
    ("goto end; end: return 0;", "unknown"),
])
def test_time_estimates(body, time):
    result = estimates(PRELUDE + SIGNATURE + body + "\n}\n")
    assert result["f"][0] == time


@pytest.mark.parametrize(("body", "space"), [
    ("int s = 0; for (int x : v) s += x; return s;", "O(1)"),
    ("std::vector<int> out; for (int x : v) out.push_back(x); return 0;", "O(n)"),
    ("std::vector<int> out(n); return 0;", "O(n)"),
    ("std::vector<int> out(64); return 0;", "O(1)"),
    ("std::unordered_set<int> seen; for (int x : v) seen.insert(x); return 0;", "O(n)"),
    ("std::vector<std::vector<int>> g; for (int x : v) for (int y : w) g.push_back({x, y}); return 0;", "O(n^2)"),
    ("int* a = new int[n]; delete[] a; return 0;", "O(n)"),
    ("int* a = (int*)malloc(n * sizeof(int)); free(a); return 0;", "O(n)"),
    ("int* a = (int*)calloc(n, sizeof(int)); free(a); return 0;", "O(n)"),
    ("int* a = (int*)malloc(n * n); free(a); return 0;", "unknown"),
    ("char* d = strdup(p); free(d); return 0;", "O(n)"),
    ("int buf[n]; return buf[0];", "O(n)"),
    ("std::string out; for (int x : v) out += 'a'; return 0;", "O(n)"),
    ("std::map<int, int> m; for (int x : v) m[x] = 1; return 0;", "O(n)"),
])
def test_space_estimates(body, space):
    result = estimates(PRELUDE + SIGNATURE + body + "\n}\n")
    assert result["f"][1] == space


def test_constants_bound_loops():
    source = """
        #define MAXN 128
        enum { kSlots = 8 };
        static const int kBuckets = 154;
        int f(void) {
            int s = 0;
            for (int i = 0; i < MAXN; i++) s++;
            for (int i = 0; i < kSlots; i++) s++;
            for (int i = 0; i < kBuckets; i++) s++;
            return s;
        }
    """
    assert estimates(source, "a.c")["f"] == ("O(1)", "O(1)")


def test_same_file_calls_methods_and_recursion():
    source = """
        #include <vector>
        int sum(const std::vector<int>& v) { int s = 0; for (int x : v) s += x; return s; }
        int twice(const std::vector<int>& v) { return 2 * sum(v); }
        int fact(int n) { return n <= 1 ? 1 : n * fact(n - 1); }
        int ping(int n);
        int pong(int n) { return n == 0 ? 0 : ping(n - 1); }
        int ping(int n) { return n == 0 ? 0 : pong(n - 1); }
        class Stack {
         public:
          void push(int x) { items_.push_back(x); }
          int total() const { int t = 0; for (int x : items_) t += x; return t; }
          int doubled() const { return total() * 2; }
          bool has(int x) const { return lookup_.count(x) > 0; }
         private:
          std::vector<int> items_;
          std::unordered_set<int> lookup_;
        };
        int use(Stack& s, int n) { for (int i = 0; i < n; i++) s.push(i); return s.total(); }
    """
    result = estimates(source)
    assert result["twice"][0] == "O(n)"
    assert result["fact"] == ("unknown", "unknown")
    assert result["pong"][0] == "unknown" and result["ping"][0] == "unknown"
    assert result["Stack::push"] == ("O(1)", "O(1)")
    assert result["Stack::total"][0] == "O(n)"
    assert result["Stack::doubled"][0] == "O(n)"
    assert result["Stack::has"][0] == "O(1)"
    assert result["use"][0] == "O(n)"


def test_local_lambda_is_resolved():
    source = """
        #include <vector>
        int f(const std::vector<int>& v) {
            auto add = [](int a, int b) { return a + b; };
            int s = 0;
            for (int x : v) s = add(s, x);
            return s;
        }
    """
    assert estimates(source)["f"][0] == "O(n)"


def test_macro_used_as_a_statement_is_unknown():
    source = "int f(int n) {\n  int k = 0;\n  REPEAT(n) { k++; }\n  return k;\n}\n"
    report = analyze(source, filename="a.c")
    assert [f.name for f in report.metrics.functions] == ["f"]  # `REPEAT(n) {}` is not a nested function
    assert "macro used as a statement" in report.metrics.functions[0].time_complexity.reasons[0]


def test_reasons_name_the_evidence():
    source = PRELUDE + SIGNATURE + "int s = 0; for (int i = 0; i < strlen(p); i++) s++; return s;\n}\n"
    text = " ".join(reasons(source, "f"))
    assert "`strlen` walks its whole buffer" in text
    assert "loop header costs O(n) on every iteration" in text

    tree = PRELUDE + SIGNATURE + "int s = 0; for (int x : w) s += (int)t.count(x); return s;\n}\n"
    assert any("ordered container is O(log n)" in r for r in reasons(tree, "f"))

    hashed = PRELUDE + SIGNATURE + "int s = 0; for (int x : w) s += (int)h.count(x); return s;\n}\n"
    assert any("O(1) per operation on average" in r for r in reasons(hashed, "f"))

    unknown = PRELUDE + SIGNATURE + "return helper(n);\n}\n"
    assert reasons(unknown, "f") == ["line 3: calls `helper`, whose cost is not visible to static analysis."]

    grown = PRELUDE + SIGNATURE + "std::vector<int> out; for (int x : v) out.push_back(x); return 0;\n}\n"
    assert any("grows a container" in r for r in reasons(grown, "f", space=True))


def test_triangular_loop_is_an_upper_bound():
    source = PRELUDE + SIGNATURE + "int s = 0; for (int i = 0; i < n; i++) for (int j = i + 1; j < n; j++) s++;" \
        " return s;\n}\n"
    assert any("upper bound" in r for r in reasons(source, "f"))
