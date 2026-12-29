#!/usr/bin/env python3
"""A refused market-assumption note says so ON THE PAGE, in a sentence that blames the note and not the page.

WHY (main, 29 December 2026). market_assumption_note.py refuses five notes because a percentage against their base case
means nothing, or because the note points at a best case the page does not compute. Refusing is right; refusing
silently is not, because the reader then meets a sentence full of numbers nobody can recompute with no word about it.
The writer now sets market_assumption.note_stale_ar and v7.tsx prints it above the note.

The wording is the part worth guarding: it says the NOTE IS OLD, never that the page is broken. A reader who reads
"not updated" learns to distrust the number; a reader who reads "error" learns to distrust the page.

Exit 1 on any failure. Read-only: it imports the writer and reads the page component, it never writes.
"""
import importlib.util
import io
import os
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
bad = 0


def t(name, cond, extra=''):
    global bad
    print(('PASS ' if cond else 'FAIL ') + name, '' if cond else extra)
    if not cond:
        bad += 1


spec = importlib.util.spec_from_file_location('man', os.path.join(ROOT, 'scripts', 'market_assumption_note.py'))
man = importlib.util.module_from_spec(spec)
spec.loader.exec_module(man)

BASE = ('الملاحظة دي مش متجددة: الحالة الأساسية %s جنيه، فالنسبة عليها مالهاش معنى. '
        'الرقم اللي في النص من يوم كتابته.')
BEST = ('الملاحظة دي مش متجددة: بتشير لحالة أحسن مش محسوبة على الصفحة، '
        'فمفيش رقم تاني على الصفحة تشاور عليه.')

# 1. the two reason shapes map to the two sentences main approved, with the page's own base case in the first
t('S1 a base case that cannot carry a percentage gets the base sentence, with the base case in it',
  man.stale_sentence(['the base case is 0.0009, so a percentage against it means nothing']) == BASE % '0.0009',
  man.stale_sentence(['the base case is 0.0009, so a percentage against it means nothing']))
t('S2 a negative base case keeps its sign',
  man.stale_sentence(['the base case is -0.2840, so a percentage against it means nothing']) == BASE % '-0.2840')
t('S3 a note pointing at a case the page does not compute gets the second sentence',
  man.stale_sentence(['the note names a best case and the page computes no second case to point at']) == BEST)

# 2. the sentences say the note is old, and never that the page is broken
for s in (BASE % '0.0009', BEST):
    t('S4 the sentence blames the note, not the page: ' + s[:28] + '…', 'مش متجددة' in s and 'خطأ' not in s and 'غلط' not in s)

# 3. the writer puts the field on a refusal and takes it off again when the note refreshes
src = io.open(os.path.join(ROOT, 'scripts', 'market_assumption_note.py'), encoding='utf-8').read()
t('W1 a refusal writes note_stale_ar', "ma['note_stale_ar'] = want" in src)
t('W2 a note that refreshes again loses the field', "ma.pop('note_stale_ar', None)" in src)
t('W3 the refusal count and the marked count are both printed', 'marked on the page as an old note' in src)

# 4. the page prints it, above the note it is about
v7 = io.open(os.path.join(ROOT, 'v7.tsx'), encoding='utf-8').read()
i_stale = v7.find('note_stale_ar')
i_note = v7.find('{!shared && n.note_ar ?')
t('V1 the page renders note_stale_ar', i_stale > 0)
t('V2 and renders it before the note itself', 0 < i_stale < i_note if i_note > 0 else False)
t('V3 with a marker a DOM check can find', 'data-note-stale="1"' in v7)

print('note stale: %d assertion(s) failed' % bad)
sys.exit(1 if bad else 0)
