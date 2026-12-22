"""The privacy policy states what closing an account keeps, and what it refuses.

The close screen tells a member three things the policy has to back: the records
are kept, the number cannot be used to register again while the account is
closed, and signing in restores it. A policy page that stays silent makes the
screen the only place the rule is written, which is how a member ends up reading
a promise the product never made. This asserts the page says the same thing, in
both languages, and that the Telugu rights section is not an empty heading.

Run from the repository root: python backend/test_privacy_close_copy.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "frontend" / "src" / "app" / "(telugu)" / "privacy" / "page-client.tsx"

PASS, FAIL = [], []


def check(name: str, ok: bool, detail: str = "") -> None:
    if ok:
        PASS.append(name)
        print(f"  ✅ {name}")
    else:
        FAIL.append(name)
        print(f"  ❌ {name}{(' - ' + detail) if detail else ''}")


source = PAGE.read_text(encoding="utf-8") if PAGE.exists() else ""
print("=== 1. The page exists and its rights section is filled in both languages ===")
check("the privacy page exists in the tree", bool(source))

te_rights = source.split('"8. మీ హక్కులు"', 1)
en_rights = source.split('"8. Your rights"', 1)
check("the Telugu rights section is present", len(te_rights) == 2)
check("the English rights section is present", len(en_rights) == 2)
# An empty section is a heading with no bullets under it: the live Telugu page
# shipped exactly that, so the check is that bullets follow the heading.
te_body = te_rights[1][:1200] if len(te_rights) == 2 else ""
en_body = en_rights[1][:1200] if len(en_rights) == 2 else ""
check("the Telugu rights section has content", "<li>" in te_body, "no list item after the heading")
check("the English rights section has content", "<li>" in en_body, "no list item after the heading")

print("=== 2. The retention sentence is the one the close dialog uses ===")
check("the page keeps the dialog's English retention words",
      "We keep your name, phone, photographs and records" in source)
check("the page keeps the dialog's Telugu retention words",
      "మీ పేరు, ఫోన్, ఫొటోలు, రికార్డులు మా దగ్గర ఉంచుతాం" in source)

print("=== 3. The number rule and the way back are on the page, in both languages ===")
check("the page says the number cannot register again",
      "cannot be used to register a new account" in source)
check("the page says the same in Telugu", "కొత్త ఖాతా తెరవలేరు" in source)
check("the page says signing in restores the profile",
      "sign in again with your phone and password" in source)
check("the page says the same in Telugu", "సైన్ ఇన్ అయి" in source)

print("=== 4. The page still does not promise an erasure the product cannot perform ===")
check("the page says there is no self-service erase",
      "There is no self-service erase" in source)
check("the page keeps erasure a separate request",
      "erasure request" in source)

print()
print(f"{len(PASS)} passed, {len(FAIL)} failed")
if FAIL:
    for name in FAIL:
        print("  FAILED:", name)
    sys.exit(1)
