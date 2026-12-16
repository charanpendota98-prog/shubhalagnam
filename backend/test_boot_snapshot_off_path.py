"""The boot snapshot must not stand in front of the listening port.

uvicorn binds its socket only after the lifespan startup half returns, so any
work awaited there is downtime: Caddy has no upstream and answers 502 to every
visitor (2026-12-15, two deploys). The rolling boot snapshot does not need to
finish before the first request, so this pins the order: startup completes and
/api/health answers, then the snapshot runs while the server keeps serving.
"""
from __future__ import annotations

import os
import sys
import threading
import time

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("TSAP_AUTH_MODE", "on")
os.environ.setdefault("WA_TEST_FAST", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_storage import isolate_test_stores  # noqa: E402

isolate_test_stores("boot-snapshot-off-path")

import backup39  # noqa: E402
import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

SNAPSHOT_SECONDS = 6.0
passed = 0
failed = 0


def check(label: str, condition: bool, detail: object = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS {label}")
    else:
        failed += 1
        print(f"FAIL {label}: {str(detail)[:240]}")


started = threading.Event()
finished = threading.Event()
tags: list = []


def slow_auto_snapshot(tag: str = "auto") -> str:
    tags.append(tag)
    started.set()
    time.sleep(SNAPSHOT_SECONDS)
    finished.set()
    return "/nonexistent/boot-snapshot.zip"


# A snapshot slow enough to see, the way a large state directory would be.
backup39.auto_snapshot = slow_auto_snapshot
# Real lifespan, disposable state, no background workers or scheduled jobs.
main.start_worker = lambda: False
main.start_wa_worker = lambda: False
main.RETENTION.start_daily = lambda *args, **kwargs: None

t0 = time.monotonic()
with TestClient(main.app) as client:
    startup_seconds = time.monotonic() - t0
    # A startup that waits for the snapshot takes at least SNAPSHOT_SECONDS;
    # a slow CI runner still boots the app well inside this bound.
    check("startup does not wait for the boot snapshot",
          startup_seconds < SNAPSHOT_SECONDS / 2,
          f"startup took {startup_seconds:.2f}s with a {SNAPSHOT_SECONDS}s snapshot")
    check("readiness is advertised at startup", bool(main.app.state.ready))
    health = client.get("/api/health")
    check("the server answers before the snapshot begins",
          health.status_code == 200 and not started.is_set(),
          f"status={health.status_code} started={started.is_set()}")
    began = started.wait(main._STARTUP_SNAPSHOT_DELAY_S + 3)
    check("the boot snapshot still runs, after startup", began, f"tags={tags}")
    health2 = client.get("/api/health")
    check("the server keeps answering while the snapshot runs",
          health2.status_code == 200 and not finished.is_set(),
          f"status={health2.status_code} finished={finished.is_set()}")

check("the boot snapshot completes", finished.wait(SNAPSHOT_SECONDS + 5), f"tags={tags}")
check("the boot snapshot is the startup one", tags == ["startup"], tags)

print(f"RESULT: {passed} passed / {failed} failed")
if failed:
    raise SystemExit(1)
