"""Conservative complexity estimation for Java: the shared estimator with the Java library's costs.

Costs follow the documented complexity of the JDK collections: ``ArrayList`` get / set / add are O(1) and
contains / indexOf / remove are O(n); ``HashMap`` / ``HashSet`` operations are O(1); ``TreeMap`` /
``TreeSet`` and ``PriorityQueue`` insertions and removals are O(log n); ``LinkedList.get`` is O(n);
``Arrays.sort`` / ``Collections.sort`` / ``List.sort`` are O(n log n). A collection's kind is read from its
declared type (`List<T> xs`, `new HashSet<>()`); a call on a value whose kind is unknown, or to a method or
constructor outside the file, is unknown. String length is not modelled, as for Python.
"""

from __future__ import annotations

from dataclasses import replace

from ..complexity import CONST, LINEAR, NLOGN, Order
from ..treesitter import loops
from ..treesitter.estimate import Cost, EstimateContext, EstimatorSyntax, TreeEstimator, short
from . import syntax
from .syntax import Node, text

LOG: Order = loops.LOG

_SIZE_METHODS = {"size", "length"}

LOOP_SYNTAX = loops.LoopSyntax(
    update_field="update",
    init_field="init",
    declaration_types=frozenset({"local_variable_declaration"}),
    declarator_type="variable_declarator",
    declarator_name_field="name",
    compound_assignment_types=frozenset({"assignment_expression"}),
    number_types=frozenset({"decimal_integer_literal", "hex_integer_literal", "octal_integer_literal",
                            "binary_integer_literal"}),
    member_types=frozenset({"field_access"}),
    member_property_field="field",
    size_properties=frozenset({"length"}),
    plain_member_parts=frozenset({"identifier", "field_access", "this"}),
    size_call=lambda node: syntax.method_name(node) in _SIZE_METHODS and not syntax.arguments(node)
    and syntax.receiver(node) is not None,
    constant_types=frozenset({"character_literal"}),
    cast_types=frozenset({"cast_expression"}),
    call_types=frozenset({"method_invocation"}),
)

#: Collection kinds by declared type name.
_KINDS = {
    **dict.fromkeys(("List", "ArrayList", "Vector", "AbstractList", "CopyOnWriteArrayList"), "list"),
    "LinkedList": "linkedlist",
    **dict.fromkeys(("Set", "HashSet", "LinkedHashSet", "Map", "HashMap", "LinkedHashMap", "ConcurrentHashMap",
                     "EnumMap", "EnumSet", "Hashtable", "IdentityHashMap", "WeakHashMap"), "hash"),
    **dict.fromkeys(("TreeSet", "TreeMap", "SortedSet", "SortedMap", "NavigableSet", "NavigableMap"), "tree"),
    **dict.fromkeys(("Queue", "Deque", "ArrayDeque", "Stack"), "deque"),
    "PriorityQueue": "heap",
    "String": "string",
    **dict.fromkeys(("StringBuilder", "StringBuffer"), "builder"),
    "[]": "array",
    **dict.fromkeys(("Iterator", "ListIterator", "Scanner", "BufferedReader", "Stream", "IntStream",
                     "Enumeration"), "iterator"),
}

_HASH_OPS = {"add", "contains", "remove", "get", "put", "containsKey", "getOrDefault", "putIfAbsent", "size",
             "isEmpty", "keySet", "values", "entrySet", "replace"}
_LIST_CONST = {"get", "set", "size", "isEmpty", "add", "getFirst", "getLast", "removeLast", "iterator",
               "listIterator", "stream"}
_LIST_LINEAR = {"contains", "indexOf", "lastIndexOf", "remove", "removeFirst", "addAll", "removeAll", "retainAll",
                "containsAll", "toArray", "clear", "equals", "hashCode", "toString",
                "addFirst"}
_DEQUE_CONST = {"push", "pop", "peek", "poll", "offer", "add", "addFirst", "addLast", "offerFirst", "offerLast",
                "pollFirst", "pollLast", "peekFirst", "peekLast", "removeFirst", "removeLast", "getFirst", "getLast",
                "element", "size", "isEmpty", "empty"}
