"""Automatic fixes for the findings whose repair is mechanical and safe (``codeslop analyze --fix``).

A fix is only offered when the engine can see everything the repair depends on: a `scanf` width is only
added when the destination's size is declared in the file, a `strlen` is only hoisted when the loop provably
leaves the string's length alone, an import is only removed when nothing in the file uses it. Everything else
keeps its written suggestion and is left to the reader.

:func:`fix_source` plans the fixes, applies them, and re-analyses the result: a fix set that breaks the parse
is thrown away, and each fix records whether its finding is gone afterwards. Nothing here writes files; the
interfaces decide that (the CLI asks first).
"""

from __future__ import annotations

import ast
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from .config import EngineConfig
from .models import AnalysisReport, Finding

#: Rules that have an automatic fix for at least some of their findings.
FIXABLE_RULES = {
    "python": ("CS013", "CS035", "CS040", "CS041"),
    "c": ("CS025", "CS028", "CS029", "CS033", "CS039", "CS046", "CS050", "CS051", "CS052", "CS053", "CS056"),
    "cpp": ("CS028", "CS029", "CS033", "CS038", "CS039", "CS046", "CS050", "CS051", "CS052", "CS053"),
}


@dataclass(frozen=True)
class Edit:
    start: int  # character offsets into the source
    end: int
    text: str


@dataclass(frozen=True)
class Fix:
    rule_id: str
    line: int
    title: str  # what the fix does, in one line
    edits: tuple[Edit, ...]
    note: str | None = None  # a behaviour difference the reader should know about
    resolved: bool | None = None  # after re-analysis: is the finding gone? None until checked
    support: bool = False  # a change another fix needs (an #include), not the fix of a finding

    def to_dict(self, source: str) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "line": self.line,
            "title": self.title,
            "note": self.note,
            "resolved": self.resolved,
            "support": self.support,
            "edits": [{"start": _position(source, e.start), "end": _position(source, e.end), "text": e.text}
                      for e in self.edits],
        }


@dataclass
class FixResult:
    original: str
    fixed: str
    applied: list[Fix] = field(default_factory=list)
    skipped: list[Fix] = field(default_factory=list)  # overlapped another fix
    before: AnalysisReport | None = None
    after: AnalysisReport | None = None
    rejected: str | None = None  # why nothing was applied, when the fixed code did not parse
    proofs: list[Any] | None = None  # measurements of original vs fixed, when an interface ran them (--prove)

    @property
    def changed(self) -> bool:
        return self.fixed != self.original

    def to_dict(self) -> dict[str, Any]:
        return {
            "applied": [f.to_dict(self.original) for f in self.applied],
            "rejected": self.rejected,
            "score_before": self.before.score.overall if self.before and self.before.score else None,
            "score_after": self.after.score.overall if self.after and self.after.score else None,
        }


def _position(source: str, offset: int) -> dict[str, int]:
    """1-based line and 1-based column (in characters) of a character offset."""
    line = source.count("\n", 0, offset) + 1
    return {"line": line, "column": offset - (source.rfind("\n", 0, offset) + 1) + 1}


# ── Applying ────────────────────────────────────────────────────────────────────────────────────────────────


def apply_fixes(source: str, fixes: list[Fix]) -> tuple[str, list[Fix], list[Fix]]:
    """Apply every fix whose edits do not overlap an earlier fix's. Returns (text, applied, skipped)."""
    taken: list[tuple[int, int]] = []
    applied, skipped = [], []
    for fix in fixes:
        spans = [(e.start, e.end) for e in fix.edits]
        if any((a < d and c < b) or (a == b == c == d) for a, b in spans for c, d in taken):
            skipped.append(fix)
            continue
        taken += spans
        applied.append(fix)
    edits = sorted((e for f in applied for e in f.edits), key=lambda e: (e.start, e.end), reverse=True)
    out = source
    for e in edits:
        out = out[: e.start] + e.text + out[e.end:]
    return out, applied, skipped


