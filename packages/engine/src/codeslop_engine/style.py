"""AI-style signals: observable stylistic patterns often found in generated code (see docs/ai-style.md).

These are heuristics, not findings. They never claim who or what wrote the code, they are never part of the
quality score, and each comes with the lines it was read from so a reader can judge it. Patterns that can be
told apart from legitimate code statically are rules instead (CS021, CS023, CS031, …); the signals below are
the ones that cannot, collected from the slop corpus (tests/fixtures/slop-corpus).
"""

from __future__ import annotations

import ast
import io
import re
import tokenize
from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from . import aislop, placeholders
from .models import Finding, StyleAssessment, StyleSignal

if TYPE_CHECKING:
    from .treesitter.nodes import Node

DISCLAIMER = (
    "A heuristic reading of stylistic signals, not a determination of authorship: people write these patterns "
    "too, and Code Slop cannot tell who or what wrote a file. It never affects the quality score."
)

#: Rule findings that also count as stylistic signals (the rule's own finding is what is scored).
RULE_SIGNALS = {
    "CS021": "Decorative banner comments above definitions",
    "CS031": "Comments admitting placeholder or demonstration code",
    "CS023": "Values stored in a variable only to be returned",
    "CS032": "Error handlers that only rethrow",
    "CS064": "Comments standing in for code that was left out",
    "CS065": "Placeholder values where a secret belongs",
}
#: Files shorter than this many code lines give too little to read.
MIN_CODE_LINES = 8

_STOP = {
    "the", "a", "an", "to", "of", "and", "or", "is", "it", "its", "this", "that", "in", "on", "with", "by", "be",
    "we", "our", "from", "as", "at", "then", "now", "here", "each", "every", "all", "through", "into", "new",
    "given", "value", "values", "variable", "result", "list", "array", "dict", "object", "current", "using",
    "will", "should", "so", "for", "if", "not", "no",
}
#: Code tokens and the words a comment restating them would use.
_VERBS = {
    "for": {"loop", "iterate", "go"}, "while": {"loop", "iterate", "repeat"}, "if": {"check", "whether"},
    "else": {"otherwise"}, "return": {"return", "returns"}, "=": {"set", "assign", "initialize", "initialise",
    "store", "create", "calculate", "compute", "get", "save"}, "+=": {"add", "increment", "increase"},
    "++": {"increment", "increase"}, "-=": {"subtract", "decrement", "decrease"}, "--": {"decrement"},
    "+": {"add", "sum"}, "-": {"subtract"}, "/": {"divide", "calculate", "compute"}, "*": {"multiply"},
    "append": {"add", "append"}, "push": {"add", "push", "append"}, "print": {"print", "display", "output", "log"},
    "printf": {"print", "display", "output"}, "log": {"log", "print"}, "0": {"zero"}, "1": {"one"},
    "def": {"define", "function"}, "function": {"define", "function"}, "class": {"define", "class"},
    "import": {"import"}, "true": {"true"}, "false": {"false"}, "none": {"none", "null"}, "null": {"null"},
    "len": {"length", "size", "count"}, "length": {"length", "size", "count"}, "size": {"size", "length"},
    "raise": {"raise", "throw", "error"}, "throw": {"throw", "raise", "error"}, "try": {"try", "attempt"},
    "open": {"open"}, "close": {"close"}, "read": {"read"}, "write": {"write"}, "sort": {"sort"},
    "sorted": {"sort"}, "==": {"equal", "equals", "check"}, "!=": {"different", "check"},
}
_WORD = re.compile(r"[A-Za-z][a-z]*|[A-Z]+(?![a-z])|\d+")
_CODE_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\+\+|--|\+=|-=|==|!=|[=+\-*/]|\d+")
_GENERIC_CLASS = re.compile(r"(?:Manager|Handler|Processor|Service|Helper|Helpers|Util|Utils|Utility|Engine|"
                            r"Orchestrator|Coordinator|Wrapper)$")
_GRANDIOSE = re.compile(r"(?:Enterprise|Universal|Ultimate|Advanced|Robust|Comprehensive|Scalable)", re.I)
_EMOJI = re.compile("[☀-➿⭐✅❌⚠\U0001f300-\U0001faff]")
_STEP = re.compile(r"^\W*step\s*\d+\s*[:.)-]", re.IGNORECASE)
_MOCK = re.compile(r"john doe|jane doe|@example\.(?:com|org)|lorem ipsum|123 main st|\btxn_\d{3,}|\bfoo@bar|"
                   r"acme corp", re.IGNORECASE)


