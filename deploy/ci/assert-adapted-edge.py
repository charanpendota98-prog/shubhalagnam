#!/usr/bin/env python3
"""Assert, against Caddy's ADAPTED config, that the edge still forwards the visitor.

Why the adapted document and not the Caddyfile: the file's prose and its behaviour
already disagree on the live box - a comment says /metrics is reverse_proxied to the
backend, and `caddy adapt` says it resolves to a static_response, a refusal. A guard
over comments would have passed that. `caddy adapt` prints what will actually run.

Three properties, all of them dependencies of backend/hardening.py:

1. a reverse_proxy handler serves the /api matcher. The built frontend's /api rewrite
   names the CI runner's own port, so this handler is the only route to the backend.
2. `trusted_proxies` appears nowhere in the document. It changes which peer Caddy
   believes and therefore what it writes into X-Forwarded-For; the application has its
   own allow-list and must not be given a second opinion by the edge.
3. no handler deletes or overwrites X-Forwarded-For. Caddy's default is to add it, and
   that default is what server_side_request() depends on: a loopback request WITHOUT
   the header is classified as our own render and given a 600-a-minute allowance.

Exit 0 when all three hold, 1 otherwise, naming which one failed.

usage: assert-adapted-edge.py <adapted.json>   (caddy adapt --config <caddyfile> > f)
"""
from __future__ import annotations

import json
import sys


def walk(node, path=""):
    """Yield (json_path, dict) for every handler-looking object in the document."""
    if isinstance(node, dict):
        yield path, node
        for key, value in node.items():
            yield from walk(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from walk(value, f"{path}[{index}]")


def api_reverse_proxies(doc):
    """Every reverse_proxy handler reachable under a route that matches /api."""
    found = []

    def visit(route, under_api):
        if isinstance(route, dict):
            matches = route.get("match") or []
            api = under_api
            for match in matches if isinstance(matches, list) else []:
                for pattern in (match or {}).get("path") or []:
                    if pattern in ("/api", "/api/*") or str(pattern).startswith("/api/"):
                        api = True
            handlers = route.get("handle") or []
            for handler in handlers if isinstance(handlers, list) else []:
                if isinstance(handler, dict):
                    if handler.get("handler") == "subroute":
                        for sub in handler.get("routes") or []:
                            visit(sub, api)
                    elif handler.get("handler") == "reverse_proxy" and api:
                        found.append(handler)
            for sub in route.get("routes") or []:
                visit(sub, api)
        elif isinstance(route, list):
            for item in route:
                visit(item, under_api)

    for _, value in walk(doc, "apps.http.servers"):
        for server in (value.get("listen") and [value] or []):
            for route in server.get("routes") or []:
                visit(route, False)
    # The walk above only reaches servers reached through the "servers" key; fall back
    # to a full sweep so a different nesting cannot hide a handler from the guard.
    for _, node in walk(doc):
        routes = node.get("routes") if isinstance(node, dict) else None
        if isinstance(routes, list) and node.get("listen"):
            for route in routes:
                visit(route, False)
    return found


def main(argv):
    if len(argv) != 2:
        print("usage: assert-adapted-edge.py <adapted.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            raw = fh.read()
        doc = json.loads(raw)
    except Exception as exc:  # noqa: BLE001 - any read or parse failure is a refusal
        print(f"FAIL could not read the adapted config: {exc}")
        return 1

    failures = []

    if "trusted_proxies" in raw:
        failures.append(
            "trusted_proxies appears in the adapted config - it changes which peer Caddy "
            "believes and what it writes into X-Forwarded-For"
        )

    if api_reverse_proxies(doc):
        print("ok   a reverse_proxy handler serves the /api matcher")
    else:
        failures.append(
            "no reverse_proxy handler serves the /api matcher - the built frontend's /api "
            "rewrite names the CI runner's port, so this handler is the only route to the backend"
        )

    stripped = []
    for path, node in walk(doc):
        if not isinstance(node, dict):
            continue
        # A headers handler carries its edits under "request"; some Caddy versions
        # nest the whole thing under a "headers" key instead, so accept both.
        request = node.get("request")
        if not isinstance(request, dict):
            headers = node.get("headers")
            request = headers.get("request") if isinstance(headers, dict) else None
        if not isinstance(request, dict):
            continue
        for action in ("delete", "set", "replace", "add"):
            entries = request.get(action)
            if isinstance(entries, dict):
                # "set"/"add"/"replace" compile to a mapping of field -> values.
                for name in entries:
                    if str(name).strip().lower() == "x-forwarded-for":
                        stripped.append((path, action, str(name)))
                continue
            if not isinstance(entries, list):
                continue
            for entry in entries:
                name = ""
                if isinstance(entry, str):
                    name = entry
                elif isinstance(entry, dict):
                    name = str(entry.get("field") or entry.get("name") or "")
                if name.strip().lower() == "x-forwarded-for":
                    stripped.append((path, action, name))
    if stripped:
        for path, action, name in stripped:
            failures.append(f"a headers handler {action}s {name} at {path} - Caddy's default of adding it must stand")
    else:
        print("ok   no handler deletes or overwrites X-Forwarded-For")

    if failures:
        for message in failures:
            print(f"FAIL {message}")
        print()
        print("backend/hardening.py's server rate class depends on X-Forwarded-For arriving.")
        return 1
    print("ok   the edge forwards the visitor address and terminates /api")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