def fix_source(source: str, *, filename: str | None = None, language: str | None = None,
               config: EngineConfig | None = None, report: AnalysisReport | None = None) -> FixResult:
    """Plan, apply and verify the automatic fixes for one file."""
    from .analyzer import analyze

    before = report or analyze(source, filename=filename, language=language, config=config)
    result = FixResult(original=source, fixed=source, before=before)
    fixes = plan_fixes(source, before, config=config)
    if not fixes:
        return result
    fixed, applied, skipped = apply_fixes(source, fixes)
    after = analyze(fixed, filename=filename, language=before.language, config=config)
    if not after.parsed:
        why = after.syntax_error.message if after.syntax_error else "syntax error"
        result.rejected = f"the fixed code no longer parses ({why}); nothing was changed"
        return result
    remaining: dict[str, int] = {}
    for f in after.findings:
        remaining[f.rule_id] = remaining.get(f.rule_id, 0) + 1
    fixed_count: dict[str, int] = {}
    for fix in applied:
        if not fix.support:
            fixed_count[fix.rule_id] = fixed_count.get(fix.rule_id, 0) + 1
    had: dict[str, int] = {}
    for f in before.findings:
        had[f.rule_id] = had.get(f.rule_id, 0) + 1
    checked = []
    for fix in applied:
        if fix.support:
            checked.append(fix)
            continue
        gone = had.get(fix.rule_id, 0) - remaining.get(fix.rule_id, 0)
        checked.append(_with(fix, resolved=gone >= fixed_count[fix.rule_id]))
    result.fixed, result.applied, result.skipped, result.after = fixed, checked, skipped, after
    return result


def _with(fix: Fix, **changes: Any) -> Fix:
    return Fix(**{**fix.__dict__, **changes})


# ── Planning ────────────────────────────────────────────────────────────────────────────────────────────────


def plan_fixes(source: str, report: AnalysisReport, config: EngineConfig | None = None) -> list[Fix]:
    """The fixes the engine can make for ``report``'s findings, in source order."""
    if not report.parsed or not report.findings:
        return []
    if report.language == "python":
        planner: _Planner = _PythonPlanner(source)
    elif report.language in {"c", "cpp"}:
        planner = _CPlanner(source, report.language, config or EngineConfig(), report.filename)
    else:
        return []
    fixes: list[Fix] = []
    for finding in report.findings:
        try:
            fix = planner.fix(finding)
        except (ValueError, IndexError, AttributeError):  # a node shape the planner did not expect: no fix
            fix = None
        if fix is not None and fix.edits:
            fixes.append(fix)
    fixes += planner.extra_edits(fixes)
    return sorted(fixes, key=lambda f: (f.line, f.rule_id))


class _Planner:
    def __init__(self, source: str) -> None:
        self.source = source
        self.data = source.encode("utf-8")
        self._line_starts = [0] + [m.end() for m in re.finditer(b"\n", self.data)]

    def char(self, byte: int) -> int:
        return len(self.data[:byte].decode("utf-8", errors="ignore"))

    def offset(self, line: int, column0: int) -> int:
        """Character offset of a 1-based line and a 0-based byte column."""
        return self.char(self._line_starts[line - 1] + column0)

    def line_span(self, line: int) -> tuple[int, int]:
        """Character span of a whole line, newline included."""
        start = self._line_starts[line - 1]
        end = self._line_starts[line] if line < len(self._line_starts) else len(self.data)
        return self.char(start), self.char(end)

    def indent_of(self, line: int) -> str:
        raw = self.source.splitlines()[line - 1]
        return raw[: len(raw) - len(raw.lstrip())]

    def fix(self, finding: Finding) -> Fix | None:
        method: Callable[[Finding], Fix | None] | None = getattr(self, f"fix_{finding.rule_id}", None)
        return method(finding) if method else None

    def extra_edits(self, fixes: list[Fix]) -> list[Fix]:
        return []


# ── Python ──────────────────────────────────────────────────────────────────────────────────────────────────