_HEAP_LOG = {"add", "offer", "poll"}
#: Methods whose cost does not depend on n whatever the receiver (string length is not modelled).
_ANY_CONST = {"equals", "hashCode", "toString", "getClass", "println", "print", "printf", "format", "length",
              "charAt", "isEmpty", "compareTo", "compare", "intValue", "longValue", "doubleValue", "booleanValue",
              "ordinal", "name", "getMessage", "close", "flush", "next", "hasNext", "nextInt", "nextLine",
              "nextDouble", "nextLong", "readLine", "getKey", "getValue"}
_STRING_CONST = {"substring", "indexOf", "contains", "startsWith", "endsWith", "trim", "strip", "toLowerCase",
                 "toUpperCase", "replace", "split", "toCharArray", "chars", "equalsIgnoreCase", "matches",
                 "repeat", "concat", "lastIndexOf", "isBlank", "codePointAt", "lines", "intern"}
_BUILDER_CONST = {"append", "insert", "reverse", "setLength", "deleteCharAt", "setCharAt", "delete", "capacity"}
_STATIC_CONST = {
    "Math": None, "StrictMath": None, "Integer": None, "Long": None, "Double": None, "Float": None, "Short": None,
    "Byte": None, "Character": None, "Boolean": None, "Objects": None, "Thread": {"sleep", "currentThread"},
    "String": {"valueOf", "format"}, "System": {"currentTimeMillis", "nanoTime", "exit", "getProperty", "getenv",
                                                "lineSeparator", "identityHashCode"},
    "Optional": None, "Duration": None, "Instant": None, "LocalDate": None, "UUID": None,
}
_STATIC_LINEAR = {("Arrays", "fill"), ("Arrays", "copyOf"), ("Arrays", "copyOfRange"), ("Arrays", "toString"),
                  ("Arrays", "equals"), ("Arrays", "hashCode"), ("Arrays", "asList"), ("System", "arraycopy"),
                  ("Collections", "reverse"), ("Collections", "max"), ("Collections", "min"),
                  ("Collections", "frequency"), ("Collections", "shuffle"),
                  ("String", "join"), ("List", "copyOf"), ("Set", "copyOf"), ("Map", "copyOf")}
_STATIC_NLOGN = {("Arrays", "sort"), ("Collections", "sort"), ("Arrays", "parallelSort")}
_STATIC_LOG = {("Arrays", "binarySearch"), ("Collections", "binarySearch")}
_STATIC_SMALL = {("List", "of"), ("Set", "of"), ("Map", "of"), ("Map", "entry"), ("Collections", "emptyList"),
                 ("Collections", "emptyMap"), ("Collections", "emptySet"), ("Collections", "singletonList"),
                 ("Collections", "unmodifiableList"), ("Collections", "unmodifiableMap"),
                 ("Collections", "unmodifiableSet"), ("Collections", "swap"), ("Map", "ofEntries")}
#: Methods whose result is a String (for chained calls).
_STRING_RESULTS = {"toString", "trim", "strip", "substring", "toLowerCase", "toUpperCase", "replace", "concat",
                   "repeat", "getMessage", "nextLine", "readLine", "valueOf", "format", "join"}
_GROWING = {"add", "put", "push", "offer", "addLast", "addFirst", "offerLast", "offerFirst", "append", "putIfAbsent",
            "computeIfAbsent", "merge", "insert"}
_SMALL_CONSTRUCTORS = {"Object", "Random", "Scanner", "StringBuilder", "StringBuffer", "AtomicInteger",
                       "AtomicLong", "AtomicBoolean", "ReentrantLock", "BufferedReader", "InputStreamReader",
                       "PrintWriter", "Thread", "Integer", "Long", "Double", "String"}


def kind_of_type(type_node: Node | None) -> str | None:
    return _KINDS.get(syntax.type_name(type_node) or "")


def _creation_kind(value: Node | None) -> str | None:
    if value is None:
        return None
    if value.type == "object_creation_expression":
        return kind_of_type(value.child_by_field_name("type"))
    if value.type in {"array_creation_expression", "array_initializer"}:
        return "array"
    if value.type == "string_literal":
        return "string"
    return None


def _class_body(func: Node) -> Node | None:
    return syntax.enclosing(func, syntax.CLASS_BODY_TYPES)


