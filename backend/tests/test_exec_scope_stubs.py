"""A test that execs a route in its own scope must supply every module-level name that route uses.

Why this exists: batch 3 added a call inside save_partner_preferences, and two test
files that exec that route in their own scope were never updated. The gate failed
twice with `NameError: name '_must_have_that_matches_nobody' is not defined` from
inside main.py, which reads like a broken route and is really a missing stub in a
test harness. Each round trip cost about twelve minutes.

So this walks main.py, works out which module-level names each route references,
and for every test file that execs that route by name, requires the file to
mention each of those names. It fails with the missing name, which is the whole
point: the message names the defect instead of pointing at the route.

Deliberately not checked: what a stub returns. Asserting stub values would need
editing every time a route grows, which is how a test like this gets deleted
rather than fixed.
"""
import ast
import builtins
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
MAIN = BACKEND / "main.py"
TESTS = Path(__file__).resolve().parent


def _route_functions(source):
    tree = ast.parse(source)
    return {n.name: n for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def module_level_names(fn):
    """Names the route body needs from its scope when the test calls it.

    Decorators are skipped because the tests strip them before exec'ing the route.
    Nested function bodies are skipped too: they only need their names if something
    calls them, and demanding them up front would make every test stub half the
    module.
    """
    bound = set()
    for a in list(fn.args.args) + list(fn.args.kwonlyargs) + list(fn.args.posonlyargs):
        bound.add(a.arg)
    for a in (fn.args.vararg, fn.args.kwarg):
        if a is not None:
            bound.add(a.arg)
    loaded = set()

    def visit(node):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                bound.add(child.name)
                continue
            if isinstance(child, ast.Lambda):
                continue
            if isinstance(child, ast.Name):
                (bound if isinstance(child.ctx, ast.Store) else loaded).add(child.id)
            elif isinstance(child, ast.ExceptHandler) and child.name:
                bound.add(child.name)
            elif isinstance(child, ast.arg):
                bound.add(child.arg)
            elif isinstance(child, (ast.Import, ast.ImportFrom)):
                for alias in child.names:
                    bound.add((alias.asname or alias.name).split(".")[0])
            visit(child)

    body = ast.Module(body=list(fn.body), type_ignores=[])
    visit(body)
    return loaded - bound


def names_present_in(tree):
    """Everything a test file makes available: identifiers, string literals, imports.

    String literals count because the scopes are dict literals keyed by name.
    """
    present = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            present.add(node.id)
        elif isinstance(node, ast.arg):
            present.add(node.arg)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            present.add(node.value)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                present.add((alias.asname or alias.name).split(".")[0])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            present.add(node.name)
    return present


def routes_executed_by(tree, routes):
    """Routes this file actually pulls out of main.py and execs.

    These tests find the route by name (`n.name == 'save_partner_preferences'`), by
    set membership (`n.name in NEEDED`, where NEEDED is a set literal), or hand its
    source straight to exec/compile. A route name that merely appears as a dict key
    or an attribute - a stubbed helper, say - is not exec'd here, and demanding that
    helper's own internals would be a false positive.

    Set membership is why collection literals are scanned. A file that picks its
    routes with `n.name in NEEDED` names them nowhere an == comparison or an exec
    argument would show, so this guard used to pass it while its scope was missing
    the prologue the route now calls - the NameError surfaced in pytest instead, one
    round after the previous one. The widened rule finds that file and, measured over
    the whole backend, only that file.
    """
    mentioned = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for side in [node.left] + list(node.comparators):
                if isinstance(side, ast.Constant) and isinstance(side.value, str):
                    mentioned.add(side.value)
        elif isinstance(node, (ast.Set, ast.List, ast.Tuple)):
            for elt in node.elts:
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    mentioned.add(elt.value)
        elif isinstance(node, ast.Call):
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", "")
            if name in {"compile", "exec"}:
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        mentioned.add(arg.value)
    return mentioned & set(routes)


def missing_stubs(fn, present):
    return sorted(name for name in module_level_names(fn)
                  if name not in present and not hasattr(builtins, name))


def scan(main_source, test_files):
    """[(file name, route, [missing names])] for every gap found."""
    routes = _route_functions(main_source)
    gaps = []
    for name, text in test_files:
        if "exec(" not in text:
            continue
        tree = ast.parse(text)
        present = names_present_in(tree)
        for route in sorted(routes_executed_by(tree, routes)):
            missing = missing_stubs(routes[route], present)
            if missing:
                gaps.append((name, route, missing))
    return gaps


def test_every_exec_scope_supplies_the_names_its_route_uses():
    # This file's own fixture text names routes it never execs, so it is not a
    # subject of its own rule.
    files = [(p.name, p.read_text()) for p in sorted(TESTS.glob("test_*.py"))
             if p.name != Path(__file__).name]
    gaps = scan(MAIN.read_text(), files)
    assert not gaps, "test files exec a route without stubbing names it uses:\n" + "\n".join(
        f"  {name} execs {route}() but never mentions: {', '.join(missing)}"
        for name, route, missing in gaps)


def test_the_check_catches_a_missing_stub():
    """The guard itself must fail when a stub is absent, or it guards nothing."""
    main_source = (
        "def save_partner_preferences(payload):\n"
        "    blocked = _must_have_that_matches_nobody(payload)\n"
        "    return DBSTORE.save(blocked)\n"
    )
    good = (
        "import ast\n"
        "scope = {'DBSTORE': None, '_must_have_that_matches_nobody': lambda p: ''}\n"
        "exec(compile('save_partner_preferences', '<s>', 'exec'), scope)\n"
    )
    bad = (
        "import ast\n"
        "scope = {'DBSTORE': None}\n"
        "exec(compile('save_partner_preferences', '<s>', 'exec'), scope)\n"
    )
    assert scan(main_source, [("good_test.py", good)]) == []
    gaps = scan(main_source, [("bad_test.py", bad)])
    assert gaps == [("bad_test.py", "save_partner_preferences",
                     ["_must_have_that_matches_nobody"])], gaps


def test_it_ignores_files_that_never_exec_a_route():
    main_source = "def save_partner_preferences(payload):\n    return MISSING_THING\n"
    plain = "def test_something():\n    assert 1\n"
    assert scan(main_source, [("plain_test.py", plain)]) == []