class _PythonPlanner(_Planner):
    def __init__(self, source: str) -> None:
        super().__init__(source)
        self.tree = ast.parse(source)
        self.parents = {id(child): node for node in ast.walk(self.tree) for child in ast.iter_child_nodes(node)}

    def node_at(self, finding: Finding, kind: type | tuple[type, ...]) -> Any:
        loc = finding.location
        for node in ast.walk(self.tree):
            if isinstance(node, kind) and getattr(node, "lineno", None) == loc.line \
                    and getattr(node, "col_offset", None) == loc.column - 1:
                return node
        return None

    def span(self, node: ast.AST) -> tuple[int, int]:
        return (self.offset(node.lineno, node.col_offset), self.offset(node.end_lineno, node.end_col_offset))

    def segment(self, node: ast.AST) -> str:
        start, end = self.span(node)
        return self.source[start:end]

    def fix_CS013(self, finding: Finding) -> Fix | None:  # bare except
        node = self.node_at(finding, ast.ExceptHandler)
        if node is None:
            return None
        start = self.offset(node.lineno, node.col_offset)
        if not re.match(r"except\s*:", self.source[start:]) or _reraises(node):
            return None  # `except: ...; raise` cleans up and re-raises everything, deliberately
        return Fix("CS013", finding.location.line, "`except:` → `except Exception:`",
                   (Edit(start + len("except"), start + len("except"), " Exception"),),
                   note="Ctrl+C (KeyboardInterrupt) and sys.exit() are no longer swallowed, which is the point.")

    def fix_CS035(self, finding: Finding) -> Fix | None:  # sorted(xs)[0] -> min(xs)
        node = self.node_at(finding, ast.Subscript)
        if node is None or not isinstance(node.value, ast.Call):
            return None
        call = node.value
        position = node.slice.value if isinstance(node.slice, ast.Constant) else (
            -node.slice.operand.value if isinstance(node.slice, ast.UnaryOp) else None)
        keywords = {k.arg: k.value for k in call.keywords}
        reverse = keywords.get("reverse")
        descending = bool(reverse is not None and isinstance(reverse, ast.Constant) and reverse.value)
        wanted = "min" if (position == 0) != descending else "max"
        if position == -1 and "key" in keywords:
            return None  # ties: max() returns the first, sorted(...)[-1] the last. Not the same element.
        key = f", key={self.segment(keywords['key'])}" if "key" in keywords else ""
        start, end = self.span(node)
        replacement = f"{wanted}({self.segment(call.args[0])}{key})"
        return Fix("CS035", finding.location.line, f"`{self.source[start:end]}` → `{replacement}`",
                   (Edit(start, end, replacement),),
                   note="On an empty sequence it now raises ValueError instead of IndexError.")

    def fix_CS041(self, finding: Finding) -> Fix | None:  # int(len(x)) -> len(x)
        node = self.node_at(finding, ast.Call)
        if node is None or len(node.args) != 1 or not isinstance(node.func, ast.Name):
            return None
        outer, inner = node.func.id, node.args[0]
        inner_name = inner.func.id if isinstance(inner, ast.Call) and isinstance(inner.func, ast.Name) else None
        if outer in {"sorted", "set", "list", "tuple", "frozenset"} and inner_name in {"list", "tuple"}:
            replacement = f"{outer}({self.segment(inner.args[0])})"
        else:
            replacement = self.segment(inner)
            loose = (ast.Compare, ast.UnaryOp, ast.BoolOp, ast.BinOp, ast.IfExp, ast.Lambda, ast.NamedExpr)
            if isinstance(inner, loose) and isinstance(self.parents.get(id(node)), (*loose, ast.Subscript,
                                                                                    ast.Attribute, ast.Starred)):
                replacement = f"({replacement})"  # keep the grouping the call's parentheses gave
        start, end = self.span(node)
        return Fix("CS041", finding.location.line, f"`{self.source[start:end]}` → `{replacement}`",
                   (Edit(start, end, replacement),))

    def fix_CS040(self, finding: Finding) -> Fix | None:  # unused import
        node = self.node_at(finding, (ast.Import, ast.ImportFrom))
        if node is None or node.lineno != node.end_lineno:
            return None
        unused = set(re.findall(r"`([^`]+)`", finding.message.split(" imported")[0]))
        kept = [a for a in node.names if (a.asname or a.name) not in unused]
        start, end = self.span(node)
        line_start, line_end = self.line_span(node.lineno)
        after = self.source[end:line_end].strip()
        alone = self.source[line_start:start].strip() == "" and (after in {"", ";"} or after.startswith("#"))
        if not kept:
            if not alone:
                return None
            return Fix("CS040", finding.location.line, f"delete `{self.source[start:end]}`",
                       (Edit(line_start, line_end, ""),))
        names = ", ".join(f"{a.name} as {a.asname}" if a.asname else a.name for a in kept)
        head = ("import " if isinstance(node, ast.Import)
                else f"from {'.' * node.level}{node.module or ''} import ")
        replacement = head + names
        return Fix("CS040", finding.location.line, f"`{self.source[start:end]}` → `{replacement}`",
                   (Edit(start, end, replacement),))


