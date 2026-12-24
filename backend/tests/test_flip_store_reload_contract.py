"""The flip's store-reload contract, asserted against the script's text.

deploy/host/mv-flip.sh POSTs /api/admin/store/reload on the new colour before Caddy
moves, and the whole point of that call is to replace a backend cold start with a
rebind that takes milliseconds. The script's own comment puts that cold start at 34 to
76 seconds; the flip log measured 13,091 ms. Both numbers are in the repo and neither
has a stated measurement behind it, which is why nothing below depends on either. Nothing in this repo executes the flip:
it needs a box, a second colour, pm2 and Caddy. So the call and everything around it
had no test at all, and the first thing a later edit can do is put the cold start back
without saying so. A one-line change to `if [ "$code" != "200" ]` does exactly that:
it collapses the route's two refusal codes into one string, the flip falls back to the
restart, and the result still reads "completed".

These assertions read the script as text, the same way
tests/test_gate_workflow_limits.py reads .github/workflows/ci.yml. That is cheap and
it runs on every PR, which is the whole reason for it.

WHAT THIS DOES NOT SEE, and it is not a small list:

  - It does not run the script. It cannot see whether the call is made in the right
    order at run time, only that the text is ordered that way. The real proof is a
    fake curl and a fake pm2 driving reload_route, reload_path and the case block,
    which is the next piece of work: move those three into mv-flip-refusals.sh, the
    sourced half the script's own header already says exists for this reason, and
    bring test_flip_refusals.sh into the repo. mv-flip.sh names that test in a comment
    today and the file does not exist here.
  - A determined edit can satisfy a text assertion without the behaviour. Every check
    below names the smallest edit that breaks it, so a reviewer can see what it is
    actually pinned to.
  - It says nothing about the route itself (backend/main.py). Those assertions are a
    separate file and a different subject: the lock, the erasure ledger replay, the
    registration window.

THREE OF THESE ARE RED ON THE SCRIPT AS IT STANDS (S3, S5, S8), and they are red for
the reasons the route makes urgent: the flip throws away the refusal code, it kills
the old backend without asking the route first, and it reports success either way. They
must land with the flip fix; a red file here blocks every PR by design.
"""
from __future__ import annotations

import hashlib
import os
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
FLIP = ROOT / "deploy" / "host" / "mv-flip.sh"
RELOAD_PATH = "/api/admin/store/reload"
REFUSAL = "reload_refused_member_served"
FAILURE = "reload_failed"


def _path() -> pathlib.Path:
    """MV_FLIP_SH points this at a mutated copy, which is how each check below is
    shown to be able to fail without editing the real script."""
    override = os.environ.get("MV_FLIP_SH")
    return pathlib.Path(override) if override else FLIP


def _text() -> str:
    path = _path()
    assert path.is_file(), (
        f"{path} is not there, so the store-reload contract cannot be checked. "
        "This fails rather than skips on purpose: a contract test that skips when it "
        "cannot find its subject has proved nothing, and a renamed script would read "
        "as a green gate. If the script moved, move this file with it."
    )
    return path.read_text(encoding="utf-8")


def _where() -> str:
    text = _text()
    return f"read {_path()} ({len(text.splitlines())} lines, sha256:{hashlib.sha256(text.encode()).hexdigest()[:12]})"


def _function(name: str) -> str:
    text = _text()
    start = text.find(f"{name}(){{")
    assert start != -1, f"{name}() is gone from {_path()} - {_where()}"
    end = text.find("\n}\n", start)
    assert end != -1, f"{name}() has no closing brace at column 0 - {_where()}"
    return text[start:end]


def _store_block() -> str:
    text = _text()
    start = text.find("# >>> store-path block")
    end = text.find("# <<< store-path block")
    assert start != -1 and end != -1 and end > start, (
        f"the store-path block markers are gone from {_path()}; the assertions that "
        f"follow locate the reload decision by them - {_where()}"
    )
    return text[start:end]


def _branch(block: str, name: str) -> str:
    match = re.search(rf"^  {name}\)", block, re.M)
    assert match, f"the {name}) branch is gone from the store-path block - {_where()}"
    end = block.find(";;", match.end())
    assert end != -1, f"the {name}) branch has no ';;' terminator - {_where()}"
    return block[match.end():end]


