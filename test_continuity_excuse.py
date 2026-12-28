#!/usr/bin/env python3
"""test_continuity_excuse.py: the excuse rule proves both halves, or it proves nothing.

A gate that can only be satisfied is the fault this whole day was made of, so this test does not stop at "a code with
a printed reason is excused". It builds a tree with four codes behind the session and asserts the exact split:
  A  recorded reason + printed sentence      -> excused
  B  recorded reason, nothing printed        -> REFUSED (the store's word alone is not the reader being told)
  C  no continuity record at all             -> REFUSED
  D  continuity with a reason but no kind    -> REFUSED (half a record is not a record)
and that a code that is not behind is never mentioned, because the gate is asked about the codes it found behind.
"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
import continuity_excuse as CE

def build(root):
    os.makedirs(os.path.join(root, 'store'), exist_ok=True)
    os.makedirs(os.path.join(root, 'fairvalue'), exist_ok=True)
    def store(code, cont):
        d = {'code': code, 'bars': [['2026-12-16', 1, 1, 1, 1, 10]], 'segments': []}
        if cont is not None: d['continuity'] = cont
        json.dump(d, open(os.path.join(root, 'store/%s.json' % code), 'w', encoding='utf8'))
    reason = 'store ends 2026-12-16, not 2026-12-27, so appending 2026-12-28 would skip 2026-12-27'
    store('A', {'kind': 'store_behind', 'reason': reason})
    store('B', {'kind': 'store_behind', 'reason': reason})
    store('C', None)
    store('D', {'reason': reason})
    slim = {'rows': {'A': {'feed_status_ar': 'صفوف التداول عندنا آخرها إقفال 16 ديسمبر 2026'},
                     'B': {},
                     'C': {'feed_status_ar': 'صفوف التداول عندنا آخرها إقفال 16 ديسمبر 2026'},
                     'D': {'feed_status_ar': 'صفوف التداول عندنا آخرها إقفال 16 ديسمبر 2026'}}}
    json.dump(slim, open(os.path.join(root, 'fairvalue/ranges_slim.json'), 'w', encoding='utf8'), ensure_ascii=False)

fails = 0
def check(cond, msg):
    global fails
    print(('PASS ' if cond else 'FAIL ') + msg)
    if not cond: fails += 1

root = tempfile.mkdtemp()
build(root)
exc, ref = CE.split(root, ['A', 'B', 'C', 'D'])
check(sorted(exc) == ['A'], 'A is excused: a recorded reason and a sentence a reader can see (%s)' % sorted(exc))
check([c for c, _ in ref] == ['B', 'C', 'D'], 'B, C and D are refused, so the gate still refuses (%s)' % [c for c, _ in ref])
check('printed' in ref[0][1] or 'ranges_slim' in ref[0][1], 'B is refused for the page, not for the record: %s' % ref[0][1])
check('no reason recorded' in ref[1][1], 'C is refused for having no record: %s' % ref[1][1])
check('no reason recorded' in ref[2][1], 'D is refused for a record with no kind: %s' % ref[2][1])

# the excuse is attached to the code, never to the state: the same tree, a code that is not behind is not mentioned
exc2, ref2 = CE.split(root, [])
check(exc2 == {} and ref2 == [], 'no codes behind, no excuses and no refusals')
exc3, ref3 = CE.split(root, ['A'])
check(list(exc3) == ['A'] and ref3 == [], 'the excuse does not leak: A alone is excused, nothing else is spoken about')

# a missing tree is not an excuse
exc4, ref4 = CE.split(os.path.join(root, 'nope'), ['A'])
check(exc4 == {} and [c for c, _ in ref4] == ['A'], 'a tree that cannot be read excuses nothing')

print('FAILED %d' % fails if fails else 'all assertions passed')
sys.exit(1 if fails else 0)
