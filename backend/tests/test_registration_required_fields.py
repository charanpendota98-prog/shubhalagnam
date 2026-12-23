"""The registration form and the API route must not drift about what is required.

Why this file exists: /api/register accepts marital_status empty (required=False in
main.py), while the register page refuses to submit without it. A probe posting ""
therefore got HTTP 200 while the form says the field is required. That is the shape of
every such defect: the two sides disagree, nothing fails, and the disagreement is found
months later by a member whose record is missing a field the form promised to collect.

This test does not make the fields required - refusing today's clients would cost
signups, and which client posts short is still an open question. It makes a NEW
disagreement impossible to introduce silently: the two lists are read from the source,
and the difference between them is pinned here by name. Adding a required field to the
form, or changing required=False to required=True on the route, fails this test until
the list below is updated on purpose.

How each side is read
  form   the register page's validateQuick and validateStep functions, which are the
         only places the page refuses to submit; every `field:"name"` they push is a
         field the member cannot leave empty. Conditional pushes inside them
         (caste_custom, children, photo_consent) are excluded because they are not
         required, and the exclusion is by name so it cannot grow unnoticed.
  route  backend/main.py's register(): every Form(...) parameter (no default) plus
         every helper call that passes required=True. A helper that enforces a value
         without that keyword is named in HELPER_REQUIRES with its reason, because a
         static read cannot see inside it.
"""
import ast
import re
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
MAIN = BACKEND / "main.py"
REGISTER_PAGE = BACKEND.parent / "frontend" / "src" / "app" / "(telugu)" / "register" / "page-client.tsx"

# Calls that refuse an empty value without being asked with required=True. Each is a
# claim about the helper, kept next to the reason so a change there is visible here.
HELPER_REQUIRES = {
    # helper: (fields it refuses to accept empty, why a static read cannot see it)
    "_validated_profile_birth": (("dob",), "a blank date fails the YYYY-MM-DD check"),
    "_validated_profile_location": (("state", "district"), "a blank state or district fails the location rule"),
    "_password_policy_error": (("password",), "the password policy refuses a short or blank password"),
    "req_phone": (("phone",), "a malformed phone is refused"),
}

# Helpers whose own signature defaults to required=True; a call without required=False
# therefore requires the value. Keeping the list explicit stops the default from being
# a silent behaviour change.
REQUIRED_BY_DEFAULT_HELPERS = {"req_text", "req_choice", "req_int"}

# Fields the FORM requires and the ROUTE accepts empty, on purpose, until it is known
# which client posts short. Removing a name here is how a divergence becomes allowed;
# adding one is how a new divergence becomes visible.
FORM_REQUIRED_ONLY = {
    # The five the review gate names, plus the step-3 career block and the photo.
    "height",
    "marital_status",
    "family_type",
    "about_myself",
    "expectations",
    "work_type",
    "education",
    "job",
    "salary",
    "photo",
}

# Fields the ROUTE requires and the FORM does not send. This is empty today: every
# required route field is also required by the page, which is the direction that can
# actually lock a member out.
ROUTE_REQUIRED_ONLY = set()

# Route fields that are required only in one branch, so a static read would call them
# unconditional. Both are the "Other / self-described" community text, required exactly
# when the member picked that option - which the form asks for in the same case.
CONDITIONAL_ROUTE_FIELDS = {"caste_custom", "sub_caste_custom"}

# Pushes inside the validate functions that are conditional rather than required.
CONDITIONAL_FORM_FIELDS = {
    "caste_custom",
    "sub_caste_custom",
    "children",
    "photo_consent",
}