def _reraises(handler: ast.ExceptHandler) -> bool:
    """The handler contains a bare `raise` outside nested functions and classes."""
    todo: list[ast.AST] = list(handler.body)
    while todo:
        node = todo.pop()
        if isinstance(node, ast.Raise) and node.exc is None:
            return True
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef | ast.Lambda):
            todo.extend(ast.iter_child_nodes(node))
    return False


# ── C and C++ ───────────────────────────────────────────────────────────────────────────────────────────────


class _CPlanner(_Planner):
    def __init__(self, source: str, language: str, config: EngineConfig, filename: str | None) -> None:
        super().__init__(source)
        from .cfamily import buffers
        from .cfamily import metrics as c_metrics
        from .cfamily.parser import parse_c
        from .treesitter.context import TreeRuleContext

        tree, _ = parse_c(source, language, filename)
        self.language = language
        self.ctx = TreeRuleContext(tree=tree, source=source, config=config, language=language, filename=filename,
                                   functions=list(c_metrics.DIALECT.iter_functions(tree.root_node)))
        self.buffers = buffers
        self.defines = buffers.numeric_defines(tree.root_node)
        self.needs_header: set[str] = set()
        self.new_names: dict[int, set[str]] = {}  # function id -> names this planner already declared there

    # helpers ------------------------------------------------------------------------------------------------

    def nodes(self) -> Iterator[Any]:
        from .cfamily import syntax

        return syntax.walk(self.ctx.root)

    def node_at(self, finding: Finding, *types: str) -> Any:
        loc = finding.location
        for node in self.nodes():
            if node.type in types and node.start_point == (loc.line - 1, loc.column - 1) and (
                    loc.end_line is None or node.end_point == (loc.end_line - 1, (loc.end_column or 1) - 1)):
                return node
        return None

    def span(self, node: Any) -> tuple[int, int]:
        return self.char(node.start_byte), self.char(node.end_byte)

    def text(self, node: Any) -> str:
        start, end = self.span(node)
        return self.source[start:end]

    def size_of(self, name: str, at: Any) -> int | None:
        """The declared element count of array `name` at `at`, when the file states it."""
        size = self.buffers.array_size(self.ctx, name, at, self.defines)
        if size is not None:
            return size.value
        via = self.buffers.caller_size(self.ctx, name, at, self.defines)  # a parameter: what every caller passes
        return via.value if via is not None else None

    def is_array(self, name: str, at: Any) -> bool:
        size = self.buffers.array_size(self.ctx, name, at, self.defines)
        return size is not None and size.value is not None

    def args(self, call: Any) -> list[Any]:
        from .cfamily import syntax

        return syntax.arguments(call)

    def call_name(self, call: Any) -> str | None:
        from .cfamily import syntax

        name = syntax.call_name(call)
        return name.removeprefix("std::").removeprefix("::") if name else None

    def is_statement(self, call: Any) -> bool:
        return call.parent is not None and call.parent.type == "expression_statement"

    def _scanf_widths(self, call: Any, name: str, *, add_missing: bool) -> list[Edit]:
        """Edits to the format literal giving each `%s` / `%[` the width its buffer allows: missing widths
        (CS028) when ``add_missing``, otherwise widths that are too large (CS029)."""
        args = self.args(call)
        index = self.buffers.SCANF_FORMAT_ARG.get(name)
        if index is None or len(args) <= index or args[index].type != "string_literal":
            return []
        literal = args[index]
        raw = self.text(literal)
        if not raw.startswith('"') or "\\" in raw:  # escapes would shift the offsets below
            return []
        start, _ = self.span(literal)
        edits = []
        position = index + 1
        for match in self.buffers.CONVERSION.finditer(raw[1:-1]):
            suppressed, width, conversion = match.groups()
            if conversion is None or suppressed:
                continue
            dest = args[position] if position < len(args) else None
            position += 1
            plain = match.group(0) in {"%s", f"%{width}s"} or (conversion.startswith("[") and match.group(0) in {
                f"%{conversion}", f"%{width}{conversion}"})
            if not plain or dest is None or dest.type != "identifier":
                continue
            size = self.size_of(self.text(dest), call)
            if size is None or size < 2:
                continue
            at = start + 1 + match.start() + 1  # just after the '%'
            if width is None and add_missing:
                edits.append(Edit(at, at, str(size - 1)))
            elif width is not None and not add_missing and int(width) > size - 1:
                edits.append(Edit(at, at + len(width), str(size - 1)))
        return edits

    # rules --------------------------------------------------------------------------------------------------

    def fix_CS028(self, finding: Finding) -> Fix | None:
        call = self.node_at(finding, "call_expression")
        if call is None:
            return None
        name = self.call_name(call)
        args = self.args(call)
        line = finding.location.line
        if name in self.buffers.SCANF_FORMAT_ARG:
            edits = self._scanf_widths(call, name, add_missing=True)
            if not edits:
                return None
            widths = ", ".join(f"%{e.text}" for e in edits)
            return Fix("CS028", line, f"give `{name}` a width that fits the buffer ({widths})", tuple(edits),
                       note="A longer word is now cut at the buffer size instead of overflowing it; the rest "
                            "stays in the input for the next read.")
        if not args or args[0].type != "identifier":
            return None
        dest = self.text(args[0])
        if not self.is_array(dest, call):
            return None  # `sizeof dest` below must be the array's size, not a pointer's
        start, end = self.span(call)
        if name == "gets" and len(args) == 1 and self.is_statement(call):
            statement = call.parent
            s_start, s_end = self.span(statement)
            indent = self.indent_of(line)
            self.needs_header.add("string")
            replacement = (f"fgets({dest}, sizeof {dest}, stdin);\n{indent}"
                           f"{dest}[strcspn({dest}, \"\\n\")] = '\\0';")
            return Fix("CS028", line, f"`gets({dest})` → `fgets({dest}, sizeof {dest}, stdin)` + strip the newline",
                       (Edit(s_start, s_end, replacement),),
                       note="A line longer than the buffer is now cut instead of overflowing it.")
        if name in {"sprintf", "vsprintf"} and len(args) >= 2:
            callee = call.child_by_field_name("function")
            c_start, c_end = self.span(callee)
            a_end = self.span(args[0])[1]
            bounded = "snprintf" if name == "sprintf" else "vsnprintf"
            spelled = self.text(callee).replace(name, bounded)
            return Fix("CS028", line, f"`{name}({dest}, …)` → `{bounded}({dest}, sizeof {dest}, …)`",
                       (Edit(c_start, c_end, spelled), Edit(a_end, a_end, f", sizeof {dest}")),
                       note="Output longer than the buffer is now cut instead of overflowing it.")
        if name in {"strcpy", "strcat"} and len(args) == 2 and self.is_statement(call):
            src = self.text(args[1])
            if name == "strcpy":
                replacement = f'snprintf({dest}, sizeof {dest}, "%s", {src})'
                self.needs_header.add("stdio")
            else:
                replacement = f"strncat({dest}, {src}, sizeof {dest} - strlen({dest}) - 1)"
            return Fix("CS028", line, f"`{self.text(call)}` → `{replacement}`", (Edit(start, end, replacement),),
                       note="A source longer than the buffer is now cut instead of overflowing it.")
        return None

    def fix_CS029(self, finding: Finding) -> Fix | None:
        call = self.node_at(finding, "call_expression")
        if call is None or "pointer" in finding.message:
            return None
        name = self.call_name(call)
        if name in self.buffers.SCANF_FORMAT_ARG:
            edits = self._scanf_widths(call, name, add_missing=False)
            if not edits:
                return None
            return Fix("CS029", finding.location.line,
                       f"shrink the `{name}` width to fit the buffer ({', '.join('%' + e.text for e in edits)})",
                       tuple(edits))
        if name in self.buffers.SIZED_CALLS:
            buf_index, size_index = self.buffers.SIZED_CALLS[name]
            args = self.args(call)
            if args[buf_index].type != "identifier":
                return None
            buf = self.text(args[buf_index])
            start, end = self.span(args[size_index])
            if self.is_array(buf, call):
                size = f"sizeof {buf}"
            else:  # a pointer parameter: the smallest buffer its callers pass
                limit = self.size_of(buf, call)
                if limit is None:
                    return None
                size = str(limit)
            return Fix("CS029", finding.location.line, f"`{self.text(args[size_index])}` → `{size}`",
                       (Edit(start, end, size),))
        return None

    def fix_CS039(self, finding: Finding) -> Fix | None:  # if (p) free(p);
        node = self.node_at(finding, "if_statement")
        if node is None:
            return None
        consequence = node.child_by_field_name("consequence")
        if consequence is None or any(n.type == "comment" for n in self.ctx_walk(node)):
            return None
        stmts = ([c for c in consequence.named_children] if consequence.type == "compound_statement"
                 else [consequence])
        indent = self.indent_of(finding.location.line)
        body = f"\n{indent}".join(" ".join(self.text(s).split()) for s in stmts)
        start, end = self.span(node)
        return Fix("CS039", finding.location.line, f"drop the NULL test: `{body}`", (Edit(start, end, body),))

    def ctx_walk(self, node: Any) -> Iterator[Any]:
        from .cfamily import syntax

        return syntax.walk(node)

    def fix_CS038(self, finding: Finding) -> Fix | None:  # std::endl in a loop
        node = self.node_at(finding, "qualified_identifier", "identifier")
        if node is None:
            return None
        loop = node.parent
        while loop is not None and loop.type not in {"for_statement", "for_range_loop", "while_statement",
                                                     "do_statement"}:
            loop = loop.parent
        if loop is None:
            return None
        edits = []
        for n in self.ctx_walk(loop):
            spelled = self.text(n).replace(" ", "")
            if (n.type == "qualified_identifier" and spelled == "std::endl") or (
                    n.type == "identifier" and spelled == "endl"
                    and (n.parent is None or n.parent.type != "qualified_identifier")):
                start, end = self.span(n)
                edits.append(Edit(start, end, "'\\n'"))
        return Fix("CS038", finding.location.line, "`std::endl` → `'\\n'` inside the loop", tuple(edits),
                   note="Lines are no longer flushed one by one; the stream still flushes when the program ends "
                        "or reads input from std::cin.")

    def fix_CS025(self, finding: Finding) -> Fix | None:  # unused #include
        node = self.node_at(finding, "preproc_include")
        if node is None:
            return None
        start, end = self.line_span(finding.location.line)
        return Fix("CS025", finding.location.line, f"remove `{self.text(node).strip()}`", (Edit(start, end, ""),))

    def fix_CS033(self, finding: Finding) -> Fix | None:  # strlen in a loop condition
        from .cfamily import corpus

        call = self.node_at(finding, "call_expression")
        if call is None or self.call_name(call) != "strlen":
            return None
        args = self.args(call)
        if len(args) != 1 or args[0].type != "identifier":
            return None
        key = self.text(args[0])
        loop = call.parent
        while loop is not None and loop.type not in {"for_statement", "while_statement", "do_statement"}:
            loop = loop.parent
        if loop is None or loop.parent is None or loop.parent.type != "compound_statement":
            return None
        effect = corpus._loop_effect(loop, key)
        if effect is None or (effect == "writes" and not self._writes_keep_length(loop)):
            return None
        func = self.buffers.enclosing_function(loop)
        scope = func or self.ctx.root
        used = {self.text(n) for n in self.ctx_walk(scope) if n.type == "identifier"}
        used |= self.new_names.setdefault(scope.id, set())
        name = next((n for n in ("len", f"{key}_len", "length", f"{key}_length") if n not in used), None)
        if name is None:
            return None
        indent = self.indent_of(loop.start_point[0] + 1)
        loop_start = self.char(loop.start_byte)
        line_start = self.line_span(loop.start_point[0] + 1)[0]
        if self.source[line_start:loop_start].strip():
            return None  # something else shares the loop's line (a label, a brace): leave it
        self.new_names[scope.id].add(name)
        self.needs_header.add("string")  # size_t and strlen
        start, end = self.span(call)
        return Fix("CS033", finding.location.line, f"compute `{self.text(call)}` once, before the loop",
                   (Edit(loop_start, loop_start, f"size_t {name} = {self.text(call)};\n{indent}"),
                    Edit(start, end, name)))

    def _writes_keep_length(self, loop: Any) -> bool:
        """Every store in the loop writes a value that cannot be '\\0': a non-zero literal or
        `toupper` / `tolower` of a character that is itself not '\\0'."""
        for n in self.ctx_walk(loop):
            if n.type != "assignment_expression":
                continue
            left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
            if left is None or left.type not in {"subscript_expression", "pointer_expression"}:
                continue
            op = n.child_by_field_name("operator")
            if op is None or self.text(op) != "=" or right is None:
                return False
            value = self.text(right).strip()
            if right.type == "char_literal" and value not in {"'\\0'", "'\\x00'", "'\\000'"}:
                continue
            if right.type == "number_literal" and value not in {"0", "0x0", "00"}:
                continue
            if right.type == "call_expression" and self.call_name(right) in {"toupper", "tolower"}:
                inner = self.args(right)
                if len(inner) == 1 and self.text(inner[0]).replace(" ", "") == self.text(left).replace(" ", ""):
                    continue  # toupper(s[i]) stored back into s[i]: s[i] is not '\0' inside the string
            return False
        return True

    # lab rules (CS046–CS056) -----------------------------------------------------------------------------

    def fix_CS046(self, finding: Finding) -> Fix | None:  # scanf / printf argument and format mismatches
        arg = self.node_at(finding, "identifier", "pointer_expression", "subscript_expression")
        if arg is None:
            return None
        line, message = finding.location.line, finding.message
        start, end = self.span(arg)
        if "instead of its address" in message:
            return Fix("CS046", line, f"`{self.text(arg)}` → `&{self.text(arg)}`", (Edit(start, start, "&"),))
        if arg.type == "pointer_expression" and ("already an array" in message or "is given the address" in message):
            inner = arg.child_by_field_name("argument")
            if inner is None:
                return None
            return Fix("CS046", line, f"`{self.text(arg)}` → `{self.text(inner)}`",
                       (Edit(start, end, self.text(inner)),))
        wanted = re.match(r"`%(l?)([fFeEgGaA])` reads a `(float|double)`, but", message)
        if wanted is None:
            return None
        return self._scanf_length_fix(arg, line, add_l=wanted.group(1) == "")

    def _scanf_length_fix(self, arg: Any, line: int, *, add_l: bool) -> Fix | None:
        """`%f` → `%lf` (a double read as float) or `%lf` → `%f` (a float read as double) for one argument."""
        from .cfamily import lab

        call = arg.parent.parent if arg.parent is not None else None
        name = self.call_name(call) if call is not None else None
        index = self.buffers.SCANF_FORMAT_ARG.get(name or "")
        args = self.args(call) if call is not None else []
        if index is None or len(args) <= index or arg not in args:
            return None
        literal = args[index]
        raw = self.text(literal)
        if not raw.startswith('"') or "\\" in raw:
            return None
        position = index + 1
        for match, length, conversion in lab._scanf_conversions(raw[1:-1]):
            if position == args.index(arg):
                at = self.span(literal)[0] + 1 + match.end() - 1  # just before the conversion letter
                if add_l and length is None:
                    return Fix("CS046", line, f"`%{conversion}` → `%l{conversion}` for a `double`",
                               (Edit(at, at, "l"),))
                if not add_l and length == "l":
                    return Fix("CS046", line, f"`%l{conversion}` → `%{conversion}` for a `float`",
                               (Edit(at - 1, at, ""),))
                return None
            position += 1
        return None

    def fix_CS050(self, finding: Finding) -> Fix | None:  # s == "yes"
        node = self.node_at(finding, "binary_expression")
        if node is None:
            return None
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        op = self.buffers.operator_of(node)
        if left is None or right is None or op not in {"==", "!="}:
            return None
        replacement = f"strcmp({self.text(left)}, {self.text(right)}) {op} 0"
        self.needs_header.add("string")
        start, end = self.span(node)
        return Fix("CS050", finding.location.line, f"`{self.text(node)}` → `{replacement}`",
                   (Edit(start, end, replacement),))

    def fix_CS051(self, finding: Finding) -> Fix | None:  # if (x = 5)
        node = self.node_at(finding, "assignment_expression")
        op = node.child_by_field_name("operator") if node is not None else None
        if op is None or self.text(op) != "=":
            return None
        start, end = self.span(op)
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        return Fix("CS051", finding.location.line,
                   f"`{self.text(node)}` → `{self.text(left)} == {self.text(right)}`", (Edit(start, end, "=="),))

    def fix_CS052(self, finding: Finding) -> Fix | None:  # double avg = sum / n;
        node = self.node_at(finding, "binary_expression")
        left = node.child_by_field_name("left") if node is not None else None
        if left is None:
            return None
        start, _ = self.span(left)
        return Fix("CS052", finding.location.line, f"`{self.text(node)}` → `(double){self.text(node)}`",
                   (Edit(start, start, "(double)"),),
                   note="The result now keeps its fraction; if whole-number division was intended, keep the "
                        "original and say so in a comment.")

    def fix_CS053(self, finding: Finding) -> Fix | None:  # for (...); { ... }
        node = self.node_at(finding, "expression_statement")
        statement = node.parent if node is not None else None
        if statement is None or node.named_children:
            return None
        following = statement.next_named_sibling
        while following is not None and following.type == "comment":
            following = following.next_named_sibling
        if following is None or following.type != "compound_statement":
            return None  # `if (c); x();`: which statement was meant to be inside is a guess
        start, end = self.span(node)
        return Fix("CS053", finding.location.line, "remove the stray `;` so the block becomes the body",
                   (Edit(start, end, ""),))

    def fix_CS056(self, finding: Finding) -> Fix | None:  # void main
        node = self.node_at(finding, "primitive_type")
        func = node.parent if node is not None else None
        if func is None or func.type != "function_definition":
            return None
        if any(n.type == "return_statement" and not n.named_children for n in self.ctx_walk(func)):
            return None  # `return;` is not allowed in an `int` function
        start, end = self.span(node)
        return Fix("CS056", finding.location.line, "`void main` → `int main`", (Edit(start, end, "int"),),
                   note="Without a `return`, `main` returns 0 (success) since C99.")

    def extra_edits(self, fixes: list[Fix]) -> list[Fix]:
        """Add the header a fix relies on, and never remove one that a fix needs."""
        wanted = {"string": ("string.h", "cstring"), "stdio": ("stdio.h", "cstdio")}
        extra = []
        includes = [n for n in self.ctx.root.named_children if n.type == "preproc_include"]
        present = {self.text(n.child_by_field_name("path")).strip("<>\" ") for n in includes
                   if n.child_by_field_name("path") is not None}
        for need in sorted(self.needs_header):
            c_name, cpp_name = wanted[need]
            removed = [f for f in fixes if f.rule_id == "CS025" and c_name in f.title]
            for f in removed:
                fixes.remove(f)
            if c_name in present or cpp_name in present:
                continue
            header = c_name if self.language == "c" else cpp_name
            at = self.line_span(includes[-1].start_point[0] + 1)[1] if includes else 0
            extra.append(Fix("CS028", (includes[-1].start_point[0] + 2) if includes else 1,
                             f"add `#include <{header}>` (needed by the fix)",
                             (Edit(at, at, f"#include <{header}>\n"),), support=True))
        return extra


def fix_payload(source: str, *, filename: str | None = None, language: str | None = None,
                config: EngineConfig | None = None) -> dict[str, Any]:
    """JSON for interfaces that show fixes without writing files (the web app): the fixed text, each applied
    fix with whether re-analysis confirmed its finding is gone, and a static comparison of the two versions."""
    from .compare import compare

    result = fix_source(source, filename=filename, language=language, config=config)
    payload = result.to_dict()
    payload.update({
        "language": result.before.language if result.before else language,
        "fixable_rules": list(FIXABLE_RULES.get(result.before.language if result.before else "", ())),
        "fixed": result.fixed,
        "changed": result.changed,
        "skipped": len(result.skipped),
        "comparison": compare(source, result.fixed, filename=filename, config=config).to_dict()
        if result.changed else None,
    })
    return payload
