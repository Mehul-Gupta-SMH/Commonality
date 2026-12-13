"""Optional Python AST matchers for rules (`python = "<name>"`). Stdlib `ast` only.

A matcher returns (line, call name) hits. Call names are the dotted name as written, with the first
segment resolved through the file's imports (`from datetime import datetime as dt` makes `dt.now` into
`datetime.datetime.now`). A call on something that is not a plain name, like `OpenAI().chat.create`,
gets `?` for the unknown part. Patterns are `fnmatch` globs, where `*` also matches dots.
"""
import ast
from fnmatch import fnmatchcase

FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
COMPS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def _aliases(tree):
    """Local name -> what it was imported as. File-wide: scope and reassignment are ignored."""
    out = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                out[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            for a in n.names:
                out[a.asname or a.name] = f"{n.module}.{a.name}"
    return out


def _name(node, aliases):
    """Dotted name of a call target or decorator, or None if it is not a name or attribute chain."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        head = aliases.get(node.id, node.id)
    elif isinstance(node, (ast.Call, ast.Subscript)):
        head = "?"
    else:
        return None
    return ".".join([head, *reversed(parts)])


def _calls(nodes, skip_functions=True):
    """Calls under `nodes`. A function body runs later, not here, so it is skipped; its decorators and
    default values run now and are kept."""
    todo = list(nodes)
    while todo:
        n = todo.pop()
        if isinstance(n, ast.Call):
            yield n
        if skip_functions and isinstance(n, FUNCS):
            a = n.args
            todo += [*a.defaults, *(d for d in a.kw_defaults if d), *getattr(n, "decorator_list", [])]
        else:
            todo += ast.iter_child_nodes(n)


def _hits(calls, rule, aliases):
    for c in calls:
        name = _name(c.func, aliases)
        if name and any(fnmatchcase(name, p) for p in rule.calls):
            yield c.lineno, name


def _per_iteration(loop):
    """The parts of a loop that run once per iteration (not the first `for` iterable, not `else`)."""
    if isinstance(loop, ast.While):
        return [loop.test, *loop.body]
    if isinstance(loop, COMPS):
        gens = loop.generators
        elts = [loop.key, loop.value] if isinstance(loop, ast.DictComp) else [loop.elt]
        return [*elts, *(i for g in gens for i in g.ifs), *(g.iter for g in gens[1:])]
    return loop.body  # For, AsyncFor


def call_in_loop(tree, rule, aliases):
    """A matching call in a for / async for / while body or a comprehension. Not handled: a call hidden
    in a helper the loop calls, or in a lambda handed to map()."""
    loops = (n for n in ast.walk(tree) if isinstance(n, (ast.For, ast.AsyncFor, ast.While, *COMPS)))
    return sorted({h for loop in loops for h in _hits(_calls(_per_iteration(loop)), rule, aliases)})


def call_at_import(tree, rule, aliases):
    """A matching call that runs when the module is imported: top level, a class body, a decorator or a
    default value. Also any `start_date=` / `end_date=` argument that is such a call, even inside a
    function. Not handled: a clock read behind a helper that the top level calls."""
    hits = set(_hits(_calls(tree.body), rule, aliases))
    for c in _calls([tree], skip_functions=False):
        for kw in c.keywords:
            if kw.arg in ("start_date", "end_date") and isinstance(kw.value, ast.Call):
                hits |= set(_hits([kw.value], rule, aliases))
    return sorted(hits)


def call_in_decorated_class(tree, rule, aliases):
    """A matching call anywhere inside a class whose decorator matches `rule.decorator`, nested helper
    methods and classes included. Not handled: helpers defined outside the class."""
    hits = set()
    for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
        decs = [_name(d.func if isinstance(d, ast.Call) else d, aliases) for d in cls.decorator_list]
        if any(d and fnmatchcase(d, rule.decorator) for d in decs):
            hits |= set(_hits(_calls([cls], skip_functions=False), rule, aliases))
    return sorted(hits)


MATCHERS = {"call-in-loop": call_in_loop, "call-at-import": call_at_import,
            "call-in-decorated-class": call_in_decorated_class}


def run(rule, text):
    """Hit descriptions from the rule's matcher, or None if the file does not parse (the caller then
    uses the rule's regexes)."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    return [f"line {line}: {name}()" for line, name in MATCHERS[rule.python](tree, rule, _aliases(tree))]
