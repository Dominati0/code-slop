"""Python implementations of the rules taught by the slop corpus (tests/fixtures/slop-corpus): CS031 onwards."""

from __future__ import annotations

import ast
import io
import tokenize

from .. import aislop, placeholders
from ..models import Dimension, Severity
from .base import RuleContext, RuleSpec, rule
from .efficiency import _container_kinds, _innermost_loop, _rebound_in, _scope_of
from .patterns import _comment_blocks


def _innermost_function(ctx: RuleContext, line: int):
    best = None
    for info in ctx.functions:  # later entries are nested deeper
        node = info.node
        if node.lineno < line <= (node.end_lineno or node.lineno):
            best = info
    return best


@rule("CS031", "placeholder-code", Dimension.RELIABILITY,
      "A comment inside a function admitting its code is a stand-in: \"In a real application, you would…\", "
      "\"for demonstration purposes\", \"replace with actual …\", \"mock data for now\".",
      rationale=("A stub that returns invented data or reports success it did not earn looks finished to every "
                 "caller. Either do the work or fail loudly until it exists."))
def placeholder_code(ctx: RuleContext, spec: RuleSpec):
    if placeholders.skips_file(ctx.filename):
        return
    blocks: list[tuple[int, str]] = [(b.start_line, b.text) for b in _comment_blocks(ctx.source)]
    for info in ctx.functions:
        doc = ast.get_docstring(info.node, clean=False)
        if doc and info.node.body:
            blocks.append((info.node.body[0].lineno, doc))
    reported: set[str] = set()
    for line, raw in sorted(blocks):
        info = _innermost_function(ctx, line)
        if info is None or info.qualified_name in reported:
            continue
        phrase = placeholders.placeholder_phrase(raw)
        if phrase is None:
            continue
        reported.add(info.qualified_name)
        yield ctx.finding_at_line(spec, line, severity=Severity.MEDIUM,
                                  message=placeholders.message(info.qualified_name, phrase),
                                  suggestion=placeholders.SUGGESTIONS["python"], confidence=0.75,
                                  symbol=info.qualified_name)


def _only_reraises(handler: ast.ExceptHandler) -> bool:
    """`except …: raise` or `except … as e: raise e`."""
    if len(handler.body) != 1 or not isinstance(handler.body[0], ast.Raise):
        return False
    stmt = handler.body[0]
    if stmt.cause is not None:
        return False
    if stmt.exc is None:
        return True
    return isinstance(stmt.exc, ast.Name) and handler.name is not None and stmt.exc.id == handler.name


@rule("CS032", "useless-catch", Dimension.REDUNDANCY,
      "A try statement whose every handler only re-raises what it caught (`except Exception as e: raise e`, "
      "`catch (e) { throw e; }`, `catch (...) { throw; }`).",
      rationale=("A handler that rethrows unchanged handles nothing: the exception would propagate the same way "
                 "without it. It adds a block and an indentation level, and suggests error handling that is "
                 "not there."))
def useless_catch(ctx: RuleContext, spec: RuleSpec):
    for node in ast.walk(ctx.tree):
        if not isinstance(node, ast.Try) or not node.handlers:
            continue
        if not all(_only_reraises(h) for h in node.handlers):
            continue
        first = node.handlers[0]
        named = any(isinstance(h.body[0], ast.Raise) and h.body[0].exc is not None for h in node.handlers)
        if node.finalbody:
            suggestion = "Remove the `except` clause and keep `try: … finally: …`."
        else:
            suggestion = ("Remove the `try`/`except` and let the exception propagate. To add context, raise a new "
                          "exception `from` the original; to recover, handle it.")
        if named:
            suggestion += " (`raise e` also adds a misleading line to the traceback; a bare `raise` would not.)"
        yield ctx.finding(spec, first, severity=Severity.LOW,
                          message=f"The `try` on line {node.lineno} only re-raises what it catches.",
                          suggestion=suggestion, confidence=0.9, evidence=ctx.snippet(first, 2))


@rule("CS034", "list-as-queue", Dimension.EFFICIENCY,
      "`xs.pop(0)` or `xs.insert(0, v)` inside a loop, on a list: each call shifts every other element.",
      rationale=("Removing or inserting at the front of a Python list moves all the other elements, so draining or "
                 "filling a list from the front in a loop is O(n²). `collections.deque` does both ends in O(1)."))