def declared_kinds(func: Node) -> dict[str, str]:
    """Kinds of the enclosing class's fields, the parameters and the locals (a declared type wins over `var`)."""
    kinds: dict[str, str] = {}
    body = _class_body(func)
    for member in body.named_children if body is not None else []:
        if member.type == "field_declaration":
            for decl in member.children_by_field_name("declarator"):
                kind = kind_of_type(member.child_by_field_name("type")) or _creation_kind(
                    decl.child_by_field_name("value"))
                if kind is not None:
                    kinds[text(decl.child_by_field_name("name"))] = kind
    for param in syntax.parameters(func):
        name, kind = syntax.parameter_name(param), kind_of_type(syntax.parameter_type(param))
        if param.type == "spread_parameter":
            kind = "array"
        if name and kind:
            kinds[name] = kind
    for node in syntax.walk(func):
        if node.type in {"local_variable_declaration", "enhanced_for_statement"} | {"resource"}:
            pairs = ([(d.child_by_field_name("name"), d.child_by_field_name("value"))
                      for d in node.children_by_field_name("declarator")]
                     if node.type == "local_variable_declaration" else
                     [(node.child_by_field_name("name"), node.child_by_field_name("value"))])
            for name, value in pairs:
                if name is None:
                    continue
                kind = kind_of_type(node.child_by_field_name("type")) or (
                    _creation_kind(value) if node.type != "enhanced_for_statement" else None)
                if kind is not None:
                    kinds[text(name)] = kind
    return kinds


def file_classes(root: Node) -> set[str]:
    return {text(n.child_by_field_name("name")) for n in syntax.walk(root) if n.type in syntax.CLASS_TYPES}


def constants(root: Node) -> set[str]:
    """`static final` fields initialised with a literal: `for (i = 0; i < SIZE; i++)` is then O(1)."""
    out = set()
    for node in syntax.walk(root):
        if node.type != "field_declaration":
            continue
        mods = next((c for c in node.named_children if c.type == "modifiers"), None)
        words = text(mods).split() if mods is not None else []
        if "static" not in words or "final" not in words:
            continue
        for decl in node.children_by_field_name("declarator"):
            value = decl.child_by_field_name("value")
            if value is not None and value.type in LOOP_SYNTAX.number_types | {"character_literal"}:
                out.add(text(decl.child_by_field_name("name")))
    return out


def _receiver_label(obj: Node | None) -> str:
    return short(obj) if obj is not None else "this"


def local_callee(call: Node, ctx: EstimateContext) -> tuple[str, str | None] | None:
    if call.type == "method_invocation":
        obj = syntax.receiver(call)
        name = syntax.method_name(call)
        if (obj is None or obj.type == "this") and name:
            return name, ctx.owner
        return None
    if call.type == "object_creation_expression":
        if any(c.type == "class_body" for c in call.named_children):
            return None
        name = syntax.type_name(call.child_by_field_name("type"))
        return (name, name) if name else None
    if call.type == "explicit_constructor_invocation":
        ctor = call.child_by_field_name("constructor")
        if ctor is not None and ctor.type == "this" and ctx.owner:
            return ctx.owner, ctx.owner
    return None


def _kind(obj: Node | None, ctx: EstimateContext) -> str | None:
    if obj is None:
        return None
    if obj.type == "field_access" and text(obj.child_by_field_name("object")) == "this":
        return ctx.kinds.get(text(obj.child_by_field_name("field")))
    if obj.type == "identifier":
        return ctx.kinds.get(text(obj))
    if obj.type == "string_literal":
        return "string"
    if obj.type == "method_invocation":  # a chain: `sb.append(a).append(b)`, `s.trim().toLowerCase()`
        method = syntax.method_name(obj)
        if method in _STRING_RESULTS:
            return "string"
        if method in _BUILDER_CONST and _kind(syntax.receiver(obj), ctx) == "builder":
            return "builder"
    return None