def test_s1_the_reload_is_posted_to_the_idle_new_backend_port():
    """The call must go to the new colour's own port, which Caddy has not moved onto
    yet, and not to the public host or the old colour.

    Breaks if: NB_PORT in the reload URL becomes OB_PORT or the public hostname. Either
    way the reload would land on a process that is serving members, which is the one
    state the route refuses.
    """
    body = _function("reload_route")
    assert re.search(r"curl[^\n]*127\.0\.0\.1:\$\{NB_PORT\}" + re.escape(RELOAD_PATH), body), (
        f"reload_route no longer POSTs {RELOAD_PATH} on ${{NB_PORT}} - {_where()}"
    )
    assert "manavivaha.in" + RELOAD_PATH not in _text(), (
        f"the reload is called through the public host, so it reaches whichever colour "
        f"Caddy is serving rather than the idle one - {_where()}"
    )


def test_s2_the_call_carries_the_admin_key_from_a_file_and_the_probe_header():
    """The admin key must come from a 0600 curl config, not the command line, and the
    call must carry the flip's probe header.

    Breaks if: -K "$cfg" becomes -H "x-admin-key: $key" (the key then shows in ps), or
    the probe header line is dropped from the config file.
    """
    body = _function("reload_route")
    assert '-K "$cfg"' in body, f"the reload no longer reads its headers from a config file - {_where()}"
    assert 'chmod 600 "$cfg"' in body, f"the header config is no longer 0600, so the admin key is world-readable - {_where()}"
    assert "X-MV-Flip-Probe: 1" in body, f"the reload no longer carries the flip's probe header - {_where()}"
    assert not re.search(r"-H\s+[\"']?x-admin-key", body, re.I), (
        f"the admin key is passed on the command line, where ps shows it to every user on the box - {_where()}"
    )


def test_s3_a_refusal_and_a_failure_are_told_apart_by_the_response_code():
    """The route answers 409 with code reload_refused_member_served when it will not
    reload and 503 with code reload_failed when it tried and could not. The flip must
    read the body's code and keep them apart: one means "this process has served a
    member and refuses", the other means "the reload broke". Collapsed into one string,
    a guard that refuses on every deploy is indistinguishable from a broken route, and
    both quietly cost the cold start.

    Breaks if: the two code literals are dropped, or the body is parsed for file_mtime
    only and the branch goes back to testing the HTTP status alone.
    """
    body = _function("reload_route")
    for literal in (REFUSAL, FAILURE):
        assert literal in body, (
            f"reload_route never mentions {literal}, so a refusal and a failure are the "
            f"same event to the flip - {_where()}"
        )
    assert re.search(r"""\.get\(\s*["']code["']|\[\s*["']code["']\s*\]""", body), (
        f"reload_route does not read the response body's code field; it is branching on "
        f"the HTTP status alone - {_where()}"
    )


def test_s4_the_restart_fallback_survives_and_restart_mode_never_calls_the_route():
    """The cold start is the fallback that keeps a flip alive when the route is not
    there, and a fallback nobody keeps is not a fallback. MV_STORE_PATH=restart must
    never call the route, so an operator can still choose the old path deliberately.

    Breaks if: restart_path() is deleted, the auto branch stops calling it, or the
    restart) branch gains a reload_path call.
    """
    assert "restart_path(){" in _text(), f"restart_path() is gone - {_where()}"
    block = _store_block()
    assert "restart_path" in _branch(block, "auto"), (
        f"MV_STORE_PATH=auto no longer falls back to the restart - {_where()}"
    )
    assert "reload_path" not in _branch(block, "restart"), (
        f"MV_STORE_PATH=restart now calls the reload route, so the explicit choice is not honoured - {_where()}"
    )