@dataclass
class _Comment:
    line: int
    text: str
    full_line: bool


def _stem(word: str) -> str:
    word = word.lower()
    for suffix in ("ing", "es", "s", "ed"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _code_words(code: str) -> set[str]:
    words: set[str] = set()
    for token in _CODE_TOKEN.findall(code):
        lowered = token.lower()
        words |= {_stem(w) for w in _VERBS.get(lowered, ())}
        words |= {_stem(w) for w in _WORD.findall(token)}
        words.add(_stem(lowered))
    return words


def restates(comment: str, code: str) -> bool:
    """Whether a comment only says what the next line of code says (in other words)."""
    words = [w.lower() for w in _WORD.findall(comment)]
    content = [_stem(w) for w in words if w not in _STOP]
    if len(content) < 2 or len(words) > 10 or re.search(r"\b(?:because|since|so that|why|note|todo|fixme|hack|"
                                                       r"workaround|otherwise|avoid|ensure)\b", comment, re.I):
        return False
    known = _code_words(code)
    return sum(1 for w in content if w in known) / len(content) >= 0.75


# ----------------------------------------------------------------------------------------------- inputs

def _python_comments(source: str) -> list[_Comment]:
    out: list[_Comment] = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, SyntaxError, IndentationError):
        return out
    code_lines = {t.start[0] for t in tokens if t.type not in {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE,
                                                                tokenize.INDENT, tokenize.DEDENT,
                                                                tokenize.ENCODING, tokenize.ENDMARKER}}
    for t in tokens:
        if t.type == tokenize.COMMENT:
            heading = t.string.startswith("##")
            out.append(_Comment(t.start[0], t.string.lstrip("#").strip(), t.start[0] not in code_lines and not heading))
    return out


def _tree_comments(root: Node, lines: list[str]) -> list[_Comment]:
    from .treesitter.nodes import walk

    out: list[_Comment] = []
    for node in walk(root):
        if node.type not in {"comment", "line_comment", "block_comment"}:  # Java splits the two kinds
            continue
        line = node.start_point[0] + 1
        before = lines[line - 1][: node.start_point[1]] if line <= len(lines) else ""
        raw = node.text.decode("utf-8", "replace")
        body = re.sub(r"^\s*(?://+|/\*+)|\*+/\s*$", "", raw)
        body = " ".join(part.strip().lstrip("*").strip() for part in body.splitlines())
        out.append(_Comment(line, body.strip(), not before.strip()))
    return out


def _tree_comment_text(node: Node) -> str:
    raw = node.text.decode("utf-8", "replace")
    body = re.sub(r"^\s*(?://+|/\*+)|\*+/\s*$", "", raw)
    return " ".join(part.strip().lstrip("*").strip() for part in body.splitlines()).strip()


def _next_code_line(lines: list[str], after: int, comment_lines: set[int]) -> str:
    """The line right below a comment, if it is code (a blank line after a comment makes it a heading)."""
    if after < len(lines) and after + 1 not in comment_lines:
        return lines[after].strip()
    return ""


# ----------------------------------------------------------------------------------------------- signals

def _restating(comments: list[_Comment], lines: list[str]) -> StyleSignal | None:
    full = [c for c in comments if c.full_line and "\n" not in c.text]
    comment_lines = {c.line for c in comments if c.full_line}
    hits = [c.line for c in full if restates(c.text, _next_code_line(lines, c.line, comment_lines))]
    if len(hits) >= 3 and len(hits) * 5 >= len(full) * 2:
        return StyleSignal("AIS001", "restating-comments",
                           f"{len(hits)} of {len(full)} comments repeat the line of code below them in words.",
                           hits[:20])
    return None


def _steps(comments: list[_Comment]) -> StyleSignal | None:
    hits = [c.line for c in comments if _STEP.match(c.text)]
    if len(hits) >= 2:
        return StyleSignal("AIS005", "step-comments", f"{len(hits)} 'Step N:' comments narrate the code in order.",
                           hits[:20])
    return None


def _chatty(comments: list[_Comment]) -> StyleSignal | None:
    hits = sorted({c.line for c in comments if aislop.chatty(c.text)})
    if len(hits) >= 2:
        return StyleSignal("AIS014", "chatty-comments",
                           f"{len(hits)} comments talk to the reader like a tutorial (\"feel free to\", \"adjust as "
                           "needed\", \"you may want to\").", hits[:20])
    return None


