"""Metrics for C / C++ use the Python definitions."""

import textwrap

from codeslop_engine import analyze

SOURCE = textwrap.dedent("""\
    // header comment
    /* block
       comment */
    #include <vector>

    struct Point;  // a forward declaration is not a class definition

    class Store {
     public:
      explicit Store(int n) : n_(n) {}  // trailing comment
      int find(int id) const {
        for (int i = 0; i < n_; i++) {
          if (i == id && id > 0) return i;
        }
        return -1;
      }
     private:
      int n_;
    };

    int render(const Store& store, int id) {
      auto pick = [&](int x) { return store.find(x); };
      return id > 0 ? pick(id) : 0;
    }
    """)


def test_line_counts():
    m = analyze(SOURCE, filename="store.cpp").metrics
    assert m.total_lines == 24
    assert m.comment_lines == 3  # the header comment and the two-line block comment
    assert m.blank_lines == 3
    assert m.code_lines == 18


def test_functions_classes_and_complexity():
    m = analyze(SOURCE, filename="store.cpp").metrics
    names = {f.qualified_name: f for f in m.functions}
    assert list(names) == ["Store::Store", "Store::find", "render", "render.<locals>.pick"]
    assert m.class_count == 1
    assert names["Store::find"].cyclomatic_complexity == 4  # for, if, &&
    assert names["Store::find"].max_nesting_depth == 2
    assert names["render"].cyclomatic_complexity == 2  # ?: (the lambda is its own function)
    assert names["render"].parameters == 2
    assert names["Store::Store"].parameters == 1
    assert 0 <= names["Store::find"].maintainability_index <= 100
    assert m.halstead_volume > 0


def test_void_parameter_list_means_none():
    m = analyze("int main(void) { return 0; }\n", filename="a.c").metrics
    assert m.functions[0].parameters == 0


def test_switch_cases_count_but_default_does_not():
    source = ("int f(int a) {\n  switch (a) {\n    case 1: return 1;\n    case 2: return 2;\n"
              "    default: return 0;\n  }\n}\n")
    (fn,) = analyze(source, filename="a.c").metrics.functions
    assert fn.cyclomatic_complexity == 3


def test_else_if_chain_is_not_deeper_nesting():
    source = "int f(int a) {\n  if (a == 1) { return 1; } else if (a == 2) { return 2; } else { return 0; }\n}\n"
    (fn,) = analyze(source, filename="a.c").metrics.functions
    assert fn.max_nesting_depth == 1
