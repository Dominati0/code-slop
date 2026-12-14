"""Good practices in C and C++ that can be verified from the file alone.

Every check is conservative: it reports a strength only when the evidence is visible (a buffer's declared
size, a NULL test that comes before any other use). When the evidence is not in the file, for example a
buffer that arrives as a pointer parameter, nothing is claimed either way.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..cfamily import buffers, syntax
from ..cfamily.buffers import ArraySize
from ..cfamily.syntax import Node, text
from ..models import Strength
from ..treesitter.nodes import line_of, location_of
from . import StrengthSpec, check

if TYPE_CHECKING:
    from ..treesitter.context import TreeRuleContext

C_FAMILY = ("c", "cpp")


def _strength(ctx: TreeRuleContext, spec: StrengthSpec, node: Node, message: str) -> Strength:
    return Strength(check_id=spec.check_id, name=spec.name, message=message, location=location_of(node),
                    evidence=ctx.snippet(node, 1), symbol=ctx.enclosing_symbol(node))


# --------------------------------------------------------------------------------------------- checks

@check("GP001", "bounded-scanf",
       "Every `%s` / `%[` conversion of a `scanf`-family call has a width, and the width leaves room for the "
       "terminating `\\0` in the declared buffer.", *C_FAMILY)
def bounded_scanf(ctx: TreeRuleContext, spec: StrengthSpec):
    defines = buffers.numeric_defines(ctx.root)
    for call, name in buffers.named_calls(ctx):
        if name not in buffers.SCANF_FORMAT_ARG:
            continue
        args = syntax.arguments(call)
        index = buffers.SCANF_FORMAT_ARG[name]
        if len(args) <= index or args[index].type != "string_literal" or not text(args[index]).startswith('"'):
            continue
        fmt = text(args[index])[1:-1]
        position, strings, ok = index + 1, [], True
        for match in buffers.CONVERSION.finditer(fmt):
            suppressed, width, conversion = match.groups()
            if conversion is None:  # "%%"
                continue
            if suppressed:  # `%*s` reads and discards: nothing is written
                continue
            if conversion == "s" or conversion.startswith("["):
                if width is None:
                    ok = False  # one unbounded string conversion spoils the call
                    break
                dest = args[position] if position < len(args) else None
                size = (buffers.array_size(ctx, text(dest), call, defines)
                        if dest is not None and dest.type == "identifier" else None)
                if size is not None and size.value is not None and int(width) > size.value - 1:
                    ok = False  # the width overflows the buffer
                    break
                strings.append((int(width), text(dest) if dest is not None else "?", size))
            position += 1
        if not ok or not strings:
            continue
        verified = [f"`{dest}[{size.text}]`" for width, dest, size in strings if size and size.value is not None]
        widths = ", ".join(f"%{w}s" for w, _, _ in strings)
        if len(verified) == len(strings):
            message = (f"`{name}` reads at most {_join(w for w, _, _ in strings)} characters into "
                       f"{_join(verified)}, leaving room for the terminating `\\0`: the input cannot overflow it.")
        else:
            message = (f"`{name}` limits every string it reads ({widths}), so long input cannot run past the "
                       "buffer as long as the buffer holds width + 1 bytes.")
        yield _strength(ctx, spec, call, message)


def _join(items) -> str:
    items = [str(i) for i in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


@check("GP002", "sized-buffer-call",
       "`fgets` / `snprintf` receive a size that matches the destination buffer (`sizeof buf` or a constant no "
       "larger than its declared size).", *C_FAMILY)
def sized_buffer_call(ctx: TreeRuleContext, spec: StrengthSpec):
    defines = buffers.numeric_defines(ctx.root)
    for call, name in buffers.named_calls(ctx):
        if name not in buffers.SIZED_CALLS:
            continue
        buf_index, size_index = buffers.SIZED_CALLS[name]
        args = syntax.arguments(call)
        if len(args) <= size_index or args[buf_index].type != "identifier":
            continue
        buf, size_arg = text(args[buf_index]), args[size_index]
        declared = buffers.array_size(ctx, buf, call, defines)
        if declared is None:
            continue  # a pointer: `sizeof buf` would be the pointer's size, so nothing is claimed
        match = buffers.SIZEOF_NAME.fullmatch(text(size_arg).strip())
        if size_arg.type == "sizeof_expression" and match and match.group(1) == buf:
            yield _strength(ctx, spec, call, f"`{name}` is given `{text(size_arg)}`, so the limit always matches "
                                             f"`{buf}[{declared.text}]`, even if the array is resized later.")
            continue
        limit = buffers.const_value(size_arg, defines)
        if text(size_arg).strip() == declared.text or (
                limit is not None and declared.value is not None and limit <= declared.value):
            yield _strength(ctx, spec, call, f"`{name}` is limited to {text(size_arg)} bytes, which fits "
                                             f"`{buf}[{declared.text}]`.")


@check("GP003", "checked-result",
       "The result of an allocation, `fopen` or `scanf` is tested before it is used, so failure is handled.",
       *C_FAMILY)
def checked_result(ctx: TreeRuleContext, spec: StrengthSpec):
    for call, name in buffers.named_calls(ctx):
        if name in buffers.SCANF_FORMAT_ARG:
            outer = buffers.unparen(call)
            parent = outer.parent
            compared = parent is not None and parent.type == "binary_expression" and \
                buffers.operator_of(parent) in buffers.COMPARISONS
            if compared:
                yield _strength(ctx, spec, call, f"The return value of `{name}` is checked "
                                                 f"(`{text(parent).replace(text(outer), name + '(...)')}`), so "
                                                 "invalid or missing input is detected.")
            elif buffers.is_test(call):
                yield _strength(ctx, spec, call, f"The return value of `{name}` is tested, so invalid or "
                                                 "missing input is detected.")
            continue
        if name not in buffers.ALLOCATORS:
            continue
        target, holder = buffers.assigned_name(call)
        if target is None:
            continue
        if name == "realloc" and any(text(a) == target for a in syntax.arguments(call)):
            continue  # `p = realloc(p, n)` loses the old block on failure even when checked
        what = "a missing or unreadable file is handled" if "open" in name or name == "tmpfile" else \
            "an allocation failure is handled"
        if holder is not None and buffers.is_test(holder):  # `if ((p = malloc(n)) == NULL)`
            yield _strength(ctx, spec, call, f"`{target}` from `{name}` is checked for NULL right where it is "
                                             f"assigned, so {what}.")
            continue
        func = buffers.enclosing_function(call)
        if func is None:
            continue
        first_use = next((n for n in syntax.walk(func) if n.type == "identifier" and text(n) == target
                          and n.start_byte >= call.end_byte), None)
        if first_use is not None and buffers.is_test(first_use):
            yield _strength(ctx, spec, call, f"`{target}` from `{name}` is checked for NULL on line "
                                             f"{line_of(first_use)} before it is used, so {what}.")


@check("GP004", "const-pointer-parameter",
       "A pointer or reference parameter is declared `const`, so the function promises not to modify the "
       "caller's data.", *C_FAMILY)
def const_pointer_parameter(ctx: TreeRuleContext, spec: StrengthSpec):
    for info in ctx.functions:
        if info.node.type != "function_definition" or info.node.has_error:
            continue
        pointers, references = [], []
        first = None
        for param in syntax.parameters(info.node):
            if param.type != "parameter_declaration":
                continue
            const = any(c.type == "type_qualifier" and text(c) == "const" for c in param.children)
            declarator = param.child_by_field_name("declarator")
            name = syntax.parameter_name(param)
            if not const or declarator is None or name is None:
                continue
            if declarator.type == "pointer_declarator":
                pointers.append(name)
            elif declarator.type == "reference_declarator":
                references.append(name)
            else:
                continue
            first = first or param
        if first is None:
            continue
        parts = []
        if pointers:
            kind = "is a pointer" if len(pointers) == 1 else "are pointers"
            parts.append(f"{_join(f'`{n}`' for n in pointers)} {kind} to const")
        if references:
            parts.append(f"{_join(f'`{n}`' for n in references)} {'is' if len(references) == 1 else 'are'} "
                         "passed by const reference (no copy)")
        yield _strength(ctx, spec, first, f"{'; '.join(parts)}: `{info.name}` promises not to "
                                          "change the caller's data.")


@check("GP005", "bounded-index-loop",
       "A counting `for` loop stops at the declared size of every array it indexes with its counter.", *C_FAMILY)
def bounded_index_loop(ctx: TreeRuleContext, spec: StrengthSpec):
    defines = buffers.numeric_defines(ctx.root)
    for loop in syntax.walk(ctx.root):
        if loop.type != "for_statement" or loop.has_error:
            continue
        counter = _counter(loop)
        condition = loop.child_by_field_name("condition")
        body = loop.child_by_field_name("body")
        if counter is None or condition is None or body is None:
            continue
        if condition.type != "binary_expression" or buffers.operator_of(condition) != "<":
            continue
        left, bound = condition.child_by_field_name("left"), condition.child_by_field_name("right")
        if left is None or bound is None or text(left) != counter:
            continue
        if _writes(body, counter):
            continue
        arrays = sorted({text(arg) for node in syntax.walk(body) if node.type == "subscript_expression"
                         for arg, index in [_subscript(node)] if arg is not None and arg.type == "identifier"
                         and index is not None and text(index).strip() == counter})
        checked = []
        for array in arrays:
            size = buffers.array_size(ctx, array, loop, defines)
            if size is None:
                continue
            if not _bound_fits(bound, array, size, defines):
                checked = []
                break
            checked.append((array, size))
        if checked:
            names = _join(f"`{a}[{counter}]`" for a, _ in checked)
            sizes = _join(f"`{a}[{s.text}]`" for a, s in checked)
            exact = all(text(bound).strip() == s.text or buffers.const_value(bound, defines) == s.value
                        or buffers.SIZEOF_COUNT.fullmatch(text(bound).strip()) for _, s in checked)
            relation = "the size of" if exact else "which fits"
            yield _strength(ctx, spec, condition, f"The loop stops before `{text(bound)}`, {relation} {sizes}, so "
                                                  f"{names} stays in bounds.")


def _counter(loop: Node) -> str | None:
    """`i` for loops that start `i` at 0 and step it by one: `for (int i = 0; ...; i++)`."""
    init, update = loop.child_by_field_name("initializer"), loop.child_by_field_name("update")
    if init is None or update is None:
        return None
    name = None
    if init.type == "declaration":
        decls = init.children_by_field_name("declarator")
        if len(decls) == 1 and decls[0].type == "init_declarator":
            ident, value = decls[0].child_by_field_name("declarator"), decls[0].child_by_field_name("value")
            if ident is not None and ident.type == "identifier" and value is not None and text(value) == "0":
                name = text(ident)
    elif init.type == "assignment_expression":
        left, right = init.child_by_field_name("left"), init.child_by_field_name("right")
        if left is not None and left.type == "identifier" and right is not None and text(right) == "0":
            name = text(left)
    if name is None:
        return None
    step = text(update).replace(" ", "")
    return name if step in {f"{name}++", f"++{name}", f"{name}+=1", f"{name}={name}+1"} else None


def _writes(body: Node, name: str) -> bool:
    for node in syntax.walk(body):
        if node.type in {"assignment_expression", "update_expression"}:
            target = node.child_by_field_name("left") or node.child_by_field_name("argument")
            if target is not None and text(target) == name:
                return True
        if node.type == "pointer_expression" and buffers.operator_of(node) == "&":
            arg = node.child_by_field_name("argument")
            if arg is not None and text(arg) == name:
                return True  # its address escapes
    return False


def _subscript(node: Node) -> tuple[Node | None, Node | None]:
    arg = node.child_by_field_name("argument")
    index = node.child_by_field_name("index")
    if index is None:  # C++ grammar: `subscript_argument_list`
        indices = node.child_by_field_name("indices")
        if indices is not None and len(indices.named_children) == 1:
            index = indices.named_children[0]
    return arg, index


def _bound_fits(bound: Node, array: str, size: ArraySize, defines: dict[str, int]) -> bool:
    raw = text(bound).strip()
    if raw == size.text:
        return True
    count = buffers.SIZEOF_COUNT.fullmatch(raw)
    if count and count.group(1) == array:
        return True
    limit = buffers.const_value(bound, defines)
    return limit is not None and size.value is not None and limit <= size.value


# ── Lab practices: the good side of CS045, CS047 and CS055 ─────────────────────────────────────────────────

_RELEASE = {"malloc": "free", "calloc": "free", "realloc": "free", "strdup": "free", "strndup": "free",
            "fopen": "fclose", "tmpfile": "fclose"}


@check("GP006", "released-resource",
       "Memory from `malloc` / `calloc` / `strdup`, or a file from `fopen`, is released in the same function "
       "with `free` / `fclose`.", *C_FAMILY)
def released_resource(ctx: TreeRuleContext, spec: StrengthSpec):
    for call, name in buffers.named_calls(ctx):
        release = _RELEASE.get(name)
        if release is None:
            continue
        target, _ = buffers.assigned_name(call)
        func = buffers.enclosing_function(call)
        if target is None or func is None:
            continue
        freed = next((c for c in syntax.walk(func) if c.type == "call_expression" and c.start_byte > call.end_byte
                      and syntax.call_name(c) == release and [text(a) for a in syntax.arguments(c)] == [target]),
                     None)
        if freed is not None:
            what = "file" if release == "fclose" else "memory"
            yield _strength(ctx, spec, call, f"The {what} from `{name}` in `{target}` is released with "
                                             f"`{release}({target})` on line {line_of(freed)}.")


@check("GP007", "initialized-accumulator",
       "A local counter, sum or counting array is given a starting value (`int sum = 0;`, `int cnt[26] = {0};`) "
       "before a loop adds to it.", *C_FAMILY)
def initialized_accumulator(ctx: TreeRuleContext, spec: StrengthSpec):
    from ..cfamily.symbols import Symbols

    symbols = Symbols(ctx.root)
    for func in syntax.walk(ctx.root):
        if func.type != "function_definition" or syntax.body_of(func) is None:
            continue
        for name, decls in symbols.of_function(func).items():
            if len(decls) != 1:
                continue
            var = decls[0]
            if var.param or var.init is None or var.pointer or not var.primitive or var.storage == "static":
                continue
            first = next((n for n in syntax.walk(func) if n.type == "identifier" and text(n) == name
                          and n.start_byte >= var.declaration.end_byte), None)
            if first is None:
                continue
            node = first
            if var.dims:
                while node.parent is not None and node.parent.type == "subscript_expression" and \
                        node.parent.child_by_field_name("argument") == node:
                    node = node.parent
            parent = buffers.unparen(node).parent
            accumulates = parent is not None and (
                parent.type == "update_expression"
                or (parent.type == "assignment_expression" and buffers.operator_of(parent) not in {"=", None}
                    and parent.child_by_field_name("left") == buffers.unparen(node)))
            loop = syntax.enclosing(parent, syntax.LOOP_TYPES) if accumulates else None
            if loop is None:
                continue
            # Name the outermost loop of the function: the one the starting value comes before.
            while (outer := syntax.enclosing(loop, syntax.LOOP_TYPES)) is not None and \
                    syntax.enclosing(outer, {"function_definition"}) == func:
                loop = outer
            start = " ".join(text(var.init).split())
            yield _strength(ctx, spec, var.declaration,
                            f"`{name}` starts at `{start}` before the loop on line {line_of(loop)} adds to it, so "
                            "the result does not depend on leftover memory.")


@check("GP008", "pointer-reset-after-free",
       "`free(p);` is followed by `p = NULL;`, so a later use fails clearly instead of reading freed memory.",
       *C_FAMILY)
def pointer_reset_after_free(ctx: TreeRuleContext, spec: StrengthSpec):
    for call, name in buffers.named_calls(ctx):
        if name != "free" or call.parent is None or call.parent.type != "expression_statement":
            continue
        args = syntax.arguments(call)
        if len(args) != 1:
            continue
        target = text(args[0]).replace(" ", "")
        following = call.parent.next_named_sibling
        while following is not None and following.type == "comment":
            following = following.next_named_sibling
        if following is None or following.type != "expression_statement" or not following.named_children:
            continue
        assign = following.named_children[0]
        if assign.type != "assignment_expression" or buffers.operator_of(assign) != "=":
            continue
        left, right = assign.child_by_field_name("left"), assign.child_by_field_name("right")
        if left is not None and right is not None and text(left).replace(" ", "") == target and \
                text(right).replace(" ", "") in {n.replace(" ", "") for n in buffers.NULLS}:
            yield _strength(ctx, spec, call, f"`{text(args[0])}` is set to `{text(right)}` right after `free`, so "
                                             "it can never be used or freed again by mistake.")