def _register_function():
    tree = ast.parse(MAIN.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "register":
            return node
    raise AssertionError("register() not found in backend/main.py")


def _literal_name(node):
    """The field name a call passes, from its string literal positional argument."""
    for arg in node.args:
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return arg.value
    return None


def route_required_fields():
    fn = _register_function()
    required = set()

    args = fn.args.args
    defaults = [None] * (len(args) - len(fn.args.defaults)) + list(fn.args.defaults)
    for arg, default in zip(args, defaults):
        if isinstance(default, ast.Constant) and default.value is Ellipsis:
            required.add(arg.arg)
        elif (isinstance(default, ast.Call) and getattr(default.func, "id", "") == "Form"
              and default.args and isinstance(default.args[0], ast.Constant)
              and default.args[0].value is Ellipsis):
            required.add(arg.arg)

    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
        keywords = {kw.arg: kw.value for kw in node.keywords if kw.arg}
        explicit_false = (isinstance(keywords.get("required"), ast.Constant)
                          and keywords["required"].value is False)
        if name in REQUIRED_BY_DEFAULT_HELPERS and not explicit_false:
            field = _literal_name(node)
            if field:
                required.add(field)
        elif isinstance(keywords.get("required"), ast.Constant) and keywords["required"].value is True:
            field = _literal_name(node)
            if field:
                required.add(field)
        if name in HELPER_REQUIRES:
            required.update(HELPER_REQUIRES[name][0])

    return required - CONDITIONAL_ROUTE_FIELDS


def form_required_fields():
    text = REGISTER_PAGE.read_text(encoding="utf-8")
    start = text.index("const validateQuick")
    end = text.index("const sendRegistration")
    window = text[start:end]
    pushed = set(re.findall(r'field:\s*"([a-z_]+)"', window))
    return pushed - CONDITIONAL_FORM_FIELDS


def test_both_lists_are_read_from_the_real_sources():
    """A parse that quietly returns nothing would make every assertion below vacuous."""
    route = route_required_fields()
    form = form_required_fields()
    assert {"gender", "caste", "phone"} <= route, route
    assert {"full_name", "dob", "password"} <= route, route
    assert {"gender", "full_name", "marital_status", "phone"} <= form, form
    assert len(form) >= 10, form


def test_the_only_divergence_is_the_documented_one():
    route = route_required_fields()
    form = form_required_fields()
    assert form - route == FORM_REQUIRED_ONLY, (
        "The form requires fields the route accepts empty, and the set changed.\n"
        f"  form only: {sorted(form - route)}\n"
        f"  documented: {sorted(FORM_REQUIRED_ONLY)}\n"
        "If this is intended, add the field to FORM_REQUIRED_ONLY with its reason; if the "
        "route was meant to require it, set required=True there instead."
    )
    assert route - form == ROUTE_REQUIRED_ONLY, (
        "The route requires fields the form does not send, which can lock a member out.\n"
        f"  route only: {sorted(route - form)}"
    )


def test_every_documented_gap_still_names_a_real_route_field():
    """A rename would leave the allowlist pointing at nothing and silently shrink it."""
    fn = _register_function()
    params = {arg.arg for arg in fn.args.args}
    missing = {name for name in FORM_REQUIRED_ONLY | ROUTE_REQUIRED_ONLY
               if name not in params and name != "photo"}
    assert missing == set(), f"allowlist names fields the route does not accept: {sorted(missing)}"


def test_the_form_only_fields_are_accepted_empty_by_the_route():
    """The gap is only safe while the route still accepts these as optional."""
    fn = _register_function()
    required = route_required_fields()
    accepted_empty = set()
    args = fn.args.args
    defaults = [None] * (len(args) - len(fn.args.defaults)) + list(fn.args.defaults)
    for arg, default in zip(args, defaults):
        if isinstance(default, ast.Call) and getattr(default.func, "id", "") == "Form":
            if not (default.args and isinstance(default.args[0], ast.Constant)
                    and default.args[0].value is Ellipsis):
                accepted_empty.add(arg.arg)
    # photo is an upload, not a form field: the route takes it as File(None), so it is
    # optional there for the same reason.
    assert (FORM_REQUIRED_ONLY - {"photo"}) <= accepted_empty, sorted((FORM_REQUIRED_ONLY - {"photo"}) - accepted_empty)
    assert not (FORM_REQUIRED_ONLY & required), sorted(FORM_REQUIRED_ONLY & required)