def list_as_queue(ctx: RuleContext, spec: RuleSpec):
    kinds_cache: dict[int, dict[str, str]] = {}
    for node in ast.walk(ctx.tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and not node.keywords):
            continue
        method, args = node.func.attr, node.args
        front = (method == "pop" and len(args) == 1) or (method == "insert" and len(args) == 2)
        if not front or not (isinstance(args[0], ast.Constant) and args[0].value == 0
                             and type(args[0].value) is int):
            continue
        name = node.func.value.id
        scope = _scope_of(ctx, node)
        kinds = kinds_cache.setdefault(id(scope), _container_kinds(scope))
        loop = _innermost_loop(ctx, node, include_comprehensions=True)
        if kinds.get(name) != "list" or loop is None or _rebound_in(loop, name):
            continue  # a list rebuilt on every iteration does not grow with the loop
        other = "popleft()" if method == "pop" else f"appendleft({ast.unparse(args[1])})"
        yield ctx.finding(
            spec, node, severity=Severity.MEDIUM,
            message=(f"`{ast.unparse(node)}` shifts every element of the list `{name}`, on each iteration of the "
                     f"loop on line {loop.lineno}: O(n) per call, O(n²) overall."),
            suggestion=(f"Make `{name}` a `collections.deque` and call `{name}.{other}` (O(1)). If nothing is added "
                        "while draining, iterate over the list instead."),
            confidence=0.8,
            evidence=f"`{name}` is assigned a list in this scope")


def _builtin_shadowed(tree: ast.Module, name: str) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) and node.name == name:
            return True
        if isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Store):
            return True
        if isinstance(node, ast.alias) and (node.asname or node.name.split(".")[0]) == name:
            return True
        if isinstance(node, ast.arg) and node.arg == name:
            return True
    return False


def _index(node: ast.expr) -> int | None:
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant)
            and type(node.operand.value) is int):
        return -node.operand.value
    return None


@rule("CS035", "sort-for-min-max", Dimension.EFFICIENCY,
      "`sorted(xs)[0]` or `sorted(xs)[-1]` (with or without `key=` / `reverse=`): a full sort to read one end.",
      rationale=("Sorting is O(n log n) and copies the whole sequence; `min` and `max` find the same element in "
                 "one O(n) pass without a copy."))
def sort_for_min_max(ctx: RuleContext, spec: RuleSpec):
    shadowed: bool | None = None
    for node in ast.walk(ctx.tree):
        if not (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name) and node.value.func.id == "sorted"):
            continue
        call = node.value
        position = _index(node.slice)
        keywords = {k.arg: k.value for k in call.keywords}
        if position not in {0, -1} or len(call.args) != 1 or set(keywords) - {"key", "reverse"} or None in keywords:
            continue
        reverse = keywords.get("reverse")
        if reverse is not None and not (isinstance(reverse, ast.Constant) and isinstance(reverse.value, bool)):
            continue
        if shadowed is None:
            shadowed = _builtin_shadowed(ctx.tree, "sorted")
        if shadowed:
            return
        descending = bool(reverse is not None and reverse.value)
        wanted = "min" if (position == 0) != descending else "max"
        key = f", key={ast.unparse(keywords['key'])}" if "key" in keywords else ""
        replacement = f"{wanted}({ast.unparse(call.args[0])}{key})"
        caveats = ["on an empty sequence it raises ValueError instead of IndexError"]
        if position == -1 and "key" in keywords:
            caveats.insert(0, f"among items with equal keys {wanted}() returns the first, `sorted(...)[-1]` the last")
        yield ctx.finding(
            spec, node, severity=Severity.LOW,
            message=f"`{ast.unparse(node)}` sorts the whole sequence (O(n log n), plus a copy) to read one element.",
            suggestion=f"Use `{replacement}`: one O(n) pass, no copy. Note that {' and '.join(caveats)}.",
            confidence=0.85)


# --------------------------------------------------------------------------------------------- CS040

