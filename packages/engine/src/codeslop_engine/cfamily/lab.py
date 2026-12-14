"""C rules for the mistakes that come up most in programming-course lab work (CS044–CS057).

Arrays indexed one past their end, variables read before they are given a value, `scanf` without `&`,
`malloc` without `free`, pointers to locals returned from a function, `sizeof` of an array parameter,
strings compared with `==`, `=` in a condition, integer division stored in a `double`, a stray `;` after
`for (...)`, a `case` without `break`, use after `free`, `void main` and `fflush(stdin)`.

Like every C rule here, each one reads a single file without the preprocessor and stays silent unless the
file itself proves the claim: a size is compared only when it is a literal or a numeric `#define`, a type is
known only from a plain declaration in the file, and a function with `goto` is not followed statement by
statement. The good side of several of them is reported as strengths GP006–GP009.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from itertools import pairwise
from typing import TYPE_CHECKING

from ..models import Dimension, Severity
from ..rules.base import RuleSpec, define, implements
from . import buffers, syntax
from .symbols import Symbols, Var, subscript_chain
from .syntax import Node, line_of, text

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

C_FAMILY = ("c", "cpp")

define("CS044", "array-index-out-of-bounds", Dimension.RELIABILITY,
       "A loop counter or a constant indexes an array past its declared size (`i <= N` for `a[N]`) or below 0.",
       rationale="An array of N elements has indices 0 to N-1. Reading or writing `a[N]` touches memory that "
                 "belongs to something else: wrong results, or a crash much later (CERT ARR30-C).")
define("CS045", "uninitialized-variable", Dimension.RELIABILITY,
       "A local variable or array element is read (`sum += x`, `cnt[c]++`, `*p = 1`) before anything was "
       "stored in it.",
       rationale="Local variables in C start with whatever was in memory before; only globals and `static` "
                 "variables start at zero. A counter that is never set to 0 gives a different answer on every "
                 "run (CERT EXP33-C).")
define("CS046", "format-argument-mismatch", Dimension.RELIABILITY,
       "A `scanf` argument is missing its `&`, or a `scanf` / `printf` conversion does not match the type of "
       "the variable it is given (`%f` for a `double`, `%d` for a `float`).",
       rationale="`scanf` needs the address of each variable, and both families trust the format string about "
                 "the type: a mismatch reads or prints garbage, or writes to a random address (CERT FIO47-C).")
define("CS047", "resource-leak", Dimension.RELIABILITY,
       "Memory from `malloc` / `calloc` / `strdup`, or a file from `fopen`, is never released with `free` / "
       "`fclose` and does not leave the function.",
       rationale="Every allocation and every open file must be released exactly once. A leak in a function "
                 "that is called repeatedly grows until the program runs out of memory or file handles (CERT "
                 "MEM31-C, FIO42-C).")
define("CS048", "return-local-address", Dimension.RELIABILITY,
       "A function returns the address of one of its own local variables or arrays.",
       rationale="Locals live only until the function returns; the caller receives a pointer to memory that "
                 "the next call overwrites (CERT DCL30-C).")
define("CS049", "sizeof-array-parameter", Dimension.RELIABILITY,
       "`sizeof` of an array parameter (`int a[]`), or `sizeof(p) / sizeof(p[0])` of a pointer, used as if it "
       "were the array's length.",
       rationale="An array passed to a function arrives as a pointer, so `sizeof a` is the size of a pointer "
                 "(usually 8), not of the array (CERT ARR01-C).")
define("CS050", "string-compared-with-operator", Dimension.RELIABILITY,
       "C strings compared with `==` or `!=` (`if (s == \"yes\")`), which compares addresses, not text.",
       rationale="A `char` array or pointer converts to the address of its first character, so `==` asks "
                 "whether two strings live at the same place. Use `strcmp(a, b) == 0` to compare their text.")
define("CS051", "assignment-in-condition", Dimension.RELIABILITY,
       "`if (x = 5)`: an assignment of a constant used as a condition, almost always a mistyped `==`.",
       rationale="`x = 5` stores 5 and has the value 5, so the condition is always true (or always false for "
                 "0) and `x` is overwritten.")
define("CS052", "integer-division", Dimension.RELIABILITY,
       "The quotient of two integers is stored in (or returned as) a `float` / `double`: the fraction was "
       "already thrown away (`double avg = sum / n;`).",
       rationale="`/` between two integers is integer division, done before the result is converted: `7 / 2` "
                 "is 3, and `3.0` once stored (CERT FLP06-C).")
define("CS053", "empty-statement-body", Dimension.RELIABILITY,
       "A stray `;` right after `if (...)`, `for (...)` or `while (...)` makes the body empty; the block that "
       "follows runs once, unconditionally.",
       rationale="`for (i = 0; i < n; i++);` is a complete loop that does nothing; the `{ ... }` under it is no "
                 "longer part of it.")
define("CS054", "switch-fallthrough", Dimension.RELIABILITY,
       "A `case` does some work and then runs into the next `case` because it has no `break`.",
       rationale="Without `break`, execution continues into the following `case`'s statements. When that is "
                 "intended it deserves a `/* fall through */` comment; usually it is a forgotten `break` "
                 "(CERT MSC17-C).")
define("CS055", "use-after-free", Dimension.RELIABILITY,
       "A pointer is used, or freed again, after `free(p)` in the same block.",
       rationale="After `free(p)` the memory belongs to the allocator again; reading it gives garbage and "
                 "freeing it twice corrupts the heap (CERT MEM30-C).")
define("CS056", "void-main", Dimension.RELIABILITY,
       "`void main()`: standard C requires `main` to return `int`.",
       rationale="The return value of `main` is the program's exit status, which the shell, scripts and "
                 "automatic judges read. `void main` is not portable and some compilers reject it.")
define("CS057", "fflush-stdin", Dimension.RELIABILITY,
       "`fflush(stdin)` used to discard pending input.",
       rationale="The C standard defines `fflush` only for output streams; on input it is undefined behaviour. "
                 "It happens to work with Microsoft's library and does nothing on Linux and macOS.")


def _evidence(node: Node) -> str:
    return " ".join(text(node).split())


def _functions(ctx: TreeRuleContext) -> Iterator[Node]:
    for node in syntax.walk(ctx.root):
        if node.type == "function_definition" and syntax.body_of(node) is not None and not node.has_error:
            yield node


def _has_goto(func: Node) -> bool:
    return any(n.type in {"goto_statement", "labeled_statement"} for n in syntax.walk(func))


def _assigns_to(node: Node, name: str) -> bool:
    """`node` is the target of `=`, a compound assignment or `++` / `--`, or its address is taken."""
    outer = buffers.unparen(node)
    parent = outer.parent
    if parent is None:
        return False
    if parent.type == "assignment_expression" and parent.child_by_field_name("left") == outer:
        return True
    if parent.type == "update_expression":
        return True
    return parent.type == "pointer_expression" and buffers.operator_of(parent) == "&"


def _writes(scope: Node, name: str) -> bool:
    return any(n.type == "identifier" and text(n) == name and _assigns_to(n, name) for n in syntax.walk(scope))


def _in_sizeof(node: Node, stop: Node) -> bool:
    current = node.parent
    while current is not None and current != stop:
        if current.type in {"sizeof_expression", "alignof_expression"}:
            return True
        current = current.parent
    return False


# --------------------------------------------------------------------------------------------- CS044

_STEP_UP = re.compile(r"^(?:(\w+)\+\+|\+\+(\w+)|(\w+)\+=1|(\w+)=\1\+1)$")
_STEP_DOWN = re.compile(r"^(?:(\w+)--|--(\w+)|(\w+)-=1)$")


def _counted_loop(loop: Node, defines: dict[str, int]) -> tuple[str, int | None, int | None] | None:
    """(counter, lowest value, highest value) of `for (i = a; i < b; i++)` or `for (i = b; i >= a; i--)`.
    A bound that is not a constant is None."""
    init, cond, update = (loop.child_by_field_name(f) for f in ("initializer", "condition", "update"))
    if init is None or cond is None or update is None or cond.type != "binary_expression":
        return None
    name, start = None, None
    if init.type == "declaration":
        decls = init.children_by_field_name("declarator")
        if len(decls) == 1 and decls[0].type == "init_declarator":
            ident = decls[0].child_by_field_name("declarator")
            if ident is not None and ident.type == "identifier":
                name, start = text(ident), buffers.const_value(decls[0].child_by_field_name("value"), defines)
    elif init.type == "assignment_expression" and buffers.operator_of(init) == "=":
        left = init.child_by_field_name("left")
        if left is not None and left.type == "identifier":
            name, start = text(left), buffers.const_value(init.child_by_field_name("right"), defines)
    if name is None:
        return None
    step = text(update).replace(" ", "")
    up = _STEP_UP.match(step)
    down = _STEP_DOWN.match(step)
    if not ((up and name in up.groups()) or (down and name in down.groups())):
        return None
    left, right, op = cond.child_by_field_name("left"), cond.child_by_field_name("right"), buffers.operator_of(cond)
    if left is None or right is None or text(left) != name:
        return None
    bound = buffers.const_value(right, defines)
    if up and name in up.groups():
        if op == "<":
            return name, start, bound - 1 if bound is not None else None
        if op == "<=":
            return name, start, bound
        return None
    if op == ">=":
        return name, bound, start
    if op == ">":
        return name, bound + 1 if bound is not None else None, start
    return None


def _offset(index: Node, counter: str, defines: dict[str, int]) -> int | None:
    """0 for `i`, k for `i + k`, -k for `i - k`; None for anything else."""
    index = index.named_children[0] if index.type == "parenthesized_expression" and index.named_children else index
    if index.type == "identifier":
        return 0 if text(index) == counter else None
    if index.type != "binary_expression" or buffers.operator_of(index) not in {"+", "-"}:
        return None
    left, right = index.child_by_field_name("left"), index.child_by_field_name("right")
    if left is None or right is None:
        return None
    if left.type == "identifier" and text(left) == counter:
        k = buffers.const_value(right, defines)
        return None if k is None else (k if buffers.operator_of(index) == "+" else -k)
    if right.type == "identifier" and text(right) == counter and buffers.operator_of(index) == "+":
        return buffers.const_value(left, defines)
    return None


def _guarded(node: Node, loop: Node, counter: str) -> bool:
    """Some `if`, `?:`, `&&` or `||` between `node` and `loop` tests the counter."""
    current = node.parent
    while current is not None and current != loop:
        test = None
        if current.type in {"if_statement", "while_statement"} or current.type == "conditional_expression":
            test = current.child_by_field_name("condition")
        elif current.type == "binary_expression" and buffers.operator_of(current) in {"&&", "||"}:
            test = current.child_by_field_name("left")
        if test is not None and any(n.type == "identifier" and text(n) == counter for n in [test, *syntax.walk(test)]):
            return True
        current = current.parent
    return False


def _array_var(symbols: Symbols, base: Node | None, at: Node) -> Var | None:
    if base is None or base.type != "identifier":
        return None
    var = symbols.lookup(text(base), at)
    if var is None or var.param or var.pointer or not var.dims or var.storage == "extern":
        return None
    return var


@implements("CS044", *C_FAMILY)
def array_index_out_of_bounds(ctx: TreeRuleContext, spec: RuleSpec):
    symbols = Symbols(ctx.root)
    defines = symbols.defines
    reported: set[tuple[int, int]] = set()
    for loop in syntax.walk(ctx.root):
        if loop.type != "for_statement" or loop.has_error:
            continue
        counted = _counted_loop(loop, defines)
        body = loop.child_by_field_name("body")
        if counted is None or body is None:
            continue
        counter, low, high = counted
        if _writes(body, counter):
            continue
        for node in syntax.walk(body):
            if node.type != "subscript_expression" or (node.parent and node.parent.type == "subscript_expression"
                                                       and node.parent.child_by_field_name("argument") == node):
                continue  # handle each chain once, from its outermost subscript
            base, indices = subscript_chain(node)
            var = _array_var(symbols, base, node)
            if var is None or len(indices) > len(var.dims):
                continue
            for dim, index in enumerate(indices):
                size = var.dims[dim]
                k = _offset(index, counter, defines)
                if k is None or size is None or size.value is None:
                    continue
                too_high = high is not None and high + k >= size.value
                too_low = low is not None and low + k < 0
                if not (too_high or too_low) or _guarded(node, loop, counter):
                    continue
                key = (loop.id, var.ident.id)
                if key in reported:
                    break
                reported.add(key)
                where = "[" + "][".join(text(i) for i in indices) + "]"
                if too_high:
                    reach = high + k
                    whose = f"dimension {dim + 1} has" if len(var.dims) > 1 else "size is"
                    message = (f"`{counter}` reaches {high}, so `{var.name}{where}` uses index {reach} of "
                               f"`{var.name}`, whose {whose} {size.value} (valid indices 0 to {size.value - 1}).")
                    cond = loop.child_by_field_name("condition")
                    suggestion = (f"Stop the loop one earlier: `{counter} < {size.text}`"
                                  + (" (and start at 0)" if low is not None and low >= 1 and k == 0 else "")
                                  + (f" instead of `{_evidence(cond)}`." if cond is not None else "."))
                else:
                    message = (f"`{counter}` starts at {low}, so `{var.name}{where}` uses index {low + k}, before the "
                               "start of the array.")
                    suggestion = f"Start the loop at {-k}, or test `{counter}` before using `{text(index)}`."
                yield ctx.finding(spec, node, severity=Severity.HIGH, message=message, suggestion=suggestion,
                                  confidence=0.95, evidence=_evidence(node))
                break
    yield from _constant_indices(ctx, spec, symbols)


def _constant_indices(ctx: TreeRuleContext, spec: RuleSpec, symbols: Symbols):
    for node in syntax.walk(ctx.root):
        if node.type != "subscript_expression" or node.has_error:
            continue
        if node.parent and node.parent.type == "subscript_expression" and \
                node.parent.child_by_field_name("argument") == node:
            continue
        outer = buffers.unparen(node)
        if outer.parent is not None and outer.parent.type == "pointer_expression" and \
                buffers.operator_of(outer.parent) == "&":
            continue  # `&a[N]` is the legal one-past-the-end pointer
        if _in_sizeof(node, ctx.root):
            continue
        base, indices = subscript_chain(node)
        var = _array_var(symbols, base, node)
        if var is None or len(indices) > len(var.dims):
            continue
        for dim, index in enumerate(indices):
            size = var.dims[dim]
            value = buffers.const_value(index, symbols.defines)
            if value is None or size is None or size.value is None:
                continue
            if 0 <= value < size.value:
                continue
            yield ctx.finding(
                spec, node, severity=Severity.HIGH,
                message=(f"`{_evidence(node)}` uses index {value}, but `{var.name}` "
                         f"{'dimension ' + str(dim + 1) + ' ' if len(var.dims) > 1 else ''}holds {size.value} "
                         f"elements (valid indices 0 to {size.value - 1})."),
                suggestion=(f"The last element is `{var.name}[{size.value - 1}]`; if you need {value + 1} elements, "
                            f"declare `{var.name}[{value + 1}]`.") if value >= 0 else
                           "Indices start at 0; a negative index is before the array.",
                confidence=0.95, evidence=_evidence(node))
            break


# --------------------------------------------------------------------------------------------- CS045

_READ_PARENTS = frozenset({"binary_expression", "unary_expression", "return_statement", "argument_list",
                           "conditional_expression", "cast_expression", "init_declarator", "subscript_expression",
                           "field_expression", "pointer_expression", "update_expression", "assignment_expression",
                           "if_statement", "while_statement", "do_statement", "for_statement", "switch_statement",
                           "parenthesized_expression", "initializer_list", "comma_expression"})


#: Library calls that only read a string argument (`strcat` reads its destination too).
_READS_STRING = frozenset({"strlen", "strcmp", "strncmp", "strcat", "strncat", "strstr", "strchr", "strrchr", "puts",
                           "fputs", "printf", "fprintf", "atoi", "atof", "atol", "strtol", "strtod"})


def _mentions(scope: Node, name: str, after: int) -> list[Node]:
    return [n for n in syntax.walk(scope) if n.type == "identifier" and text(n) == name and n.start_byte >= after]


def _classify(use: Node, var: Var, known: frozenset[str] = frozenset()) -> tuple[str, Node] | None:
    """('write', _) / ('read', the reading expression) / None (unknown: stop) for the first mention of a
    variable."""
    outer = buffers.unparen(use)
    parent = outer.parent
    if parent is None:
        return None
    if var.dims:
        if parent.type != "subscript_expression" or parent.child_by_field_name("argument") != outer:
            if parent.type == "argument_list" and parent.parent is not None and \
                    syntax.call_name(parent.parent) in _READS_STRING and var.is_char and len(var.dims) == 1:
                return "read", parent.parent  # `strlen(s)` before anything was stored in `s`
            return None  # the array itself is passed or converted: it may be filled there
        element = parent
        while element.parent is not None and element.parent.type == "subscript_expression" and \
                element.parent.child_by_field_name("argument") == element:
            element = element.parent
        if len(subscript_chain(element)[1]) != len(var.dims):
            return None  # a row of a 2D array: used as a pointer
        outer, parent = buffers.unparen(element), buffers.unparen(element).parent
        if parent is None:
            return None
    if parent.type == "pointer_expression" and buffers.operator_of(parent) == "&":
        return "write", parent  # the address goes somewhere that may store through it
    if parent.type in {"sizeof_expression", "alignof_expression"}:
        return None
    if parent.type == "assignment_expression" and parent.child_by_field_name("left") == outer:
        if buffers.operator_of(parent) == "=":
            right = parent.child_by_field_name("right")
            if right is not None and any(n.type == "identifier" and text(n) == var.name and not _in_sizeof(n, parent)
                                         for n in [right, *syntax.walk(right)]):
                return "read", parent  # `x = x + 1` (but not `p = malloc(sizeof *p)`)
            return "write", parent
        return "read", parent  # `sum += a[i]`
    if parent.type == "update_expression":
        return "read", parent
    if parent.type == "argument_list":
        call = parent.parent
        callee = syntax.call_name(call) if call is not None else None
        if var.pointer or callee in buffers.SCANF_FORMAT_ARG or callee not in known:
            return None  # a pointer may be set up by the callee, a macro may assign its argument (`getlen(s, n)`),
            # and C++ may take it by reference; `scanf("%d", n)` is CS046's
        return "read", call
    if parent.type == "binary_expression" and buffers.operator_of(parent) == ">>" and \
            parent.child_by_field_name("right") == outer:
        return None  # `std::cin >> x` stores into x
    if parent.type not in _READ_PARENTS:
        return None
    return "read", parent


#: Functions known to take their arguments by value in C: the C library's reading functions.
_BY_VALUE_LIBRARY = frozenset({"printf", "fprintf", "sprintf", "snprintf", "puts", "putchar", "fputc", "putc", "abs",
                               "labs", "llabs", "fabs", "sqrt", "pow", "malloc", "calloc", "exit", "toupper",
                               "tolower", "isdigit", "isalpha", "isspace", "isupper", "islower", "isalnum"})


def _known_functions(root: Node, language: str) -> frozenset[str]:
    """Callees whose arguments are plain values: the C library's and, in C (no references), the functions
    defined in this file (a call to anything else may be a macro that assigns its argument)."""
    if language != "c":
        return _BY_VALUE_LIBRARY
    own = {syntax.function_name(f)[0] for f in root.named_children if f.type == "function_definition"}
    return _BY_VALUE_LIBRARY | {n for n in own if n}


def _enclosing_loop(node: Node, stop: Node) -> Node | None:
    current = node.parent
    found = None
    while current is not None and current != stop:
        if current.type in syntax.LOOP_TYPES:
            found = current
        current = current.parent
    return found


@implements("CS045", *C_FAMILY)
def uninitialized_variable(ctx: TreeRuleContext, spec: RuleSpec):
    symbols = Symbols(ctx.root)
    known = _known_functions(ctx.root, ctx.language)
    for func in _functions(ctx):
        if _has_goto(func):
            continue
        for name, decls in symbols.of_function(func).items():
            if len(decls) != 1:
                continue
            var = decls[0]
            if var.param or var.init is not None or var.storage in {"static", "extern"}:
                continue
            if not var.primitive and not (var.pointer and not var.dims):
                continue
            if var.dims and var.pointer:
                continue
            if var.dims and any(d is None for d in var.dims):
                continue
            scope = var.declaration.parent
            if scope is None or scope.type not in {"compound_statement"}:
                continue  # `for (int i; ...)`, declarations directly under a `case`
            if scope.parent is not None and scope.parent.type == "switch_statement":
                continue
            mentions = [m for m in _mentions(scope, name, var.declaration.end_byte) if not _in_sizeof(m, scope)]
            if not mentions:
                continue
            first = mentions[0]
            kind = _classify(first, var, known)
            if kind is None or kind[0] != "read":
                continue
            reader = kind[1]
            loop = _enclosing_loop(first, scope)
            # `prev` read on later iterations after being set at the end of the previous one
            if loop is not None and any(_stores(m, var) for m in mentions[1:] if syntax.is_descendant(m, loop)) \
                    and not _accumulates(reader, first):
                continue
            if var.dims:
                what = ("the contents of `" if reader.type == "call_expression" else "element of `") + name + "`"
                fix = (f"Initialise the array where it is declared: `{_evidence(var.declarator)} = {{0}};`.")
                confidence = 0.85
            elif var.pointer:
                what = "pointer `" + name + "`"
                fix = (f"Point `{name}` at something first (`{name} = &x;`, `{name} = malloc(...)`), or start it as "
                       f"`NULL` and check before using it.")
                confidence = 0.9
            else:
                what = "`" + name + "`"
                zero = "0.0" if var.is_float else "0"
                fix = f"Give it a starting value where it is declared: `{var.type} {name} = {zero};`."
                confidence = 0.9
            yield ctx.finding(
                spec, first, severity=Severity.HIGH,
                message=(f"{what[0].upper() + what[1:]} is read on line {line_of(first)} (`{_evidence(reader)}`) "
                         f"before any value is stored in it; local variables start with garbage, not 0."),
                suggestion=fix, confidence=confidence, evidence=_evidence(reader))


def _stores(mention: Node, var: Var) -> bool:
    """`x = ...`, `&x`, or for an array `a[...] = ...` / passing `a` to a function that may fill it."""
    if not var.dims:
        return _assigns_to(mention, var.name)
    kind = _classify(mention, var)
    return kind is None or kind[0] == "write"


def _accumulates(reader: Node, use: Node) -> bool:
    """`sum += x`, `n++`, `cnt[c]++` on the variable itself: reading the old value is the whole point, so it
    needs a start value even when the loop also assigns the variable elsewhere."""
    target = reader.child_by_field_name("argument" if reader.type == "update_expression" else "left")
    if target is None or not (target == use or syntax.is_descendant(use, target)):
        return False
    if reader.type == "update_expression":
        return True
    return reader.type == "assignment_expression" and buffers.operator_of(reader) not in {"=", None}


# --------------------------------------------------------------------------------------------- CS046

_PRINTF_FORMAT_ARG = {"printf": 0, "fprintf": 1, "sprintf": 1, "snprintf": 2}
_PRINTF_CONVERSION = re.compile(r"%(?:%|[-+ #0']*(\*|\d+)?(?:\.(\*|\d*))?(hh|h|ll|l|L|j|z|t)?([diouxXfFeEgGaAcspn]))")
_INT_CONVERSIONS = set("diouxX")
_FLOAT_CONVERSIONS = set("fFeEgGaA")


def _plain_literal(node: Node) -> str | None:
    if node.type != "string_literal":
        return None
    raw = text(node)
    return raw[1:-1] if raw.startswith('"') and raw.endswith('"') else None


def _scanf_conversions(fmt: str) -> Iterator[tuple[re.Match, str | None, str]]:
    """(match, length modifier, conversion) of every conversion that takes an argument."""
    for match in buffers.CONVERSION.finditer(fmt):
        suppressed, _, conversion = match.groups()
        if conversion is None or suppressed:
            continue
        length = re.search(r"(hh|h|ll|l|L|j|z|t|q)(?=\[|[A-Za-z]$)", match.group(0))
        yield match, (length.group(1) if length else None), conversion


@implements("CS046", *C_FAMILY)
def format_argument_mismatch(ctx: TreeRuleContext, spec: RuleSpec):
    symbols = Symbols(ctx.root)
    for call, name in buffers.named_calls(ctx):
        if name in buffers.SCANF_FORMAT_ARG:
            yield from _check_scanf(ctx, spec, symbols, call, name)
        elif name in _PRINTF_FORMAT_ARG:
            yield from _check_printf(ctx, spec, symbols, call, name)


def _target(symbols: Symbols, arg: Node) -> tuple[Var | None, bool]:
    """(the variable an argument names, whether it is `&` of it): `x`, `&x`, `a[i]`, `&a[i]`."""
    node = arg
    address = False
    if node.type == "pointer_expression" and buffers.operator_of(node) == "&":
        address = True
        node = node.child_by_field_name("argument")
        if node is None:
            return None, False
    if node.type == "identifier":
        return symbols.lookup(text(node), node), address
    if node.type == "subscript_expression":
        base, indices = subscript_chain(node)
        if base is not None and base.type == "identifier":
            var = symbols.lookup(text(base), node)
            if var is not None and not var.pointer and var.dims and len(indices) == len(var.dims):
                return Var(var.name, var.type, 0, (), var.declaration, var.declarator, var.ident, var.init,
                           var.param, var.storage), address  # one element: a scalar of the array's type
    return None, address


def _describe(var: Var) -> str:
    return f"`{var.name}` is {'an' if var.type[0] in 'aeiou' else 'a'} `{var.type}`"


def _check_scanf(ctx, spec, symbols: Symbols, call: Node, name: str):
    args = syntax.arguments(call)
    index = buffers.SCANF_FORMAT_ARG[name]
    fmt = _plain_literal(args[index]) if len(args) > index else None
    if fmt is None:
        return
    position = index + 1
    for _match, length, conversion in _scanf_conversions(fmt):
        arg = args[position] if position < len(args) else None
        position += 1
        if arg is None:
            return
        var, address = _target(symbols, arg)
        if var is None:
            continue
        spelled = _evidence(arg)
        if conversion == "s" or conversion.startswith("["):
            if address and var.is_char and not var.pointer and len(var.dims) == 1 and arg.type == "pointer_expression":
                yield ctx.finding(
                    spec, arg, severity=Severity.LOW,
                    message=f"`{spelled}`: `{var.name}` is already an array, so `&` is not needed for `%s` "
                            "(it passes a pointer to the whole array, a different type).",
                    suggestion=f"Pass `{var.name}` without `&`.", confidence=0.9, evidence=_evidence(call))
            continue
        if not var.scalar or not var.primitive:
            continue
        if not address and conversion != "n":
            yield ctx.finding(
                spec, arg, severity=Severity.HIGH,
                message=f"`{name}` is given the value of `{spelled}` instead of its address, so it writes the input "
                        "to a random memory address (usually a crash).",
                suggestion=f"Add `&`: `&{spelled}`.", confidence=0.95, evidence=_evidence(call))
            continue
        if conversion in _FLOAT_CONVERSIONS:
            if var.is_float and var.type.split()[-1] == "double" and length not in {"l", "L"}:
                yield ctx.finding(
                    spec, arg, severity=Severity.HIGH,
                    message=f"`%{conversion}` reads a `float`, but {_describe(var)}: only half of it is written, "
                            "so the value is garbage.",
                    suggestion=f"Use `%l{conversion}` for a `double`.", confidence=0.95, evidence=_evidence(call))
            elif var.is_float and var.type == "float" and length == "l":
                yield ctx.finding(
                    spec, arg, severity=Severity.HIGH,
                    message=f"`%l{conversion}` reads a `double`, but {_describe(var)}: it writes 8 bytes into 4.",
                    suggestion=f"Use `%{conversion}` for a `float`.", confidence=0.95, evidence=_evidence(call))
            elif var.is_integer:
                yield ctx.finding(
                    spec, arg, severity=Severity.HIGH,
                    message=f"`%{conversion}` reads a floating-point number, but {_describe(var)}.",
                    suggestion="Use `%d` for an `int` (`%lld` for `long long`), or declare the variable `double` "
                               "and read it with `%lf`.", confidence=0.9, evidence=_evidence(call))
        elif conversion in _INT_CONVERSIONS and var.is_float:
            yield ctx.finding(
                spec, arg, severity=Severity.HIGH,
                message=f"`%{conversion}` reads an integer, but {_describe(var)}: the bits are stored as an int.",
                suggestion="Use `%f` for a `float` and `%lf` for a `double`.", confidence=0.9,
                evidence=_evidence(call))


def _check_printf(ctx, spec, symbols: Symbols, call: Node, name: str):
    args = syntax.arguments(call)
    index = _PRINTF_FORMAT_ARG[name]
    fmt = _plain_literal(args[index]) if len(args) > index else None
    if fmt is None:
        return
    position = index + 1
    for match in _PRINTF_CONVERSION.finditer(fmt):
        width, precision, _length, conversion = match.groups()
        if conversion is None:
            continue
        position += (width == "*") + (precision == "*")
        arg = args[position] if position < len(args) else None
        position += 1
        if arg is None:
            return
        var, address = _target(symbols, arg)
        if var is None or not var.scalar or not var.primitive or conversion in {"p", "n"}:
            continue
        spelled = _evidence(arg)
        if address:
            if conversion == "s":
                continue
            yield ctx.finding(
                spec, arg, severity=Severity.HIGH,
                message=f"`{name}` is given the address `{spelled}`, so it prints a memory address, not the "
                        f"value of `{var.name}`.",
                suggestion=f"Remove the `&`: `{name}` takes values, only `scanf` needs addresses.",
                confidence=0.95, evidence=_evidence(call))
        elif conversion == "s":
            yield ctx.finding(
                spec, arg, severity=Severity.HIGH,
                message=f"`%s` expects a string, but {_describe(var)}: `{name}` treats its value as an address "
                        "and usually crashes.",
                suggestion="Use `%c` for one character and `%d` for a number.", confidence=0.9,
                evidence=_evidence(call))
        elif conversion in _INT_CONVERSIONS | {"c"} and var.is_float:
            yield ctx.finding(
                spec, arg, severity=Severity.HIGH,
                message=f"`%{conversion}` prints an integer, but {_describe(var)}: the output is garbage.",
                suggestion="Use `%f` (or `%.2f` for two decimals), or convert explicitly: `(int)" + var.name + "`.",
                confidence=0.9, evidence=_evidence(call))
        elif conversion in _FLOAT_CONVERSIONS and var.is_integer:
            yield ctx.finding(
                spec, arg, severity=Severity.HIGH,
                message=f"`%{conversion}` prints a `double`, but {_describe(var)}: the output is garbage.",
                suggestion=f"Use `%d` (`%lld` for `long long`), or convert explicitly: `(double){var.name}`.",
                confidence=0.9, evidence=_evidence(call))


# --------------------------------------------------------------------------------------------- CS047

_ACQUIRE = {"malloc": "free", "calloc": "free", "realloc": "free", "strdup": "free", "strndup": "free",
            "fopen": "fclose", "tmpfile": "fclose"}
#: Library calls that use a pointer without keeping or releasing it.
_BORROWING = {"printf", "fprintf", "scanf", "fscanf", "sscanf", "sprintf", "snprintf", "fgets", "fputs", "puts",
              "fputc", "fgetc", "getc", "putc", "fread", "fwrite", "fseek", "ftell", "rewind", "feof", "ferror",
              "fflush", "strcpy", "strncpy", "strcat", "strncat", "strlen", "strcmp", "strncmp", "strchr", "strrchr",
              "strstr", "memset", "memcpy", "memmove", "memcmp", "qsort", "bsearch", "atoi", "atof", "strtol",
              "strtod", "perror", "toupper", "tolower", "fprintf_s", "printf_s"}


@implements("CS047", *C_FAMILY)
def resource_leak(ctx: TreeRuleContext, spec: RuleSpec):
    symbols = Symbols(ctx.root)
    for func in _functions(ctx):
        body = syntax.body_of(func)
        func_name, _ = syntax.function_name(func)
        locals_ = symbols.of_function(func)
        seen: set[str] = set()
        for call in syntax.walk(body):
            if call.type != "call_expression":
                continue
            acquire = syntax.call_name(call)
            if acquire not in _ACQUIRE:
                continue
            target, _holder = buffers.assigned_name(call)
            if target is None or target in seen:
                continue
            decls = locals_.get(target)
            if not decls or len(decls) != 1 or decls[0].param or decls[0].storage == "static":
                continue
            seen.add(target)
            release = _ACQUIRE[acquire]
            if _escapes_or_released(body, target, release):
                continue
            in_main = func_name == "main"
            what = "file" if release == "fclose" else "memory"
            yield ctx.finding(
                spec, call, severity=Severity.LOW if in_main else Severity.MEDIUM,
                message=(f"The {what} from `{acquire}` in `{target}` is never released with `{release}`"
                         + (" (the system reclaims it when `main` ends, but the habit leaks in other functions)."
                            if in_main else f", and `{target}` does not leave `{func_name}`: every call leaks it.")),
                suggestion=f"Call `{release}({target});` once you are done with it, on every path out of the function.",
                confidence=0.7 if in_main else 0.85, evidence=_evidence(call))


def _escapes_or_released(body: Node, name: str, release: str) -> bool:
    for node in syntax.walk(body):
        if node.type != "identifier" or text(node) != name:
            continue
        outer = buffers.unparen(node)
        parent = outer.parent
        if parent is None:
            return True
        if parent.type == "return_statement":
            return True
        if parent.type == "argument_list":
            callee = syntax.call_name(parent.parent) if parent.parent is not None else None
            if callee == release:
                return True
            if callee in _BORROWING or (callee in _ACQUIRE and callee == "realloc"):
                continue
            return True  # passed to a function that may keep or free it
        if parent.type == "assignment_expression" and parent.child_by_field_name("right") == outer:
            return True  # stored elsewhere
        if parent.type == "init_declarator" and parent.child_by_field_name("value") == outer:
            return True
        if parent.type == "pointer_expression" and buffers.operator_of(parent) == "&":
            return True
        if parent.type in {"initializer_list", "comma_expression", "conditional_expression", "cast_expression"}:
            return True
    return False


# --------------------------------------------------------------------------------------------- CS048

@implements("CS048", *C_FAMILY)
def return_local_address(ctx: TreeRuleContext, spec: RuleSpec):
    symbols = Symbols(ctx.root)
    for func in _functions(ctx):
        locals_ = symbols.of_function(func)
        for ret in syntax.walk_scope(syntax.body_of(func)):
            if ret.type != "return_statement":
                continue
            values = [c for c in ret.named_children if c.type != "comment"]
            if len(values) != 1:
                continue
            value = values[0]
            while value.type in {"parenthesized_expression", "cast_expression"}:
                inner = value.child_by_field_name("value") if value.type == "cast_expression" \
                    else (value.named_children[0] if value.named_children else None)
                if inner is None:
                    break
                value = inner
            name, how = None, None
            if value.type == "identifier":
                name, how = text(value), "array"
            elif value.type == "pointer_expression" and buffers.operator_of(value) == "&":
                arg = value.child_by_field_name("argument")
                if arg is not None and arg.type == "identifier":
                    name, how = text(arg), "address"
                elif arg is not None and arg.type == "subscript_expression":
                    base, _ = subscript_chain(arg)
                    if base is not None and base.type == "identifier":
                        name, how = text(base), "element"
            if name is None:
                continue
            decls = locals_.get(name)
            if not decls or len(decls) != 1:
                continue
            var = decls[0]
            if var.param and how == "array":
                continue  # an array parameter is the caller's pointer
            if var.storage in {"static", "extern"}:
                continue
            if how == "array" and (not var.dims or var.pointer):
                continue
            if how == "element" and not var.dims:
                continue
            kind = "array" if var.dims else ("parameter" if var.param else "local variable")
            yield ctx.finding(
                spec, ret, severity=Severity.HIGH,
                message=f"`{_evidence(ret)}` returns the address of the {kind} `{name}`, which stops existing when "
                        "the function returns; the caller gets a dangling pointer.",
                suggestion=("Let the caller pass the buffer in (`void f(char *out, size_t size)`), allocate it with "
                            "`malloc` (the caller then frees it), or declare it `static`."),
                confidence=0.95, evidence=_evidence(ret))


# --------------------------------------------------------------------------------------------- CS049

@implements("CS049", *C_FAMILY)
def sizeof_array_parameter(ctx: TreeRuleContext, spec: RuleSpec):
    symbols = Symbols(ctx.root)
    for node in syntax.walk(ctx.root):
        if node.type != "sizeof_expression" or node.has_error:
            continue
        match = buffers.SIZEOF_NAME.fullmatch(text(node).strip())
        if match is None:
            continue
        name = match.group(1)
        var = symbols.lookup(name, node)
        if var is None:
            continue
        outer = buffers.unparen(node)
        parent = outer.parent
        if parent is not None and parent.type == "argument_list" and parent.parent is not None and \
                syntax.call_name(parent.parent) in buffers.SIZED_CALLS:
            continue  # CS029 reports `fgets(p, sizeof p, ...)`
        count = parent is not None and parent.type == "binary_expression" and buffers.operator_of(parent) == "/" \
            and buffers.SIZEOF_COUNT.fullmatch(text(parent).strip()) is not None
        if var.param and var.dims and not var.pointer:
            shown = parent if count else node
        elif var.pointer and not var.dims and count:
            shown = parent
        else:
            continue
        yield ctx.finding(
            spec, shown, severity=Severity.HIGH,
            message=(f"`{_evidence(shown)}`: `{name}` is a pointer here"
                     + (" (an array parameter is passed as a pointer)" if var.param and var.dims else "")
                     + f", so `sizeof {name}` is the size of a pointer (usually 8 bytes), not of the array."),
            suggestion=f"Pass the number of elements as a separate parameter (`int {name}[], int n`) and use it.",
            confidence=0.95, evidence=_evidence(shown))


# --------------------------------------------------------------------------------------------- CS050

def _stringish(symbols: Symbols, node: Node, language: str) -> bool:
    node = node.named_children[0] if node.type == "parenthesized_expression" and node.named_children else node
    if node.type == "identifier":
        var = symbols.lookup(text(node), node)
        if var is None:
            return False
        return var.is_char and ((var.pointer == 1 and not var.dims) or (not var.pointer and len(var.dims) == 1))
    return False


@implements("CS050", *C_FAMILY)
def string_compared_with_operator(ctx: TreeRuleContext, spec: RuleSpec):
    symbols = Symbols(ctx.root)
    for node in syntax.walk(ctx.root):
        if node.type != "binary_expression" or buffers.operator_of(node) not in {"==", "!="} or node.has_error:
            continue
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        if left is None or right is None:
            continue
        literal = [s for s in (left, right) if s.type in {"string_literal", "concatenated_string"}]
        others = [s for s in (left, right) if s not in literal]
        if len(literal) == 2:
            continue
        if literal:
            other = others[0]
            if text(other).strip() in buffers.NULLS:
                continue
            if not ((ctx.language == "c" and other.type in {"identifier", "field_expression", "subscript_expression",
                                                            "pointer_expression"})
                    or _stringish(symbols, other, ctx.language)):
                continue
            if other.type == "subscript_expression" and not _row_of_2d(symbols, other):
                continue  # `s[i] == "x"` on a 1D array compares a char with a pointer: a different bug
        elif not (_char_array(symbols, left) and _char_array(symbols, right)):
            continue  # a pointer compared with an array may legitimately point into it (`end == buffer`)
        a, b = _evidence(left), _evidence(right)
        op = buffers.operator_of(node)
        yield ctx.finding(
            spec, node, severity=Severity.HIGH,
            message=f"`{a} {op} {b}` compares the addresses of two strings, not their text, so it is "
                    f"{'almost always false' if op == '==' else 'almost always true'}.",
            suggestion=f"Use `strcmp({a}, {b}) {op} 0` (from `<string.h>`).", confidence=0.95,
            evidence=_evidence(node))


def _char_array(symbols: Symbols, node: Node) -> bool:
    if node.type != "identifier":
        return False
    var = symbols.lookup(text(node), node)
    return var is not None and var.is_char and not var.pointer and len(var.dims) == 1


def _row_of_2d(symbols: Symbols, node: Node) -> bool:
    base, indices = subscript_chain(node)
    if base is None or base.type != "identifier":
        return False
    var = symbols.lookup(text(base), node)
    return var is not None and var.is_char and not var.pointer and len(var.dims) == len(indices) + 1


# --------------------------------------------------------------------------------------------- CS051

_CONSTANTS = {"number_literal", "char_literal", "true", "false", "null"}


@implements("CS051", *C_FAMILY)
def assignment_in_condition(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type not in {"if_statement", "while_statement", "for_statement", "do_statement"} or node.has_error:
            continue
        cond = node.child_by_field_name("condition")
        if cond is None:
            continue
        if cond.type == "parenthesized_expression" or cond.type == "condition_clause":
            inner = [c for c in cond.named_children if c.type != "comment"]
            if len(inner) != 1:
                continue
            cond = inner[0]
        if cond.type != "assignment_expression" or buffers.operator_of(cond) != "=":
            continue
        left, right = cond.child_by_field_name("left"), cond.child_by_field_name("right")
        if left is None or right is None or (right.type not in _CONSTANTS and text(right) not in buffers.NULLS):
            continue
        value = text(right)
        always = "always false" if value in {"0", "'\\0'", "false", "NULL", "nullptr"} else "always true"
        yield ctx.finding(
            spec, cond, severity=Severity.HIGH,
            message=f"`{_evidence(cond)}` stores {value} in `{text(left)}` instead of comparing, so the condition is "
                    f"{always}.",
            suggestion=f"Compare with `==`: `{text(left)} == {value}`.", confidence=0.9, evidence=_evidence(node)
            if node.type != "if_statement" else ctx.snippet(node, 1))


# --------------------------------------------------------------------------------------------- CS052

def _is_int_expr(symbols: Symbols, node: Node) -> bool:
    node = node.named_children[0] if node.type == "parenthesized_expression" and len(node.named_children) == 1 \
        else node
    if node.type == "number_literal":
        raw = text(node).lower()
        return not any(c in raw for c in ".e") or (raw.startswith("0x") and "p" not in raw and "." not in raw)
    if node.type == "char_literal":
        return True
    if node.type == "identifier":
        var = symbols.lookup(text(node), node)
        return var is not None and var.scalar and var.is_integer
    if node.type == "subscript_expression":
        base, indices = subscript_chain(node)
        if base is None or base.type != "identifier":
            return False
        var = symbols.lookup(text(base), node)
        return var is not None and not var.pointer and len(var.dims) == len(indices) and var.is_integer
    if node.type == "binary_expression" and buffers.operator_of(node) in {"+", "-", "*", "%", "/"}:
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        return left is not None and right is not None and _is_int_expr(symbols, left) and _is_int_expr(symbols, right)
    return False


def _float_target(symbols: Symbols, node: Node) -> tuple[str, Node] | None:
    """(description, the division) when `node` stores or returns a division into a floating type."""
    parent = node.parent
    if parent is None:
        return None
    if parent.type == "init_declarator" and parent.child_by_field_name("value") == node:
        name = syntax.declared_name(parent.child_by_field_name("declarator"))
        var = symbols.lookup(text(name), name) if name is not None else None
        if var is not None and var.scalar and var.is_float:
            return f"`{var.name}` ({var.type})", node
    if parent.type == "assignment_expression" and parent.child_by_field_name("right") == node and \
            buffers.operator_of(parent) == "=":
        left = parent.child_by_field_name("left")
        var = symbols.lookup(text(left), left) if left is not None and left.type == "identifier" else None
        if var is not None and var.scalar and var.is_float:
            return f"`{var.name}` ({var.type})", node
    if parent.type == "return_statement":
        func = buffers.enclosing_function(parent)
        type_ = func.child_by_field_name("type") if func is not None else None
        declarator = func.child_by_field_name("declarator") if func is not None else None
        if type_ is not None and text(type_) in {"float", "double"} and declarator is not None and \
                declarator.type == "function_declarator":
            name, _ = syntax.function_name(func)
            return f"the {text(type_)} result of `{name}`", node
    return None


@implements("CS052", *C_FAMILY)
def integer_division(ctx: TreeRuleContext, spec: RuleSpec):
    symbols = Symbols(ctx.root)
    for node in syntax.walk(ctx.root):
        if node.type != "binary_expression" or buffers.operator_of(node) != "/" or node.has_error:
            continue
        target = _float_target(symbols, buffers.unparen(node))
        if target is None:
            continue
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        if left is None or right is None or not (_is_int_expr(symbols, left) and _is_int_expr(symbols, right)):
            continue
        what, _ = target
        yield ctx.finding(
            spec, node, severity=Severity.MEDIUM,
            message=f"`{_evidence(node)}` divides two integers, so the fraction is dropped before the result goes "
                    f"into {what}.",
            suggestion=f"Make one side floating-point first: `(double){_evidence(left)} / {_evidence(right)}`.",
            confidence=0.8, evidence=_evidence(node.parent if node.parent is not None else node))


# --------------------------------------------------------------------------------------------- CS053

def _empty(statement: Node | None) -> bool:
    return statement is not None and statement.type == "expression_statement" and not statement.named_children


@implements("CS053", *C_FAMILY)
def empty_statement_body(ctx: TreeRuleContext, spec: RuleSpec):
    for node in syntax.walk(ctx.root):
        if node.type not in {"if_statement", "for_statement", "while_statement"} or node.has_error:
            continue
        body = node.child_by_field_name("consequence" if node.type == "if_statement" else "body")
        if not _empty(body):
            continue
        if node.type == "if_statement" and node.child_by_field_name("alternative") is not None:
            continue
        following = node.next_named_sibling
        while following is not None and following.type == "comment":
            following = following.next_named_sibling
        if node.type != "if_statement" and (following is None or following.type != "compound_statement"):
            continue  # `while (*p++);` alone is a deliberate empty loop
        keyword = {"if_statement": "if", "for_statement": "for", "while_statement": "while"}[node.type]
        if following is not None and following.type == "compound_statement":
            message = (f"The `;` right after `{keyword} (...)` is the whole body, so the block on line "
                       f"{line_of(following)} runs {'once, after the loop' if keyword != 'if' else 'every time'}.")
        else:
            message = "The `;` right after `if (...)` is the whole body: the condition controls nothing."
        yield ctx.finding(
            spec, body, severity=Severity.HIGH, message=message,
            suggestion="Remove the `;` so the next statement or block becomes the body.", confidence=0.9,
            evidence=ctx.snippet(node, 1))


# --------------------------------------------------------------------------------------------- CS054

_TERMINATORS = syntax.TERMINATOR_TYPES
_NORETURN = {"exit", "abort", "_Exit", "quick_exit", "longjmp", "assert"}


def _ends_flow(statement: Node) -> bool:
    if statement.type in _TERMINATORS:
        return True
    if statement.type == "compound_statement":
        inner = [c for c in statement.named_children if c.type != "comment"]
        return bool(inner) and _ends_flow(inner[-1])
    if statement.type == "expression_statement":
        expr = statement.named_children[0] if statement.named_children else None
        return expr is not None and expr.type == "call_expression" and syntax.call_name(expr) in _NORETURN
    if statement.type == "if_statement":
        alt = statement.child_by_field_name("alternative")
        cons = statement.child_by_field_name("consequence")
        if alt is None or cons is None:
            return False
        alt_body = next((c for c in alt.named_children if c.type != "comment"), None)
        return _ends_flow(cons) and alt_body is not None and _ends_flow(alt_body)
    return False


@implements("CS054", *C_FAMILY)
def switch_fallthrough(ctx: TreeRuleContext, spec: RuleSpec):
    for switch in syntax.walk(ctx.root):
        if switch.type != "switch_statement" or switch.has_error:
            continue
        body = switch.child_by_field_name("body")
        if body is None:
            continue
        cases = [c for c in body.named_children if c.type == "case_statement"]
        for case, following in pairwise(cases):
            statements = [s for s in syntax.statements(case) if s.type != "comment"]
            if not statements:
                continue  # `case 1: case 2:` groups labels on purpose
            between = ctx.source.encode()[case.start_byte:following.start_byte].decode("utf-8", "replace").lower()
            if re.search(r"^\s*#", between, re.M):
                continue  # `#if` inside a case: the parser may have filed its `break` elsewhere
            if "fall" in between or "[[fallthrough]]" in between or "__attribute__((fallthrough))" in between:
                continue
            if any(n.type.startswith("preproc") or n.type in {"labeled_statement", "ERROR", "goto_statement"}
                   for s in statements for n in [s, *syntax.walk(s)]):
                continue  # `#if` branches and jump labels: the grammar's view of the case is not reliable
            last = statements[-1]
            if _ends_flow(last):
                continue
            if any(s.type in {"if_statement", "for_statement", "while_statement", "do_statement", "switch_statement"}
                   and any(n.type in {"break_statement", "return_statement", "goto_statement"}
                           for n in syntax.walk(s)) for s in statements):
                continue  # a branch that leaves on some paths: too subtle to claim
            label = _case_label(case)
            yield ctx.finding(
                spec, case, severity=Severity.MEDIUM,
                message=f"`{label}` has no `break`, so after its code it also runs `{_case_label(following)}` "
                        f"(line {line_of(following)}).",
                suggestion="Add `break;` at the end of the case. If falling through is intended, say so with a "
                           "`/* fall through */` comment.", confidence=0.8, evidence=ctx.snippet(case, 1))


def _case_label(case: Node) -> str:
    value = case.child_by_field_name("value")
    return f"case {_evidence(value)}:" if value is not None else "default:"


# --------------------------------------------------------------------------------------------- CS055

@implements("CS055", *C_FAMILY)
def use_after_free(ctx: TreeRuleContext, spec: RuleSpec):
    for func in _functions(ctx):
        if _has_goto(func):
            continue
        for stmt in syntax.walk(func):
            if stmt.type != "expression_statement" or not stmt.named_children:
                continue
            call = stmt.named_children[0]
            if call.type != "call_expression" or syntax.call_name(call) != "free":
                continue
            args = syntax.arguments(call)
            if len(args) != 1 or args[0].type != "identifier":
                continue
            name = text(args[0])
            block = stmt.parent
            if block is None or block.type != "compound_statement":
                continue
            later = [s for s in block.named_children if s.start_byte > stmt.end_byte]
            first = next((n for s in later for n in [s, *syntax.walk(s)]
                          if n.type == "identifier" and text(n) == name), None)
            if first is None or _in_sizeof(first, block):
                continue
            outer = buffers.unparen(first)
            parent = outer.parent
            if parent is None or buffers.is_test(first):
                continue
            if parent.type == "assignment_expression" and parent.child_by_field_name("left") == outer and \
                    buffers.operator_of(parent) == "=":
                right = parent.child_by_field_name("right")
                if right is None or not any(n.type == "identifier" and text(n) == name
                                             for n in [right, *syntax.walk(right)]):
                    continue  # `p = NULL;` / `p = malloc(...)`: a new value
                use = right
            else:
                use = parent
            twice = parent.type == "argument_list" and parent.parent is not None and \
                syntax.call_name(parent.parent) == "free"
            yield ctx.finding(
                spec, first, severity=Severity.HIGH,
                message=(f"`{name}` is freed twice (lines {line_of(call)} and {line_of(first)}), which corrupts the "
                         "heap." if twice else
                         f"`{name}` is used on line {line_of(first)} (`{_evidence(use)}`) after `free({name})` on "
                         f"line {line_of(call)}: that memory no longer belongs to the program."),
                suggestion=(f"Use `{name}` before freeing it, or keep what you still need first (for a list: "
                            f"`next = {name}->next; free({name}); {name} = next;`). Setting `{name} = NULL;` right "
                            "after `free` turns later mistakes into a clear crash."),
                confidence=0.9, evidence=_evidence(use))


# --------------------------------------------------------------------------------------------- CS056 / CS057

@implements("CS056", "c")
def void_main(ctx: TreeRuleContext, spec: RuleSpec):
    for func in ctx.root.named_children:
        if func.type != "function_definition":
            continue
        name, _ = syntax.function_name(func)
        type_ = func.child_by_field_name("type")
        if name == "main" and type_ is not None and text(type_) == "void":
            yield ctx.finding(
                spec, type_, severity=Severity.LOW,
                message="`main` is declared `void`; standard C requires `int main`, and the exit status the "
                        "system reads is then undefined.",
                suggestion="Write `int main(void)` and end with `return 0;`.", confidence=0.95,
                evidence=ctx.snippet(func, 1))


@implements("CS057", *C_FAMILY)
def fflush_stdin(ctx: TreeRuleContext, spec: RuleSpec):
    for call, name in buffers.named_calls(ctx):
        args = syntax.arguments(call)
        if name == "fflush" and len(args) == 1 and text(args[0]).strip() == "stdin":
            yield ctx.finding(
                spec, call, severity=Severity.MEDIUM,
                message="`fflush(stdin)` is undefined behaviour: `fflush` is only for output streams. It works on "
                        "Windows by accident and does nothing on Linux or macOS.",
                suggestion="To skip the rest of the input line: `int c; while ((c = getchar()) != '\\n' && c != EOF) "
                           "{}`. To skip the newline before a `%c`, put a space in the format: `scanf(\" %c\", &ch)`.",
                confidence=0.9, evidence=_evidence(call))
