#!/usr/bin/env python3
"""Guard: a Telugu name is only Telugu, and the catalogue offers each name once.

Two things this pins.

1. NO ANNOTATION INSIDE A TELUGU VALUE. On 25 December six entries in
   `CASTE_NAMES.provisional` stored the note "transliteration, unconfirmed by the native
   check" INSIDE the value. Nothing rendered it, because CASTE_TELUGU reads only the
   `communities` block - which is exactly what made it a fuse rather than a fire: the day
   anyone spread the wrong block, a member's community name would print in Telugu script
   as an English sentence. The notes now live in `provisional_notes`, beside the values.

   The rule the guard enforces is narrower than "no Latin letters", on purpose: the site
   writes SC, ST, MBBS, PhD inside Telugu on purpose (a common English word stays Latin
   in a Telugu sentence), so those are allowed. What is not allowed is an English WORD -
   four or more Latin letters containing a lowercase letter - or a " - " separator, which
   is how a note gets appended. That catches the class rather than the six instances.

2. ONE ROW PER NAME. Moghal, Shaik and Sayyad are Mughal, Sheikh and Syed transliterated
   again; offering both asks a member to choose between two spellings of their own name.
   Khan is a surname and a title, not a community, and no source carries it as one.

Run: python backend/test_telugu_values_are_telugu.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

TELUGU = re.compile(r'[\u0C00-\u0C7F]')
ENGLISH_WORD = re.compile(r'[A-Za-z]{4,}')
ANNOTATION_SEPARATOR = ' - '

FAILS = []
CHECKS = [0]


def check(condition, message):
    CHECKS[0] += 1
    if not condition:
        FAILS.append(message)


def quoted_pairs(text):
    return re.findall(r'"([^"\n]*)"\s*:\s*"([^"\n]*)"', text)


# ---- 1. Telugu values carry no annotation ----------------------------------
td = open(os.path.join(ROOT, 'frontend/src/lib/telugu-data.ts'), encoding='utf-8').read()

scanned = 0
for block_name in ('communities', 'provisional'):
    m = re.search(r'"%s":\s*\{(.*?)\n  \},?' % block_name, td, re.S)
    check(m is not None, 'the %r block is missing from CASTE_NAMES' % block_name)
    if not m:
        continue
    for name, value in quoted_pairs(m.group(1)):
        if not TELUGU.search(value):
            continue
        scanned += 1
        check(ANNOTATION_SEPARATOR not in value,
              'CASTE_NAMES.%s[%r] carries an annotation separator inside the value: %r' % (block_name, name, value))
        check(not ENGLISH_WORD.search(value),
              'CASTE_NAMES.%s[%r] carries an English word inside a Telugu value: %r' % (block_name, name, value))

check(scanned >= 80, 'only %d Telugu values were scanned; the parser has stopped reading the file' % scanned)

# Every annotated entry keeps its note, so moving the note did not lose it.
# The six names are listed here rather than discovered in the file. A check that only
# runs where a row exists makes the NUMBER of checks depend on the tree being tested,
# and two runs then stop being comparable: this guard read 185 checks on main and 192
# on the patched tree, which tells a reviewer the answer in the count instead of in the
# result. A missing note is now a failure, not an absence.
NOTE_NAMES = ('Agnikula Kshatriya', 'Kshatriya', 'Valmiki',
              'Mangali', 'Vysya', 'Viswakarma')
notes = re.search(r'"provisional_notes":\s*\{(.*?)\n  \},', td, re.S)
check(notes is not None, 'provisional_notes is missing; the notes were dropped rather than moved')
note_map = dict(quoted_pairs(notes.group(1))) if notes else {}
for name in NOTE_NAMES:
    check(name in note_map, 'provisional_notes has no entry for %r' % name)
    check(bool(note_map.get(name, '').strip()), 'provisional_notes[%r] is empty' % name)

# ---- 2. one row per name ---------------------------------------------------
catalog = json.load(open(os.path.join(ROOT, 'backend/community_catalog.json'), encoding='utf-8'))
muslim = catalog.get('muslim_subcastes') or {}
offered = {value for values in muslim.values() for value in values}
for duplicate in ('Moghal', 'Shaik', 'Sayyad'):
    check(duplicate not in offered,
          '%r is offered as a sub-community; it is a second spelling of a name already offered' % duplicate)
check('Khan' not in offered,
      "'Khan' is offered as a sub-community; it is a surname and a title, and no source carries it as a community")

for canonical in ('Mughal', 'Sheikh', 'Syed'):
    check(canonical in muslim, '%r is missing as a Muslim community row' % canonical)

print('%d checks, %d failed' % (CHECKS[0], len(FAILS)))
for failure in FAILS:
    print('  FAIL:', failure)
sys.exit(1 if FAILS else 0)