def _annotation_names(tree: ast.Module) -> set[str]:
    """Names used inside string annotations (`x: "Optional[int]"`)."""
    names: set[str] = set()
    annotations: list[ast.expr] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.arg | ast.AnnAssign) and node.annotation is not None:
            annotations.append(node.annotation)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.returns is not None:
            annotations.append(node.returns)
    for annotation in annotations:
        for n in ast.walk(annotation):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                try:
                    names |= {m.id for m in ast.walk(ast.parse(n.value, mode="eval")) if isinstance(m, ast.Name)}
                except SyntaxError:
                    continue
    return names


def _dunder_all(tree: ast.Module) -> set[str] | None:
    """The names listed in `__all__`, or None when `__all__` is built in a way that cannot be read."""
    found: set[str] = set()
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] \
            if isinstance(node, ast.AugAssign | ast.AnnAssign) else []
        if not any(isinstance(t, ast.Name) and t.id == "__all__" for t in targets):
            continue
        value = node.value
        if not isinstance(value, ast.List | ast.Tuple):
            return None
        found |= {e.value for e in value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
    return found


_DYNAMIC = {"eval", "exec", "globals", "locals", "vars", "__import__"}


@rule("CS040", "unused-import", Dimension.REDUNDANCY,
      "A module-level import whose name is never used in the file (as pyflakes' F401).",
      rationale=("Imports nobody uses slow start-up, suggest dependencies that are not there and hide the ones "
                 "that matter; generated code often imports a standard set of modules 'just in case'."))
def unused_import(ctx: RuleContext, spec: RuleSpec):
    filename = (ctx.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    if filename in {"__init__.py", "compat.py", "_compat.py", "compatibility.py"}:
        return  # package re-exports and compatibility shims, which exist to be imported from
    used: set[str] = set()
    for node in ast.walk(ctx.tree):
        if isinstance(node, ast.Name):
            used.add(node.id)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _DYNAMIC:
            return  # names may be used through strings
    used |= _annotation_names(ctx.tree)
    exported = _dunder_all(ctx.tree)
    if exported is None:
        return
    used |= exported
    guarded = {id(n) for stmt in ast.walk(ctx.tree) if isinstance(stmt, ast.Try)
               for block in (stmt.body, stmt.orelse) for n in block}  # availability checks
    for stmt in ctx.tree.body:
        if not isinstance(stmt, ast.Import | ast.ImportFrom) or id(stmt) in guarded:
            continue
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
            continue
        if isinstance(stmt, ast.ImportFrom) and ((stmt.level > 0 and stmt.module is None)
                                                 or (stmt.module or "").split(".")[-1].startswith("_")):
            continue  # `from _accel import *names*` / `from . import _sub`: re-exports or side-effect imports
        text = "\n".join(ctx.lines[stmt.lineno - 1:stmt.end_lineno or stmt.lineno]).lower()
        if "noqa" in text or "side effect" in text or "side-effect" in text:
            continue
        unused = []
        for alias in stmt.names:
            if alias.name == "*" or (alias.asname is not None and alias.asname == alias.name.split(".")[-1]
                                     and alias.asname == alias.name):
                continue  # `import x as x`: an explicit re-export
            bound = alias.asname or alias.name.split(".")[0]
            if bound not in used:
                unused.append(alias.asname or alias.name)
        if not unused:
            continue
        shown = ", ".join(f"`{n}`" for n in unused)
        every = len(unused) == len(stmt.names)
        yield ctx.finding(
            spec, stmt, severity=Severity.LOW,
            message=f"{shown} {'is' if len(unused) == 1 else 'are'} imported but never used in this file.",
            suggestion=("Delete the import." if every else f"Remove {shown} from the import.")
            + " If it is imported for its side effects or to re-export it, say so (`import x as x`, `__all__`, "
              "or a `# noqa: F401` comment).",
            confidence=0.85, evidence=ctx.snippet(stmt, 1))


# --------------------------------------------------------------------------------------------- CS041

#: Builtin calls whose result always has the given type.
_RETURNS = {"len": "int", "sorted": "list", "str": "str", "repr": "str", "int": "int", "float": "float",
            "list": "list", "isinstance": "bool", "issubclass": "bool", "callable": "bool", "bool": "bool",
            "hasattr": "bool", "tuple": "tuple", "set": "set", "dict": "dict", "ascii": "str", "format": "str",
            "chr": "str", "ord": "int", "hash": "int", "id": "int"}
#: Wrappers that only copy an iterable into a new container, so an inner copy is wasted.
_COPIES_ANYWAY = {"sorted", "set", "list", "tuple", "frozenset"}


def _result_type(node: ast.expr) -> str | None:
    """The builtin type ``node`` always evaluates to, when the syntax alone guarantees it."""
    if isinstance(node, ast.JoinedStr):
        return "str"
    if isinstance(node, ast.Constant) and type(node.value) in {str, int, float, bool}:
        return type(node.value).__name__
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return "bool"
    if isinstance(node, ast.Compare) and all(isinstance(op, ast.In | ast.NotIn | ast.Is | ast.IsNot)
                                             for op in node.ops):
        return "bool"  # `in` and `is` always give a bool; `==` / `<` may not (NumPy, SQLAlchemy)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _RETURNS:
        return _RETURNS[node.func.id]
    if isinstance(node, ast.ListComp | ast.List):
        return "list"
    return None


@rule("CS041", "redundant-conversion", Dimension.SIMPLICITY,
      "A builtin conversion applied to a value that already has that type (`int(len(x))`, `str(f\"…\")`, "
      "`list(sorted(x))`, `bool(x in y)`), or an inner copy the outer call makes anyway (`sorted(list(x))`).",
      rationale=("A conversion to the type a value already has does nothing but cost a call, and `list` / `tuple` "
                 "around a fresh list copies it again. It also suggests the author was not sure what the inner "
                 "expression returns."))
def redundant_conversion(ctx: RuleContext, spec: RuleSpec):
    shadowed: dict[str, bool] = {}

    def builtin(name: str) -> bool:
        if name not in shadowed:
            shadowed[name] = _builtin_shadowed(ctx.tree, name)
        return not shadowed[name]

    for node in ast.walk(ctx.tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and len(node.args) == 1
                and not node.keywords and not isinstance(node.args[0], ast.Starred)):
            continue
        outer, inner = node.func.id, node.args[0]
        if outer not in {"int", "str", "float", "bool", "list", "tuple", "sorted", "set"}:
            continue
        inner_type = _result_type(inner)
        inner_name = inner.func.id if isinstance(inner, ast.Call) and isinstance(inner.func, ast.Name) else None
        if inner_name is not None and not builtin(inner_name):
            continue
        if outer in {"int", "str", "float", "bool"} and inner_type == outer and not isinstance(inner, ast.Constant):
            # (`str('x')` / `float(1e309)` around a literal is left alone: tests use it to defeat constant folding)
            replacement = ast.unparse(inner)
            what = f"`{ast.unparse(inner)}` is already a{'n' if outer == 'int' else ''} `{outer}`"
        elif outer == "list" and inner_type == "list" and inner_name == "sorted":
            replacement = ast.unparse(inner)
            what = "`sorted()` already returns a new list"
        elif outer in _COPIES_ANYWAY and inner_name in {"list", "tuple"} and isinstance(inner, ast.Call) \
                and len(inner.args) == 1 and not inner.keywords:
            replacement = f"{outer}({ast.unparse(inner.args[0])})"
            what = f"`{outer}()` accepts any iterable, so the inner `{inner_name}()` copy is thrown away"
        else:
            continue
        if not builtin(outer):
            continue
        yield ctx.finding(
            spec, node, severity=Severity.LOW,
            message=f"`{ast.unparse(node)}`: {what}.",
            suggestion=f"Write `{replacement}`.",
            confidence=0.9)


# --------------------------------------------------------------------------------------------- CS043

_HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "request"}


def _requests_aliases(tree: ast.Module) -> tuple[set[str], set[str]]:
    """Names bound to the `requests` module, and names imported from it (`from requests import get`)."""
    modules, functions = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules |= {a.asname or a.name for a in node.names if a.name == "requests"}
        elif isinstance(node, ast.ImportFrom) and node.module == "requests" and node.level == 0:
            functions |= {a.asname or a.name for a in node.names if a.name in _HTTP_METHODS}
    return modules, functions


@rule("CS043", "request-without-timeout", Dimension.RELIABILITY,
      "A `requests` call (`requests.get(url)`, `requests.post(…)`, …) without a `timeout=`.",
      rationale=("`requests` waits forever by default: one unresponsive server hangs the caller (a worker, a "
                 "cron job, a request handler) indefinitely. Bandit B113 and ruff S113 flag the same call."))
def request_without_timeout(ctx: RuleContext, spec: RuleSpec):
    if placeholders.skips_file(ctx.filename):
        return  # tests talk to local servers they control
    modules, functions = _requests_aliases(ctx.tree)
    if not modules and not functions:
        return
    for node in ast.walk(ctx.tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        direct = isinstance(func, ast.Name) and func.id in functions
        qualified = (isinstance(func, ast.Attribute) and func.attr in _HTTP_METHODS
                     and isinstance(func.value, ast.Name) and func.value.id in modules)
        if not (direct or qualified):
            continue
        if any(k.arg == "timeout" or k.arg is None for k in node.keywords):
            continue  # set, or possibly passed through **kwargs
        yield ctx.finding(
            spec, node, severity=Severity.MEDIUM,
            message=f"`{ast.unparse(node.func)}(…)` has no timeout: it waits forever if the server never answers.",
            suggestion=("Pass a timeout in seconds, e.g. `timeout=10` (or `timeout=(3.05, 27)` for connect and "
                        "read), and handle `requests.Timeout`."),
            confidence=0.85)


# --------------------------------------------------------------------------------------------- CS064

def full_line_comments(source: str) -> list[tuple[int, str]]:
    """``(line, text)`` of every comment that is alone on its line."""
    out: list[tuple[int, str]] = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, SyntaxError, IndentationError):
        return out
    lines = source.splitlines()
    for tok in tokens:
        if tok.type == tokenize.COMMENT and not lines[tok.start[0] - 1][: tok.start[1]].strip():
            out.append((tok.start[0], tok.string))
    return out


@rule("CS064", "elided-code", Dimension.RELIABILITY,
      "A comment standing in for code that was left out: `# ... existing code ...`, `// ... rest of the "
      "implementation`, `/* other methods ... */`, `# code omitted for brevity`.",
      rationale=("Code generators abbreviate what they do not rewrite, and the abbreviation is easy to paste back "
                 "as if it were the file. What the comment stands for is simply missing: the function falls "
                 "through, the class lacks its methods, and nothing fails until that path runs."))
def elided_code(ctx: RuleContext, spec: RuleSpec):
    if placeholders.skips_file(ctx.filename):
        return
    for line, raw in full_line_comments(ctx.source):
        phrase = aislop.elision_phrase(raw)
        if phrase is None:
            continue
        info = _innermost_function(ctx, line)
        yield ctx.finding_at_line(spec, line, severity=Severity.MEDIUM, message=aislop.elision_message(phrase),
                                  suggestion=aislop.ELISION_SUGGESTIONS["python"], confidence=0.85,
                                  symbol=info.qualified_name if info else None)


# --------------------------------------------------------------------------------------------- CS065

def _docstrings(tree: ast.Module) -> set[int]:
    """ids of string constants that are statements on their own (docstrings and bare string comments)."""
    return {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}


@rule("CS065", "placeholder-credential", Dimension.RELIABILITY,
      "A string that holds the place of a secret: `\"your_api_key_here\"`, `\"YOUR-SECRET-KEY\"`, "
      "`\"<your token>\"`, `\"sk-xxxx\"`.",
      rationale=("The program cannot authenticate with a placeholder, so it fails at the first real call, often "
                 "far from this line. And it invites the fix that does the most harm: pasting the real secret "
                 "into the source, where it ends up in version control."))
def placeholder_credential(ctx: RuleContext, spec: RuleSpec):
    if placeholders.skips_file(ctx.filename):
        return
    skip = _docstrings(ctx.tree)
    for node in ast.walk(ctx.tree):
        targets: list[ast.AST] = []
        if isinstance(node, ast.Assign):
            targets, values = node.targets, [node.value]
        elif isinstance(node, ast.AnnAssign | ast.AugAssign):
            targets, values = [node.target], [node.value]
        elif isinstance(node, ast.keyword) and node.arg:
            values = [node.value] if aislop.SHOWN_AS_HINT.search(node.arg) else []
        elif isinstance(node, ast.Dict):
            values = [v for k, v in zip(node.keys, node.values, strict=True)
                      if isinstance(k, ast.Constant) and isinstance(k.value, str)
                      and aislop.SHOWN_AS_HINT.search(k.value)]
        elif isinstance(node, ast.Call):
            values = node.args if aislop.SHOWN_AS_HINT.search(ast.unparse(node.func)) else []
        else:
            continue
        if isinstance(node, ast.Assign | ast.AnnAssign | ast.AugAssign) and not any(
                aislop.SHOWN_AS_HINT.search(ast.unparse(t)) for t in targets):
            continue
        skip |= {id(c) for v in values if v is not None for c in ast.walk(v)}
    for node in ast.walk(ctx.tree):
        if (isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip
                and aislop.placeholder_credential(node.value)):
            yield ctx.finding(spec, node, severity=Severity.MEDIUM,
                              message=aislop.credential_message(node.value.strip()),
                              suggestion=aislop.CREDENTIAL_SUGGESTIONS["python"], confidence=0.85)


# --------------------------------------------------------------------------------------------- CS066

def _plain_reference(node: ast.expr) -> bool:
    """A name or attribute chain (`items`, `self.items`): reading it twice gives the same object."""
    while isinstance(node, ast.Attribute):
        node = node.value
    return isinstance(node, ast.Name)


def _length_guarded(test: ast.expr) -> ast.expr | None:
    """The collection in `len(xs) > 0`, `len(xs) != 0`, `len(xs) >= 1`, `0 < len(xs)` or `len(xs)`."""
    def length_of(node: ast.expr) -> ast.expr | None:
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len"
                and len(node.args) == 1 and not node.keywords and _plain_reference(node.args[0])):
            return node.args[0]
        return None

    if (inner := length_of(test)) is not None:
        return inner
    if not isinstance(test, ast.Compare) or len(test.ops) != 1:
        return None
    left, op, right = test.left, test.ops[0], test.comparators[0]

    def const(node: ast.expr, value: int) -> bool:
        return isinstance(node, ast.Constant) and type(node.value) is int and node.value == value

    if (inner := length_of(left)) is not None and (
            (isinstance(op, ast.Gt | ast.NotEq) and const(right, 0)) or (isinstance(op, ast.GtE) and const(right, 1))):
        return inner
    if (inner := length_of(right)) is not None and (
            (isinstance(op, ast.Lt | ast.NotEq) and const(left, 0)) or (isinstance(op, ast.LtE) and const(left, 1))):
        return inner
    return None


