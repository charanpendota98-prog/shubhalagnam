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

# every annotated entry keeps its note, so moving the note did not lose it
notes = re.search(r'"provisional_notes":\s*\{(.*?)\n  \},', td, re.S)
check(notes is not None, 'provisional_notes is missing; the notes were dropped rather than moved')
if notes:
    note_pairs = quoted_pairs(notes.group(1))
    check(len(note_pairs) == 6, 'provisional_notes holds %d notes, expected 6' % len(note_pairs))
    for name, note in note_pairs:
        check(bool(note.strip()), 'provisional_notes[%r] is empty' % name)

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

# ---- 3. the denomination map covers the field, and the four flagged rows say why ----
denoms = re.search(r'CHRISTIAN_DENOMINATIONS:\s*string\[\]\s*=\s*sortUniqueOptions\(\[([^\]]*)\]\)', td, re.S)
offered_denominations = re.findall(r'"([^"]+)"', denoms.group(1)) if denoms else []
check(len(offered_denominations) == 12, 'the denomination list holds %d values, expected 12' % len(offered_denominations))

tel = re.search(r'DENOMINATION_TELUGU:\s*Record<string, string> = \{(.*?)\n\};', td, re.S)
check(tel is not None, 'DENOMINATION_TELUGU is missing')
denom_telugu = dict(quoted_pairs(tel.group(1))) if tel else {}
for value in offered_denominations:
    check(value in denom_telugu, 'the denomination %r has no Telugu entry, so it would print English' % value)
for value, label in denom_telugu.items():
    if TELUGU.search(label):
        check(ANNOTATION_SEPARATOR not in label,
              'DENOMINATION_TELUGU[%r] carries an annotation separator: %r' % (value, label))
        check(not ENGLISH_WORD.search(label),
              'DENOMINATION_TELUGU[%r] carries an English word inside a Telugu value: %r' % (value, label))
check(denom_telugu.get('Born Again') == 'Born Again',
      "'Born Again' should stay in Latin: Telugu Christians say it in English, so the Latin form is the spoken form - docs/telugu-vocabulary.json, the decided rule, would otherwise write it బార్న్ ఎగైన్, which nobody says")

notes_block = re.search(r'DENOMINATION_NOTES:\s*Record<string, string> = \{(.*?)\n\};', td, re.S)
check(notes_block is not None, 'DENOMINATION_NOTES is missing')
denom_notes = dict(quoted_pairs(notes_block.group(1))) if notes_block else {}
for flagged in ('Born Again', 'Brethren', 'Seventh-day Adventist', 'Other denomination'):
    check(flagged in denom_notes, 'the flagged denomination %r has no note saying what it is' % flagged)

print('%d checks, %d failed' % (CHECKS[0], len(FAILS)))
for failure in FAILS:
    print('  FAIL:', failure)
sys.exit(1 if FAILS else 0)