def _method_cost(kind: str | None, method: str, nargs: int) -> Cost | None:
    if kind == "list":
        if (method == "add" and nargs == 2) or method == "remove" or method in _LIST_LINEAR:
            return LINEAR
        if method == "sort":
            return NLOGN
        if method in _LIST_CONST:
            return CONST
    elif kind == "linkedlist":
        if method in {"get", "set", "contains", "indexOf", "lastIndexOf"}:
            return LINEAR
        if method in _DEQUE_CONST or method in {"size", "isEmpty", "add"}:
            return CONST
        if method in _LIST_LINEAR or method == "remove":
            return LINEAR
        if method == "sort":
            return NLOGN
    elif kind == "hash":
        if method in _HASH_OPS or method in {"computeIfAbsent", "computeIfPresent", "compute", "merge"}:
            return CONST
        if method in {"containsValue", "addAll", "putAll", "removeAll", "retainAll", "clear", "toString"}:
            return LINEAR
    elif kind == "tree":
        if method in {"size", "isEmpty", "keySet", "values", "entrySet", "comparator"}:
            return CONST
        if method in _HASH_OPS or method in {"first", "last", "firstKey", "lastKey", "floor", "ceiling", "higher",
                                             "lower", "floorKey", "ceilingKey", "pollFirst", "pollLast",
                                             "headMap", "tailMap", "headSet", "tailSet", "merge",
                                             "computeIfAbsent"}:
            return LOG
    elif kind == "deque":
        if method in _DEQUE_CONST or (method == "remove" and nargs == 0):
            return CONST
        if method in {"contains", "remove", "search", "clear", "toString"}:
            return LINEAR
    elif kind == "heap":
        if method in _HEAP_LOG or (method == "remove" and nargs == 0):
            return LOG
        if method in {"peek", "size", "isEmpty", "element"}:
            return CONST
        if method in {"contains", "remove", "toArray", "clear"}:
            return LINEAR
    elif kind == "string":
        if method in _STRING_CONST or method in _ANY_CONST:
            return CONST
    elif kind == "builder":
        if method in _BUILDER_CONST or method in _ANY_CONST:
            return CONST
    elif kind == "array":
        if method == "clone":
            return LINEAR
    elif kind == "iterator" and method in {"hasNext", "next", "nextInt", "nextLine", "nextDouble", "nextLong",
                                           "hasNextInt", "hasNextLine", "readLine", "close", "remove"}:
        return CONST
    if method in _ANY_CONST:
        return CONST
    return None


def call_cost(call: Node, ctx: EstimateContext, classes: frozenset[str] = frozenset()) -> Cost:
    if call.type == "explicit_constructor_invocation":
        return "calls the superclass constructor, whose cost is not visible to static analysis."
    if call.type == "object_creation_expression":
        name = syntax.type_name(call.child_by_field_name("type")) or "?"
        args = syntax.arguments(call)
        kind = _KINDS.get(name)
        if kind in {"list", "linkedlist", "hash", "tree", "deque", "heap"}:
            if not args or args[0].type in LOOP_SYNTAX.number_types or (len(args) == 1 and args[0].type in {
                    "identifier"} and ctx.kinds.get(text(args[0])) is None and name != "ArrayList"):
                return CONST
            return NLOGN if kind in {"tree", "heap"} and args else LINEAR
        if name in _SMALL_CONSTRUCTORS or name.endswith(("Exception", "Error")):
            return CONST
        if name in classes and not any(c.type == "class_body" for c in call.named_children):
            return CONST  # a class of this file without a constructor: only its field initialisers run
        return f"constructs `{name}`, whose constructor is not visible to static analysis."
    method = syntax.method_name(call) or "?"
    obj = syntax.receiver(call)
    nargs = len(syntax.arguments(call))
    if obj is not None and obj.type == "identifier" and text(obj)[:1].isupper() and _kind(obj, ctx) is None:
        cls = text(obj)
        pair = (cls, method)
        if pair in _STATIC_NLOGN:
            return NLOGN
        if pair in _STATIC_LOG:
            return LOG
        if pair in _STATIC_LINEAR:
            return LINEAR
        if pair in _STATIC_SMALL:
            return CONST
        if cls in _STATIC_CONST and (_STATIC_CONST[cls] is None or method in _STATIC_CONST[cls]):
            return CONST
        return f"calls `{cls}.{method}`, whose cost is not visible to static analysis."
    if obj is not None and obj.type == "field_access" and text(obj) in {"System.out", "System.err"}:
        return CONST
    cost = _method_cost(_kind(obj, ctx), method, nargs)
    if cost is not None:
        return cost
    if obj is None or obj.type == "this":
        return f"calls `{method}`, which is not defined in this file (inherited or overloaded)."
    return f"calls `{_receiver_label(obj)}.{method}` on a value whose type, and so cost, is not known."


