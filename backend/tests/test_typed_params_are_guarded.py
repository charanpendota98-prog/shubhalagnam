"""A typed parameter must not be reachable with a raw string.

WHY THIS TEST EXISTS. FastAPI answers 422 when it cannot coerce a typed parameter, and the
client renders 422 from a status fallback rather than from the payload: English "Some submitted
information is invalid. Review it and try again.", Telugu "సేవలో సమస్య ఏర్పడింది. మళ్లీ
ప్రయత్నించండి." (a server problem occurred, try again). So a typed parameter a member can reach
with a raw string produces a Telugu sentence that misdescribes their own bad input as a server
fault. The audit that cleared this class rests on two facts, and this test holds both of them:

1. THE COMPLETE SET OF 422-ABLE PARAMETERS IS THE TYPED NON-STR ONES. There is no `Query()` or
   `Path()` anywhere in main.py, so no parameter carries a pattern, a minimum length or a maximum
   length, and a `str` parameter cannot fail validation at all - which is why
   /api/search?gender=xyz answers 200 with no results while ?age_min=abc answers 422. Adding a
   constrained `str` parameter would create a NEW way to reach 422, so this test refuses one.

2. EVERY REQUIRED TYPED PARAMETER IS GUARDED IN THE CLIENT before the request is built. An
   optional parameter can only 422 if a caller sends a non-numeric value, and every call site in
   the tree sends a literal or omits it; a REQUIRED one is the shape that bites, because the
   client has to supply it every time. There is exactly one today, and the client checks it with
   Number.isSafeInteger and a range before the fetch, returning a bilingual message instead.

A new required typed parameter fails this test and names itself, with the file to guard. That is
the point: the audit is a statement about today's tree, and this is what keeps it true for the
next commit.
"""

from __future__ import annotations

import ast
import pathlib
import re

import pytest

BACKEND = pathlib.Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
MAIN = BACKEND / "main.py"

# Not a value the framework validates for a member: framework objects, bodies (every
# body-taking route in this file takes a plain dict, so no body can fail validation), and
# optional strings, which carry no constraints because Query() is never used.
NOT_VALIDATED = {"str", "Request", "Response", "UploadFile", "BackgroundTasks", "dict", "list", "Any", "bytes"}

# Required typed parameters, each with the client-side guard that runs before the request is
# built. Adding an entry here means adding a real guard, not a name.
REQUIRED_AND_GUARDED = {
    ("POST", "/api/referral/payout", "amount"): (
        "frontend/src/app/(telugu)/referral/referral-client.tsx",
        "Number.isSafeInteger(amount)",
    ),
}


def _annotation_name(node: ast.AST | None) -> str:
    if node is None:
        return ""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Constant):
        return repr(node.value)
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        return f"{_annotation_name(node.value)}[{_annotation_name(node.slice)}]"
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return f"{_annotation_name(node.left)}|{_annotation_name(node.right)}"
    return "?"


def typed_parameters() -> list[tuple[str, str, str, str, bool]]:
    """(method, path, parameter, annotation, required) for every validated parameter."""
    tree = ast.parse(MAIN.read_text(encoding="utf-8"))
    found: list[tuple[str, str, str, str, bool]] = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in fn.decorator_list:
            if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute):
                continue
            owner = decorator.func.value
            if not (isinstance(owner, ast.Name) and owner.id == "app"):
                continue
            method = decorator.func.attr.upper()
            path = decorator.args[0].value if decorator.args and isinstance(decorator.args[0], ast.Constant) else ""
            path_params = set(re.findall(r"\{([^}]+)\}", path))
            args = fn.args
            defaults = [None] * (len(args.args) - len(args.defaults)) + list(args.defaults)
            for arg, default in zip(args.args, defaults):
                name = arg.arg
                annotation = _annotation_name(arg.annotation)
                if not annotation or annotation in NOT_VALIDATED:
                    continue
                if annotation.startswith("Optional[str]"):
                    continue
                if name in ("self", "request", "response", "payload", "body", "exc"):
                    continue
                # A path parameter used to be skipped here BY NAME, whatever its annotation,
                # which made a typed path segment invisible: /api/x/abc answers 422 with the same
                # Telugu "server problem" sentence, and the guard said nothing. The two checks
                # above already drop str and Optional[str], and those cannot fail coercion, so a
                # path parameter that reaches this line with any other annotation is exactly the
                # shape that can 422 and is reported like every other parameter.
                found.append((method, path, name, annotation, default is None))
    return found


def test_no_parameter_is_validated_by_a_constraint():
    """A constrained str parameter would be a second way to reach 422, outside this test's map."""
    source = MAIN.read_text(encoding="utf-8")
    assert "Query(" not in source, (
        "backend/main.py now uses Query(). A pattern, min_length or max_length turns a str "
        "parameter into one FastAPI can reject with 422, which this test's completeness "
        "argument does not cover. Either remove the constraint or extend the audit first."
    )


def test_every_required_typed_parameter_is_guarded_in_the_client():
    required = {(m, p, n) for m, p, n, _a, req in typed_parameters() if req}
    unguarded = required - set(REQUIRED_AND_GUARDED)
    assert not unguarded, (
        "A required typed parameter can answer 422 to a raw string, and the client renders 422 "
        "with a Telugu sentence that blames the server. Guard it in the client before the "
        "request is built (a Number.isSafeInteger / range check with a bilingual message), then "
        f"record the guard in REQUIRED_AND_GUARDED: {sorted(unguarded)}"
    )
    stale = set(REQUIRED_AND_GUARDED) - required
    assert not stale, (
        "REQUIRED_AND_GUARDED names a parameter that no longer exists or is no longer required; "
        f"drop it so the list keeps meaning what it says: {sorted(stale)}"
    )


def test_the_recorded_client_guards_are_still_in_the_source():
    for (_method, _path, _param), (relative, guard) in REQUIRED_AND_GUARDED.items():
        client = REPO / relative
        assert client.is_file(), f"{relative} is missing; the guard for {_path} cannot be verified"
        assert guard in client.read_text(encoding="utf-8"), (
            f"{relative} no longer contains `{guard}`, so the required typed parameter on "
            f"{_path} is no longer proved guarded in the client"
        )

if __name__ == "__main__":  # the backend matrix runs every test file as a script
    raise SystemExit(pytest.main([__file__, "-q"]))
