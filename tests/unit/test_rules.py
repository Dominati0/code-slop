"""Each rule gets at least one positive and one negative case."""

from tests.conftest import rule_ids, run


def ids(source: str) -> list[str]:
    return rule_ids(run(source))


# CS001 unused-variable
def test_unused_variable_detected():
    report = run("""
        def f():
            x = compute()
            return 1
    """)
    finding = next(f for f in report.findings if f.rule_id == "CS001")
    assert "`x`" in finding.message and finding.location.line == 3 and finding.symbol == "f"


def test_unused_variable_ignores_used_underscore_global_and_closures():
    assert "CS001" not in ids("""
        counter = 0
        def f():
            global counter
            counter = 1
            _ignored = 2
            used = 3
            def inner():
                return used
            return inner
    """)


def test_unused_variable_skipped_when_locals_is_used():
    assert "CS001" not in ids("""
        def f():
            name = "x"
            return "{name}".format(**locals())
    """)


def test_unused_unpacking_target_has_lower_confidence():
    report = run("""
        def f(pair):
            a, b = pair
            return a
    """)
    [finding] = [f for f in report.findings if f.rule_id == "CS001"]
    assert "`b`" in finding.message and finding.confidence < 0.9


# CS002 unreachable-code
def test_unreachable_after_return():
    report = run("""
        def f():
            return 1
            print("never")
    """)
    [finding] = [f for f in report.findings if f.rule_id == "CS002"]
    assert finding.location.line == 4 and finding.confidence == 1.0


def test_unreachable_after_continue_in_loop():
    assert "CS002" in ids("""
        for i in range(3):
            continue
            print(i)
    """)


def test_no_unreachable_when_return_is_last():
    assert "CS002" not in ids("""
        def f(x):
            if x:
                return 1
            return 2
    """)


# CS003 duplicate-expression
def test_duplicate_expression_detected():
    assert "CS003" in ids("""
        def f(a, b, c):
            x = a * b + c
            y = a * b + c
            return x, y
    """)


def test_duplicate_expression_ignored_when_operand_reassigned():
    assert "CS003" not in ids("""
        def f(a, b, c):
            x = a * b + c
            a = a + 1
            y = a * b + c
            return x, y
    """)


def test_duplicate_expression_ignores_impure_calls():
    assert "CS003" not in ids("""
        def f(q):
            first = q.pop() + q.pop() * 2
            second = q.pop() + q.pop() * 2
            return first, second
    """)


def test_duplicate_expression_ignored_when_operand_mutated_in_place():
    # Found by running Code Slop on itself: `hits` changes between the two `now - hits[0]`.
    assert "CS003" not in ids("""
        def f(hits, now, window):
            while hits and now - hits[0] >= window:
                hits.popleft()
            return window - (now - hits[0])
    """)


# CS004 excessive-nesting
def test_excessive_nesting_detected():
    report = run("""
        def f(rows):
            for row in rows:
                if row:
                    for cell in row:
                        if cell:
                            if cell > 1:
                                return cell
    """)
    [finding] = [f for f in report.findings if f.rule_id == "CS004"]
    assert "5 levels" in finding.message


def test_elif_chain_is_not_nesting():
    assert "CS004" not in ids("""
        def f(x):
            if x == 1:
                return 1
            elif x == 2:
                return 2
            elif x == 3:
                return 3
            elif x == 4:
                return 4
            elif x == 5:
                return 5
            return 0
    """)


# CS005 high-cyclomatic-complexity
def test_high_complexity_detected():
    branches = "\n".join(f"    if x == {i}:\n        return {i}" for i in range(12))
    report = run(f"def f(x):\n{branches}\n    return -1\n")
    [finding] = [f for f in report.findings if f.rule_id == "CS005"]
    assert "13" in finding.message


# CS006 loop-invariant-computation
def test_loop_invariant_call_detected():
    assert "CS006" in ids("""
        def f(items, limits):
            out = []
            for item in items:
                if item < max(limits):
                    out.append(item)
            return out
    """)


def test_loop_variant_call_not_flagged():
    assert "CS006" not in ids("""
        def f(items, limits):
            for item in items:
                limits.append(item)
                print(max(limits))
    """)


# CS007 single-method-class
def test_single_method_class_detected():
    assert "CS007" in ids("""
        class Greeter:
            def __init__(self, name):
                self.name = name
            def greet(self):
                return "hi " + self.name
    """)