@rule("CS066", "redundant-length-guard", Dimension.SIMPLICITY,
      "`if len(xs) > 0:` (or `if (xs.length > 0)`) whose only statement is a loop over `xs`: the loop already "
      "does nothing when `xs` is empty.",
      rationale=("A loop over an empty collection runs zero times. Testing the length first adds a branch and an "
                 "indentation level, and suggests the empty case needs care when it does not. (`len()` and "
                 "`.length` fail on `None` just as the loop does, so the guard does not protect against that "
                 "either.)"))
def redundant_length_guard(ctx: RuleContext, spec: RuleSpec):
    for node in ast.walk(ctx.tree):
        if not isinstance(node, ast.If) or node.orelse or len(node.body) != 1:
            continue
        loop = node.body[0]
        if not isinstance(loop, ast.For | ast.AsyncFor) or loop.orelse:
            continue
        guarded = _length_guarded(node.test)
        if guarded is None or ast.dump(guarded) != ast.dump(loop.iter):
            continue
        name = ast.unparse(guarded)
        yield ctx.finding(spec, node, severity=Severity.LOW,
                          message=f"`if {ast.unparse(node.test)}:` only guards a loop over `{name}`, which runs "
                                  "zero times when it is empty anyway.",
                          suggestion=f"Remove the `if` and dedent the loop: `for … in {name}:`.",
                          confidence=0.9, evidence=ctx.snippet(node, 2))