def test_s5_the_route_is_asked_before_the_old_backend_is_deleted():
    """The reload itself cannot move earlier than the delete: the store is not flushed
    until the old colour shuts down, so a reload before the delete reads the pre-flush
    file and the flush that lands seconds later is then overwritten by the new colour's
    next save. That reordering is the clobber the 22 December change exists to stop, so
    this asserts that the question moves earlier instead. The route answers a GET on the
    same path with would_reload and member_requests_served and no side effects, which
    lets the flip stop while the old colour is still serving.

    Breaks if: the preflight is removed, it is moved below `$PM2 delete "$OLD_B"`, its
    answer is not read for would_reload before the delete, or a would_reload=false
    answer does not stop the flip before anything is killed.
    """
    text = _text()
    delete_at = text.find('$PM2 delete "$OLD_B"')
    assert delete_at != -1, f"the old backend delete is gone - {_where()}"

    calls, offset = [], 0
    for line in text.splitlines(keepends=True):
        if RELOAD_PATH in line and "curl" in line:
            calls.append((offset, line))
        offset += len(line)
    assert calls, f"nothing calls {RELOAD_PATH} - {_where()}"

    asked = [(at, line) for at, line in calls if "-X POST" not in line]
    assert asked, (
        f"{RELOAD_PATH} is only ever POSTed: the flip learns whether the reload would "
        f"be refused by being refused, which is after the old colour is gone - {_where()}"
    )
    asked_at, asked_line = asked[0]
    assert asked_at < delete_at, (
        "the preflight is asked after the old backend is deleted, so a false answer "
        f"arrives with the old colour already gone - {_where()}"
    )
    assert "-K " in asked_line or re.search(r"-H\s+[\"']?x-admin-key", asked_line, re.I), (
        f"the preflight carries no admin key, so it is refused as a stranger and answers nothing - {_where()}"
    )
    before_the_kill = text[asked_at:delete_at]
    assert "would_reload" in before_the_kill, (
        f"the flip asks the preflight but never reads would_reload before the delete - {_where()}"
    )
    assert re.search(r'result "(did_not_flip|did_not_start)"', before_the_kill), (
        "a would_reload=false answer does not stop the flip before the delete, so the old "
        f"colour is killed for a reload that will be refused - {_where()}"
    )


def test_s6_the_result_records_which_store_path_was_taken():
    """A flip that fell back and a flip that reloaded must not write the same result.
    store_path is the field that tells them apart after the fact, and it starts as a
    literal rather than an empty string so "never reached the block" is its own value.

    Breaks if: "store_path" is dropped from the result JSON, or the initial value
    becomes empty.
    """
    text = _text()
    assert '"store_path":"%s"' in text, (
        f"the flip result no longer records store_path, so a fallback is invisible in the record - {_where()}"
    )
    assert 'STORE_PATH_USED="not-recorded"' in text, (
        f"STORE_PATH_USED no longer starts at a literal, so a flip that never reached the "
        f"store-path block reads the same as one that chose restart - {_where()}"
    )
    assert 'STORE_PATH_USED="reload"' in _function("reload_path"), f"reload_path no longer records itself - {_where()}"
    assert 'STORE_PATH_USED="restart"' in _function("restart_path"), f"restart_path no longer records itself - {_where()}"


def test_s7_a_missing_script_or_anchor_fails_rather_than_skips():
    """The check that cannot fail is the defect this whole file is about. If the script
    is renamed, the block markers move or a function is renamed, every assertion above
    would either skip or pass on an empty string. This one refuses that.

    Breaks if: mv-flip.sh is renamed, reload_route/reload_path/restart_path are renamed,
    or the store-path markers are removed.
    """
    text = _text()
    assert RELOAD_PATH in text, f"{RELOAD_PATH} is not in {_path()} - {_where()}"
    for name in ("reload_route", "reload_path", "restart_path"):
        assert f"{name}(){{" in text, f"{name}() is not in {_path()}, so the assertions that read it prove nothing - {_where()}"
    assert _store_block().strip(), f"the store-path block is empty - {_where()}"


def test_s8_a_flip_that_fell_back_says_why_in_its_result():
    """When the route is refused or absent, auto falls back to the restart and the flip
    still reports completed. The reason must reach the result record, or the next person
    to read a 40-second API gap has nothing to go on: the log line is the only trace,
    and the log rotates.

    This is deliberately not "a refusal must abort the flip". Once the route has been
    asked before the old backend is deleted (S5), a fallback from a refusal the preflight
    let through is legitimate: nothing has been killed and nothing is lost but time. What
    must never happen is a silent fallback.

    Breaks if: ${RELOAD_WHY} is dropped from the completed/held result detail.
    """
    text = _text()
    completed = [line for line in text.splitlines() if 'result "completed"' in line or 'result "held_awaiting_gates"' in line]
    assert completed, f"the completed/held result lines are gone - {_where()}"
    assert any("RELOAD_WHY" in line for line in completed), (
        "the completed result does not carry RELOAD_WHY, so a flip that fell back to the "
        f"cold start reports the same thing as one that reloaded - {_where()}"
    )