def _example_usage(lines_found: list[int]) -> StyleSignal | None:
    if lines_found:
        return StyleSignal("AIS015", "example-usage",
                           "An \"Example usage\" demonstration left in a module that is not an example or a test.",
                           lines_found[:20])
    return None


def _emoji(strings: Iterable[tuple[int, str]]) -> StyleSignal | None:
    hits = sorted({line for line, s in strings if _EMOJI.search(s)})
    if hits:
        return StyleSignal("AIS004", "emoji-in-output", "String literals decorated with emoji (✅, 🚀, …).", hits[:20])
    return None


def _mock(strings: Iterable[tuple[int, str]]) -> StyleSignal | None:
    hits = sorted({line for line, s in strings if _MOCK.search(s)})
    if hits:
        return StyleSignal("AIS006", "mock-data", "Sample data such as 'John Doe' or 'example.com' in the code.",
                           hits[:20])
    return None


def _names(classes: list[tuple[int, str, int]], functions: list[tuple[int, str]]) -> list[StyleSignal]:
    out = []
    generic = [line for line, name, methods in classes if _GENERIC_CLASS.search(name) and methods <= 2]
    if generic:
        out.append(StyleSignal("AIS003", "generic-class-names",
                               "Manager / Service / Handler / Processor classes with one or two methods.", generic))
    grand = sorted({line for line, name, _ in classes if _GRANDIOSE.search(name)}
                   | {line for line, name in functions if _GRANDIOSE.search(name)})
    if grand:
        out.append(StyleSignal("AIS012", "grandiose-names",
                               "Names that advertise rather than describe ('Enterprise', 'Ultimate', 'Advanced').",
                               grand[:20]))
    return out


# ----------------------------------------------------------------------------------------------- Python

_ARG_LINE = re.compile(r"^\s*(\w+)\s*(?:\([^)]*\))?\s*:\s*(.+)$")


def _prints_and_moves_on(handler: ast.ExceptHandler) -> bool:
    """`except Exception as e: print(f"Error: {e}"); return None` (and logging, pass, continue)."""
    broad = handler.type is None or (isinstance(handler.type, ast.Name)
                                     and handler.type.id in {"Exception", "BaseException"})
    if not broad or not handler.body:
        return False
    reported = False
    for stmt in handler.body:
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
            func = stmt.value.func
            name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
            if name not in {"print", "error", "exception", "warning", "warn", "info", "debug"}:
                return False
            reported = True
        elif isinstance(stmt, ast.Pass | ast.Continue):
            continue
        elif isinstance(stmt, ast.Return):
            if stmt.value is not None and not (isinstance(stmt.value, ast.Constant)
                                               and stmt.value.value in (None, False, "", 0)):
                return False
        else:
            return False
    return reported


def _docs_echo_names(doc: str) -> bool:
    """Every documented parameter's description only repeats its name and type ("numbers (list): A list of
    numbers.")."""
    section = re.split(r"^\s*(?:Args|Arguments|Parameters):\s*$", doc, maxsplit=1, flags=re.M)
    if len(section) < 2:
        return False
    entries = []
    for line in section[1].splitlines():
        if re.match(r"^\s*(?:Returns|Raises|Yields|Examples?):", line):
            break
        match = _ARG_LINE.match(line)
        if match:
            entries.append(match.groups())
    return bool(entries) and all(_echoes(name, desc) for name, desc in entries)


#: Words a description may add to a parameter's name and still say nothing new.
_TYPE_WORDS = {"list", "array", "string", "str", "number", "numbers", "int", "integer", "float", "dict",
               "dictionary", "object", "value", "boolean", "bool", "given", "input", "provided", "containing",
               "parameter", "argument", "data", "item", "items", "collection", "set", "map", "instance"}


def _echoes(name: str, description: str) -> bool:
    named = {_stem(w) for w in _WORD.findall(name)}
    words = [w.lower() for w in _WORD.findall(description)]
    content = {_stem(w) for w in words if w not in _STOP and w not in _TYPE_WORDS}
    return bool(words) and len(words) <= 8 and content <= named


