#!/usr/bin/env python3
"""valuation_method_queue.py: write the valuation-method queue, with a reason a person can act on.

WHY (main, 1 January 2027). VALUATION_METHOD_UNMAPPED.json carried 216 entries and ONE reason, identical on every
one of them: "basis does not map to a named method". A queue where every entry says the same thing has thrown away
the only information that would let anybody work through it, so the classification had to be reconstructed by hand
from the basis field. That reconstruction found the shape: 93 entries name a book-value multiple, 73 an earnings
multiple, 16 the coverage set, and 25 are not valuation decisions at all (a card that records a point, a withdrawn
trailing figure, a withheld band). Two families cover 77 percent of the population.

WHAT THIS WRITES, AND WHY EACH SECTION IS SEPARATE:

  pending_write  the basis names ONE family and the method is therefore known; the page does not carry it yet. The
                 builder writes valuation_method when the specs land, and the specs are not in this repository, so
                 these pages cannot be rebuilt here. They are work that is waiting on a page write, not a decision
                 nobody has taken, and counting them with the refusals hid that.
  not_a_method   the basis starts with "none" - a recorded point, a withdrawn trailing figure, a withheld band. There
                 is no method to derive because the card does not carry a valuation. These were 25 of the 216 and
                 they are not refusals: they belong in their own list, so the queue stops counting them as work.
  refused        everything else, each carrying its own basis wording as the reason. A basis that names two families
                 is refused rather than resolved by preference: this script does not guess which one a page meant.

The classifier reads the basis the card already prints. It does not decide anything about a company.

Usage: python3 scripts/valuation_method_queue.py [ROOT] [--check]
  --check exits 1 when the file on disk is not what this script would write, so a stale queue fails a build
          instead of being discovered months later.
"""
import datetime
import importlib.util
import json
import os
import sys

NONE_PREFIX = 'none'


def _builder(root):
    """The builder owns the family patterns, so this script and the builder cannot drift apart on what a basis names."""
    spec = importlib.util.spec_from_file_location('study_page_build', os.path.join(root, 'scripts', 'study_page_build.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def classify(basis, spb):
    """(section, method, reason) for one card basis. Deterministic, and it never picks between two families."""
    b = str(basis or '').strip()
    if not b or b.lower().startswith(NONE_PREFIX):
        return 'not_a_method', None, 'no valuation on the card: %s' % (b or '(empty basis)')
    hits = spb.valuation_families(b)
    if len(hits) > 1:
        return 'refused', None, 'names more than one basis family (%s), so this script will not choose: %s' % (', '.join(hits), b)
    if len(hits) == 1:
        return 'pending_write', hits[0], 'derives %s, and the page does not state it yet: %s' % (hits[0], b)
    return 'refused', None, 'names no known basis family: %s' % b


def build(root):
    spb = _builder(root)
    ready = list(json.load(open(os.path.join(root, 'studies_rest/studies_rest/pages/index.json')))['ready'])
    out = {'what': 'Every ready study page whose page does not yet state the valuation method its own card basis names, '
                   'plus the pages whose basis is not a valuation at all and the pages whose basis names no family this '
                   'repo maps. Written by scripts/valuation_method_queue.py; do not hand-edit.',
           'generated': datetime.date.today().isoformat(),
           'rule': 'The method is derived from the pb card basis, which the card already prints. Three families are '
                   'recognised today (pb_range, pe_range, coverage_multiple) plus the three bank phrases the builder '
                   'carries. A basis naming two families is refused rather than resolved by preference, and a basis '
                   'naming none is refused with its own wording as the reason.',
           'counts': {},
           'pending_write': [], 'not_a_method': [], 'refused': []}
    for c in ready:
        p = os.path.join(root, 'studies_rest/studies_rest/pb', c + '.json')
        basis = ''
        if os.path.exists(p):
            basis = str(json.load(open(p)).get('basis') or '')
        # A PAGE THAT ALREADY STATES THE METHOD ITS BASIS DERIVES IS NOT IN THE QUEUE. Without this the ten bank pages
        # that were mapped on 19 December came back as pending, because their basis names a book-value family too.
        page = os.path.join(root, 'studies_rest/studies_rest/pages', c + '.json')
        stated = None
        if os.path.exists(page):
            stated = (json.load(open(page)).get('stocks') or {}).get(c, {}).get('valuation_method')
        if stated and stated == spb.derive_valuation_method(basis):
            continue
        section, method, reason = classify(basis, spb)
        entry = {'code': c, 'reason': reason, 'basis': basis}
        if method:
            entry['method'] = method
        if stated and stated != method:
            entry['page_states'] = stated
            entry['reason'] = 'the page states %s and the basis derives %s: %s' % (stated, method, basis)
        out[section].append(entry)
    out['counts'] = {'ready_pages': len(ready), 'pending_write': len(out['pending_write']),
                     'not_a_method': len(out['not_a_method']), 'refused': len(out['refused'])}
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    check = '--check' in sys.argv[1:]
    root = args[0] if args else '.'
    path = os.path.join(root, 'VALUATION_METHOD_UNMAPPED.json')
    fresh = build(root)
    if check:
        try:
            on_disk = json.load(open(path, encoding='utf-8'))
        except Exception as e:
            print('FAIL valuation_method_queue: cannot read %s (%s)' % (path, e))
            return 1
        a = {k: on_disk.get(k) for k in ('pending_write', 'not_a_method', 'refused')}
        b = {k: fresh[k] for k in ('pending_write', 'not_a_method', 'refused')}
        if a != b:
            print('FAIL valuation_method_queue: %s is not what this script would write; run it without --check' % path)
            return 1
        print('PASS valuation_method_queue: the queue on disk matches the cards (%d pending, %d not-a-method, %d refused)'
              % (len(fresh['pending_write']), len(fresh['not_a_method']), len(fresh['refused'])))
        return 0
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(fresh, f, ensure_ascii=False, indent=1, sort_keys=False)
        f.write('\n')
    print('valuation_method_queue: %d ready pages -> %d pending write, %d not a method, %d refused'
          % (fresh['counts']['ready_pages'], len(fresh['pending_write']), len(fresh['not_a_method']), len(fresh['refused'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