def test_class_with_base_or_more_methods_not_flagged():
    assert "CS007" not in ids("""
        class Handler(Base):
            def __init__(self):
                pass
            def handle(self):
                pass
        class Stack:
            def __init__(self):
                self.items = []
            def push(self, x):
                self.items.append(x)
            def pop(self):
                return self.items.pop()
    """)


# CS008 list-membership-in-loop
def test_list_membership_in_loop_detected():
    assert "CS008" in ids("""
        def f(items):
            seen = []
            for item in items:
                if item not in seen:
                    seen.append(item)
            return seen
    """)


def test_set_membership_in_loop_not_flagged():
    assert "CS008" not in ids("""
        def f(items):
            seen = set()
            return [i for i in items if i in seen]
    """)


def test_membership_in_comprehension_condition_is_flagged():
    assert "CS008" in ids("""
        def f(items, other):
            allowed = list(other)
            return [i for i in items if i in allowed]
    """)


def test_list_rebuilt_each_iteration_not_flagged():
    # Found by running Code Slop on itself: the list does not grow with the loop.
    assert "CS008" not in ids("""
        def f(classes):
            for cls in classes:
                names = [m.name for m in cls.methods]
                if "__init__" in names:
                    yield cls
    """)


# CS009 range-len-indexing
def test_range_len_indexing_detected():
    assert "CS009" in ids("""
        def f(xs):
            for i in range(len(xs)):
                print(xs[i])
    """)


def test_range_len_without_indexing_not_flagged():
    assert "CS009" not in ids("""
        def f(xs):
            for i in range(len(xs)):
                print(i)
    """)


# CS010 string-concatenation-in-loop
def test_string_concat_in_loop_detected():
    assert "CS010" in ids("""
        def f(words):
            out = ""
            for w in words:
                out += w
            return out
    """)


def test_numeric_accumulation_not_flagged():
    assert "CS010" not in ids("""
        def f(nums):
            total = 0
            for n in nums:
                total += n
            return total
    """)


# CS011 trivial-wrapper
def test_trivial_wrapper_detected():
    assert "CS011" in ids("""
        def load(path):
            return read_file(path)
    """)


def test_wrapper_that_transforms_arguments_not_flagged():
    assert "CS011" not in ids("""
        def load(path):
            return read_file(path.strip())
    """)


# CS012 redundant-boolean
def test_redundant_boolean_return_detected():
    report = run("""
        def f(x):
            if x > 3:
                return True
            else:
                return False
    """)
    [finding] = [f for f in report.findings if f.rule_id == "CS012"]
    assert "return bool(x > 3)" in finding.suggestion


def test_compare_to_true_detected():
    assert "CS012" in ids("ok = flag == True\n")


def test_is_true_is_not_flagged():
    assert "CS012" not in ids("ok = flag is True\n")


# CS013 / CS017 exception handling
def test_bare_except_and_silenced_exception():
    found = ids("""
        try:
            work()
        except:
            pass
    """)
    assert "CS013" in found and "CS017" in found


def test_specific_handled_exception_not_flagged():
    found = ids("""
        try:
            work()
        except ValueError as exc:
            log(exc)
    """)
    assert "CS013" not in found and "CS017" not in found


# CS014 mutable-default-argument
def test_mutable_default_detected():
    found = ids("def f(a=[], *, b=dict()):\n    return a, b\n")
    assert found.count("CS014") == 2


def test_none_default_not_flagged():
    assert "CS014" not in ids("def f(a=None, b=()):\n    return a, b\n")


# CS015 / CS016 size rules
def test_long_function_detected():
    body = "\n".join(f"    x{i} = {i}" for i in range(60))
    assert "CS015" in ids(f"def f():\n{body}\n    return x0\n")


def test_too_many_parameters_ignores_self():
    found = ids("""
        class A:
            def m(self, a, b, c, d, e, f):
                return a
        def g(a, b, c, d, e, f, h):
            return a
    """)
    assert found.count("CS016") == 1


def test_every_finding_has_required_fields(fixture_source):
    from codeslop_engine import analyze

    report = analyze(fixture_source("sloppy.py"), filename="sloppy.py")
    assert report.findings
    for f in report.findings:
        assert f.rule_id.startswith("CS")
        assert f.message and f.evidence and f.suggestion
        assert 0 < f.confidence <= 1
        assert f.location.line >= 1