def _python_signals(tree: ast.Module, source: str, lines: list[str], filename: str | None) -> list[StyleSignal]:
    comments = _python_comments(source)
    signals = [_restating(comments, lines), _steps(comments), _chatty(comments)]
    if not placeholders.skips_file(filename):
        main_lines: set[int] = set()
        for node in tree.body:
            if (isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
                    and "__name__" in ast.unparse(node.test) and "__main__" in ast.unparse(node.test)):
                main_lines |= set(range(node.lineno, (node.end_lineno or node.lineno) + 1))
        signals.append(_example_usage([c.line for c in comments if c.full_line and aislop.EXAMPLE_USAGE.match(c.text)
                                       and (c.line in main_lines or not lines[c.line - 1][:1].isspace())]))
    strings = [(n.lineno, n.value) for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    signals += [_emoji(strings), _mock(strings)]
    classes = [(n.lineno, n.name, sum(1 for b in n.body if isinstance(b, ast.FunctionDef | ast.AsyncFunctionDef)
                                      and b.name != "__init__"))
               for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    functions = [(n.lineno, n.name) for n in ast.walk(tree) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)]
    signals += _names(classes, functions)

    boiler, defensive = [], []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        doc = ast.get_docstring(fn)
        body = fn.body[1:] if doc else fn.body
        if doc and body and _docs_echo_names(doc):
            boiler.append(fn.body[0].lineno)
        annotated = {a.arg: a.annotation for a in fn.args.args + fn.args.kwonlyargs if a.annotation is not None}
        for stmt in body[:3]:
            if (isinstance(stmt, ast.If) and isinstance(stmt.test, ast.UnaryOp) and isinstance(stmt.test.op, ast.Not)
                    and isinstance(stmt.test.operand, ast.Call) and isinstance(stmt.test.operand.func, ast.Name)
                    and stmt.test.operand.func.id == "isinstance" and len(stmt.test.operand.args) == 2
                    and isinstance(stmt.test.operand.args[0], ast.Name)
                    and stmt.test.operand.args[0].id in annotated
                    and ast.unparse(stmt.test.operand.args[1]) == ast.unparse(annotated[stmt.test.operand.args[0].id])
                    and any(isinstance(s, ast.Raise) for s in stmt.body)):
                defensive.append(stmt.lineno)
    if boiler:
        signals.append(StyleSignal("AIS002", "boilerplate-docstrings",
                                   "Args docstrings whose parameter descriptions only repeat each name and type.",
                                   boiler[:20]))
    swallowed = [h.lineno for h in ast.walk(tree) if isinstance(h, ast.ExceptHandler) and _prints_and_moves_on(h)]
    if swallowed:
        signals.append(StyleSignal("AIS013", "swallowed-exception",
                                   "`except Exception` handlers that only print or log the error and carry on.",
                                   swallowed[:20]))
    if defensive:
        signals.append(StyleSignal("AIS011", "redundant-type-checks",
                                   "isinstance checks that repeat the parameter's annotation and raise TypeError.",
                                   defensive[:20]))
    return [s for s in signals if s is not None]


# ----------------------------------------------------------------------------------------------- Tree-sitter

_JSDOC_PARAM = re.compile(r"@param\s+(?:\{[^}]*\}\s*)?\[?(\w+)[^\s]*\s*-?\s*([^@]*)")


def _jsdoc_echoes(text: str) -> bool:
    """A JSDoc block with an @returns whose every @param description only repeats the parameter's name."""
    params = _JSDOC_PARAM.findall(text)
    return bool(params) and bool(re.search(r"@returns?\b", text)) and all(_echoes(n, d) for n, d in params)


_JS_CLASS = {"class_declaration", "class", "abstract_class_declaration"}
_C_CLASS = {"class_specifier", "struct_specifier"}
_LOOPS = {"for_statement", "for_in_statement", "while_statement", "do_statement", "for_range_loop",
          "enhanced_for_statement"}
_FUNCS = {"function_declaration", "function_expression", "arrow_function", "method_definition", "function",
          "generator_function_declaration", "function_definition", "lambda_expression", "method_declaration",
          "func_literal"}


_EMPTY_RETURNS = {"null", "undefined", "false", "[]", "{}", "''", '""', "0", "-1"}


def _js_logs_and_moves_on(clause: Node) -> bool:
    """`catch (e) { console.error("Failed:", e); return null; }`: the error is printed, then dropped."""
    from .treesitter.nodes import text

    body = clause.child_by_field_name("body")
    stmts = [c for c in body.named_children if c.type != "comment"] if body is not None else []
    logged = returned = False
    for stmt in stmts:
        if stmt.type == "expression_statement":
            call = stmt.named_children[0] if stmt.named_child_count else None
            func = call.child_by_field_name("function") if call is not None and call.type == "call_expression" \
                else None
            if func is None or not re.fullmatch(r"(?:console|logger|log)\.(?:log|error|warn|info|debug)",
                                                text(func)):
                return False
            logged = True
        elif stmt.type == "return_statement":
            values = [c for c in stmt.named_children if c.type != "comment"]
            if not values or text(values[0]) not in _EMPTY_RETURNS:
                return False
            returned = True
        else:
            return False
    return logged and returned  # a stand-in value the caller cannot tell from a real one


_PAUSES = re.compile(r"\b(?:sleep|delay|wait|timeout|setTimeout|retry|backoff|lock|acquire|next|read|write)\w*\s*\(",
                     re.IGNORECASE)


def _loop_variables(loop: Node) -> set[str]:
    from .treesitter.nodes import text, walk

    if loop.type == "for_in_statement":
        if any(c.type == "await" for c in loop.children):
            return set()  # `for await (…)` consumes a stream: one item at a time is the point
        left = loop.child_by_field_name("left")
        if left is None:
            return set()
        return {text(n) for n in (left, *walk(left))
                if n.type in {"identifier", "shorthand_property_identifier_pattern"}}
    if loop.type == "for_statement":
        init = loop.child_by_field_name("initializer")
        return {text(n.child_by_field_name("name")) for n in walk(init) if n.type == "variable_declarator"
                and n.child_by_field_name("name") is not None} if init is not None else set()
    return set()  # `while` / `do`: polling, retries and pagination, where each step waits for the last


def _independent_await(node: Node) -> bool:
    """`await` in a `for` loop on a call that takes the loop's own item: one independent request per element.
    Pauses, retries, streams and `while` loops (pagination, polling) wait on purpose and are not counted."""
    from .treesitter.nodes import text, walk

    p = node.parent
    while p is not None and p.type not in _LOOPS and p.type not in _FUNCS:
        p = p.parent
    if p is None or p.type not in _LOOPS:
        return False
    names = _loop_variables(p)
    awaited = text(node)
    if not names or _PAUSES.search(awaited):
        return False
    return any(n.type == "identifier" and text(n) in names for n in walk(node))


def _tree_signals(root: Node, source: str, lines: list[str], language: str,
                  filename: str | None) -> list[StyleSignal]:
    from .treesitter.nodes import line_of, text, walk

    comments = _tree_comments(root, lines)
    signals = [_restating(comments, lines), _steps(comments), _chatty(comments)]
    if not placeholders.skips_file(filename):
        usage = []
        for n in walk(root):
            if n.type != "comment" or lines[line_of(n) - 1][: n.start_point[1]].strip():
                continue
            if not aislop.EXAMPLE_USAGE.match(_tree_comment_text(n)):
                continue
            p = n.parent
            while p is not None and p.type not in _FUNCS:
                p = p.parent
            if p is None or re.search(r"\bmain\s*\(", text(p).split("{", 1)[0]):
                usage.append(line_of(n))
        signals.append(_example_usage(usage))
    strings = [(line_of(n), text(n)) for n in walk(root)
               if n.type in {"string", "template_string", "string_literal", "raw_string_literal",
                             "interpreted_string_literal", "text_block"}]
    signals += [_emoji(strings), _mock(strings)]

    classes, functions = [], []
    for n in walk(root):
        if n.type in _JS_CLASS | _C_CLASS and language != "java":
            # Java is left out: `PaymentService` with one method is how dependency injection spells a component.
            name = n.child_by_field_name("name")
            body = n.child_by_field_name("body")
            if name is None and n.parent is not None and n.parent.type == "type_definition":
                name = n.parent.child_by_field_name("declarator")  # typedef struct { … } Name;
            if name is None or body is None:
                continue
            methods = 0
            for m in body.named_children:
                if m.type == "method_definition":
                    member = m.child_by_field_name("name")
                elif m.type in {"function_definition", "field_declaration", "declaration"}:
                    member = next((d.child_by_field_name("declarator") for d in walk(m)
                                   if d.type == "function_declarator"), None)
                    if member is None or re.search(r"=\s*(?:delete|default)\s*;", text(m)):
                        continue
                else:
                    continue
                spelled = text(member) if member is not None else ""
                if spelled not in {"constructor", text(name), f"~{text(name)}"} and not spelled.startswith("operator"):
                    methods += 1
            classes.append((line_of(n), text(name), methods))
        elif n.type in _FUNCS:
            name = n.child_by_field_name("name")
            if name is None and n.type == "function_definition":
                declarator = n.child_by_field_name("declarator")
                name = declarator.child_by_field_name("declarator") if declarator is not None else None
            if name is not None:
                functions.append((line_of(n), text(name)))
    signals += _names(classes, functions)

    if language in {"javascript", "typescript"}:
        awaits = [line_of(n) for n in walk(root) if n.type == "await_expression" and _independent_await(n)]
        if awaits:
            signals.append(StyleSignal("AIS007", "await-in-loop",
                                       "await inside a loop: independent requests run one after another "
                                       "(fine when each depends on the last).", awaits[:20]))
        swallowed = [line_of(n) for n in walk(root) if n.type == "catch_clause" and _js_logs_and_moves_on(n)]
        if swallowed:
            signals.append(StyleSignal("AIS013", "swallowed-exception",
                                       "`catch` blocks that log the error and return null, false or an "
                                       "empty value the caller cannot tell from a real one.", swallowed[:20]))
        jsdoc = [c.line for c in comments if _jsdoc_echoes(c.text)]
        if jsdoc:
            signals.append(StyleSignal("AIS002", "boilerplate-docstrings",
                                       "JSDoc blocks that restate each parameter and the return value.", jsdoc[:20]))
    if language == "typescript":
        anys = [line_of(n) for n in walk(root) if n.type == "predefined_type" and text(n) == "any"]
        casts = [n for n in walk(root) if n.type == "as_expression" and text(n).rstrip().endswith("any")]
        if len(anys) >= 3 and casts:
            signals.append(StyleSignal("AIS008", "any-types",
                                       f"`any` used {len(anys)} times, with `as any` casts: the type checker is off.",
                                       anys[:20]))
    if language in {"c", "cpp"}:
        flags = []
        for n in walk(root):
            if n.type not in {"struct_specifier", "class_specifier"}:
                continue
            fields = {text(d) for d in walk(n) if d.type == "field_identifier"}
            if fields & {"success", "is_success", "succeeded", "isSuccess"} and fields & {
                    "error_code", "errorCode", "error", "status", "error_message"}:
                flags.append(line_of(n))
        if flags:
            signals.append(StyleSignal("AIS010", "success-flag-struct",
                                       "Result structs carrying both a success flag and an error code.", flags))
        grow = []
        for n in walk(root):
            if n.type == "call_expression" and text(n.child_by_field_name("function") or n) == "realloc":
                args = n.child_by_field_name("arguments")
                p = n.parent
                while p is not None and p.type not in _LOOPS and p.type not in _FUNCS:
                    p = p.parent
                if args is not None and p is not None and p.type in _LOOPS and re.search(r"\+\s*1\b", text(args)):
                    grow.append(line_of(n))
        if grow:
            signals.append(StyleSignal("AIS009", "realloc-by-one",
                                       "realloc growing a buffer by one element per iteration (O(n²) copying).",
                                       grow))
    return [s for s in signals if s is not None]


# ----------------------------------------------------------------------------------------------- entry point

def assess(language: str, source: str, tree: Any, findings: list[Finding], code_lines: int,
           filename: str | None = None) -> StyleAssessment:
    """The AI-style assessment of a parsed file. ``tree`` is an ``ast.Module`` or a Tree-sitter tree."""
    lines = source.splitlines()
    if language == "python":
        signals = _python_signals(tree, source, lines, filename)
    else:
        signals = _tree_signals(tree.root_node, source, lines, language, filename)
    by_rule: dict[str, list[int]] = {}
    for f in findings:
        if f.rule_id in RULE_SIGNALS:
            by_rule.setdefault(f.rule_id, []).append(f.location.line)
    signals += [StyleSignal(rule_id, "rule", RULE_SIGNALS[rule_id], sorted(set(found))[:20])
                for rule_id, found in sorted(by_rule.items())]
    signals.sort(key=lambda s: s.signal_id)
    kinds = len({s.signal_id for s in signals})
    if code_lines < MIN_CODE_LINES or kinds == 0:
        level = "insufficient_evidence"
    elif kinds == 1:
        level = "few_signals"
    elif kinds <= 3:
        level = "some_signals"
    else:
        level = "many_signals"
    return StyleAssessment(assessment=level, signals=signals, disclaimer=DISCLAIMER)
