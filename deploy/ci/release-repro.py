#!/usr/bin/env python3
"""Compare two release trees and say whether the build that produced them is reproducible.

The property, stated as the thing we actually care about: a tarball built twice from the
same commit contains the same files, at the same paths, with the same contents, apart from
the Next build id - which is random by design and shows up in two places:

  * inside three generated files (static/<id>/_buildManifest.js, _clientMiddlewareManifest.js,
    _ssgManifest.js), where the id is part of the path AND the content;
  * inside any generated chunk that embeds the id in a string.

So the comparison normalises the build id in paths to a token, and allows a content
difference only in a file that literally contains its own build id. Three names are
excluded outright because they are derived from the id and would report a difference that
means nothing: BUILD_ID, BUILT_AT, MANIFEST.sha256.

This compares the RELEASE TREE - what the tarball contains - not the whole .next build
directory. The first version of this check compared the build directory and went red on
turbopack cache bookkeeping and Next build traces, none of which ever leaves the runner.
A check that fails on things that do not ship gets switched off by the third person who
meets it, and then it protects nothing.

Usage:
  release-repro.py <tree-a> <tree-b>     compare and exit 1 on a difference
  release-repro.py --self-test           prove the comparison still catches a real change
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile

EXCLUDED = {"BUILD_ID", "BUILT_AT", "MANIFEST.sha256"}


def read_build_id(root: str) -> str:
    for candidate in (os.path.join(root, "BUILD_ID"), os.path.join(root, ".next", "BUILD_ID")):
        if os.path.exists(candidate):
            with open(candidate, encoding="utf-8") as fh:
                return fh.read().strip()
    return ""


def walk(root: str, build_id: str) -> dict[str, tuple[str, bool]]:
    out: dict[str, tuple[str, bool]] = {}
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root)
            if rel in EXCLUDED:
                continue
            normalised = rel.replace(build_id, "<BUILD_ID>") if build_id else rel
            with open(path, "rb") as fh:
                data = fh.read()
            out[normalised] = (hashlib.sha256(data).hexdigest(), bool(build_id) and build_id.encode() in data)
    return out


def json_key_diff(path_a: str, path_b: str, limit: int = 25) -> list[str]:
    """Name the keys that differ between two JSON files, not just that they differ.

    The comparison can say a file differs; it cannot say why, and on a failure the two
    trees die with the runner. So the difference is spelled out here, in the log, while
    both copies still exist. Bounded, because a whole-file dump helps nobody.
    """
    try:
        with open(path_a, encoding="utf-8") as fh:
            a = json.load(fh)
        with open(path_b, encoding="utf-8") as fh:
            b = json.load(fh)
    except (OSError, ValueError) as exc:
        return ["  (not comparable as JSON: %s)" % exc]
    out: list[str] = []

    def walk(x, y, path=""):
        if len(out) >= limit:
            return
        if isinstance(x, dict) and isinstance(y, dict):
            for key in sorted(set(x) | set(y)):
                here = path + "/" + key
                if key not in x:
                    out.append("  only in B: %s = %s" % (here, json.dumps(y[key])[:140]))
                elif key not in y:
                    out.append("  only in A: %s = %s" % (here, json.dumps(x[key])[:140]))
                else:
                    walk(x[key], y[key], here)
        elif isinstance(x, list) and isinstance(y, list):
            if x != y:
                out.append("  list differs at %s: A=%s B=%s"
                           % (path or "/", json.dumps(x)[:120], json.dumps(y)[:120]))
        elif x != y:
            out.append("  %s: A=%s B=%s" % (path or "/", json.dumps(x)[:120], json.dumps(y)[:120]))

    walk(a, b)
    if len(out) >= limit:
        out.append("  (stopped at %d differences)" % limit)
    return out or ["  (same parsed JSON; the bytes differ somewhere a parse does not show)"]


def compare(a_root: str, b_root: str) -> tuple[bool, list[str]]:
    """Return (reproducible, report lines)."""
    id_a, id_b = read_build_id(a_root), read_build_id(b_root)
    a, b = walk(a_root, id_a), walk(b_root, id_b)
    only_a = sorted(set(a) - set(b))
    only_b = sorted(set(b) - set(a))
    differing = sorted(k for k in set(a) & set(b) if a[k][0] != b[k][0])
    unexplained = [k for k in differing if not (a[k][1] or b[k][1])]

    lines = [
        "build ids: %s / %s" % (id_a or "(none)", id_b or "(none)"),
        "files compared: %d / %d" % (len(a), len(b)),
        "only in A: %d, only in B: %d" % (len(only_a), len(only_b)),
        "differing: %d, of which not explained by the build id: %d" % (len(differing), len(unexplained)),
    ]
    for label, items in (("ONLY_IN_A", only_a), ("ONLY_IN_B", only_b), ("UNEXPLAINED", unexplained)):
        if items:
            lines.append("%s (%d):" % (label, len(items)))
            lines.extend("  " + item for item in items[:40])
    ok = not only_a and not only_b and not unexplained
    if unexplained:
        # Keep the evidence in the log: the two trees are gone the moment this job ends.
        for item in unexplained[:10]:
            for root, label in ((a_root, "A"), (b_root, "B")):
                candidate = os.path.join(root, item)
                if os.path.exists(candidate):
                    with open(candidate, "rb") as fh:
                        digest = hashlib.sha256(fh.read()).hexdigest()
                    lines.append("KEY_DIFF %s [%s] sha256 %s size %d"
                                 % (item, label, digest, os.path.getsize(candidate)))
            lines.append("KEY_DIFF %s differences:" % item)
            lines.extend(json_key_diff(os.path.join(a_root, item), os.path.join(b_root, item)))
    lines.append("REPRODUCIBLE: %s" % ("yes" if ok else "NO"))
    return ok, lines


def self_test() -> int:
    """Prove both directions: an id-only difference passes, a real change fails and is named."""
    root = tempfile.mkdtemp(prefix="repro-selftest-")
    try:
        a, b = os.path.join(root, "a"), os.path.join(root, "b")
        for tree, build_id in ((a, "AAAABBBB"), (b, "CCCCDDDD")):
            os.makedirs(os.path.join(tree, ".next", "static", build_id))
            os.makedirs(os.path.join(tree, "public"))
            with open(os.path.join(tree, "BUILD_ID"), "w", encoding="utf-8") as fh:
                fh.write(build_id)
            with open(os.path.join(tree, "server.js"), "w", encoding="utf-8") as fh:
                fh.write("console.log('same');\n")
            with open(os.path.join(tree, "public", "logo.svg"), "w", encoding="utf-8") as fh:
                fh.write("<svg/>\n")
            # The id appears in the path and in the content, exactly as Next emits it.
            with open(os.path.join(tree, ".next", "static", build_id, "_buildManifest.js"), "w", encoding="utf-8") as fh:
                fh.write("self.__BUILD_MANIFEST=%s\n" % build_id)
        ok, lines = compare(a, b)
        if not ok:
            print("SELF-TEST FAILED: two trees that differ only by build id were reported different")
            print("\n".join(lines))
            return 1
        print("SELF-TEST: identical apart from the build id -> passes, as it must")

        # Now introduce a real nondeterminism in one file that ships.
        with open(os.path.join(b, "server.js"), "a", encoding="utf-8") as fh:
            fh.write("// built at 2026-12-20T00:00:00Z\n")
        ok, lines = compare(a, b)
        named = any("server.js" in line for line in lines)
        if ok or not named:
            print("SELF-TEST FAILED: a changed file in the release tree was not reported")
            print("\n".join(lines))
            return 1
        print("SELF-TEST: one changed file in the release tree -> fails and names server.js, as it must")

        # And a JSON file that differs in one key: the diff must name the key, not the file.
        for tree, size in ((a, 100), (b, 101)):
            with open(os.path.join(tree, ".next", "prerender-manifest.json"), "w", encoding="utf-8") as fh:
                json.dump({"routes": {"/": {"htmlSize": size}}}, fh, sort_keys=True)
        ok, lines = compare(a, b)
        if ok or not any("/routes///htmlSize" in line for line in lines):
            print("SELF-TEST FAILED: a differing JSON key was not named in the output")
            print("\n".join(lines))
            return 1
        print("SELF-TEST: a differing JSON key is named, as it must be")

        # And a file that exists in only one of the two trees.
        with open(os.path.join(b, "public", "extra.txt"), "w", encoding="utf-8") as fh:
            fh.write("only here\n")
        ok, lines = compare(a, b)
        if ok or not any("extra.txt" in line for line in lines):
            print("SELF-TEST FAILED: a file present in only one tree was not reported")
            print("\n".join(lines))
            return 1
        print("SELF-TEST: a file present in only one tree -> fails and names it, as it must")
        print("SELF-TEST PASS")
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[1] == "--self-test":
        return self_test()
    if len(argv) != 3:
        print(__doc__.strip(), file=sys.stderr)
        return 64
    ok, lines = compare(argv[1], argv[2])
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