def loop_kind(node: Node) -> str | None:
    if node.type == "for_statement":
        return "counted"
    if node.type == "enhanced_for_statement":
        return "each"
    if node.type in {"while_statement", "do_statement"}:
        return "unbounded"
    return None


def each_parts(loop: Node) -> tuple[list[str], Node | None]:
    name = loop.child_by_field_name("name")
    return ([text(name)] if name is not None else []), loop.child_by_field_name("value")


def iteration_cost(iterable: Node, ctx: EstimateContext) -> Cost:
    if iterable.type == "parenthesized_expression" and iterable.named_children:
        return iteration_cost(iterable.named_children[0], ctx)
    if iterable.type == "method_invocation":
        method, obj = syntax.method_name(iterable), syntax.receiver(iterable)
        args = syntax.arguments(iterable)
        if obj is not None and (text(obj), method) in {("List", "of"), ("Set", "of"), ("Arrays", "asList")} and all(
                a.type in LOOP_SYNTAX.number_types | {"string_literal", "character_literal"} for a in args):
            return CONST
        if method in {"keySet", "values", "entrySet", "toCharArray", "split", "chars", "descendingSet",
                      "descendingKeySet", "subList", "reversed"} and obj is not None:
            return LINEAR
        if obj is not None and (text(obj), method) in {("Arrays", "asList"), ("List", "copyOf")}:
            return LINEAR
    if iterable.type == "array_creation_expression":
        init = next((c for c in iterable.named_children if c.type == "array_initializer"), None)
        if init is not None and all(c.type in LOOP_SYNTAX.number_types | {"string_literal"}
                                    for c in init.named_children):
            return CONST
    return f"iterates over `{short(iterable)}`, whose size cannot be related to the input."


def allocation(node: Node, ctx: EstimateContext) -> Cost | None:
    if node.type == "array_creation_expression":
        dims = [c for c in node.children_by_field_name("dimensions") if c.type == "dimensions_expr"]
        if not dims:
            return CONST if any(c.type == "array_initializer" for c in node.named_children) else None
        total = CONST
        for dim in dims:
            expr = dim.named_children[0] if dim.named_children else None
            order = loops.size_order(expr, LOOP_SYNTAX)
            if order is None:
                return f"allocates `{short(node, 40)}`, whose size cannot be related to the input."
            total = (total[0] + order[0], total[1] + order[1])
        return total
    if node.type == "object_creation_expression":
        name = syntax.type_name(node.child_by_field_name("type")) or ""
        args = syntax.arguments(node)
        if _KINDS.get(name) in {"list", "linkedlist", "hash", "tree", "deque", "heap"} and args and (
                args[0].type not in LOOP_SYNTAX.number_types) and _kind(args[0], ctx) not in {None, "string"}:
            return LINEAR  # a copy of another collection
    return None


def grows(call: Node) -> bool:
    return call.type == "method_invocation" and syntax.method_name(call) in _GROWING \
        and syntax.receiver(call) is not None


ESTIMATOR_SYNTAX = EstimatorSyntax(
    loop=LOOP_SYNTAX,
    scope_types=syntax.SCOPE_TYPES,
    body_of=syntax.body_of,
    loop_kind=loop_kind,
    each_parts=each_parts,
    call_types=frozenset({"method_invocation", "object_creation_expression", "explicit_constructor_invocation"}),
    local_callee=local_callee,
    call_cost=call_cost,
    declared_kinds=declared_kinds,
    iteration_cost=iteration_cost,
    allocation=allocation,
    grows=grows,
    constants=constants,
)


class JavaComplexityEstimator(TreeEstimator):
    def __init__(self, root: Node):
        classes = frozenset(file_classes(root))
        syn = replace(ESTIMATOR_SYNTAX, call_cost=lambda call, ctx: call_cost(call, ctx, classes))
        super().__init__(root, list(syntax.iter_functions(root)), syn)
