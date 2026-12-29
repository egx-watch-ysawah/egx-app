#!/usr/bin/env python3
"""test_blessed_session_guard.py: the guard must refuse the three things it exists to refuse, and allow the normal case.

Each case is a temporary root with a store/manifest.json and a fairvalue/data_publish.json, built to say one thing.
A guard that cannot fail is not a guard, so the three refusals are the point of this file.

Usage: python3 test_blessed_session_guard.py
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'scripts'))
from blessed_session_guard import verdict  # noqa: E402

FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def root_with(store_session, marker):
    tmp = tempfile.mkdtemp(prefix='bless-')
    os.makedirs(os.path.join(tmp, 'store'))
    os.makedirs(os.path.join(tmp, 'fairvalue'))
    rows = [{'code': 'A', 'status': 'normal', 'as_of': store_session}] if store_session else [{'code': 'A', 'status': 'none'}]
    json.dump({'rows': rows}, open(os.path.join(tmp, 'store', 'manifest.json'), 'w', encoding='utf8'))
    if marker is not None:
        json.dump(marker, open(os.path.join(tmp, 'fairvalue', 'data_publish.json'), 'w', encoding='utf8'))
    return tmp


def main():
    cases = []
    # 1. the normal case: the store and the marker agree
    cases.append(('equal', root_with('2026-12-28', {'checked': True, 'session': '2026-12-28'}), 'ok'))
    # 2. the fault: the store is ahead of anything blessed
    cases.append(('store ahead of the marker', root_with('2026-12-29', {'checked': True, 'session': '2026-12-28'}), 'refuse'))
    # 3. a store with a session and no marker at all
    cases.append(('no marker', root_with('2026-12-28', None), 'refuse'))
    # 4. a marker that says it was not checked
    cases.append(('marker not checked', root_with('2026-12-28', {'checked': False, 'session': '2026-12-28'}), 'refuse'))
    # 5. an empty store: nothing to publish, so allowed
    cases.append(('empty store', root_with('', {'checked': True, 'session': '2026-12-28'}), 'ok'))
    # 6. the store behind the marker: the site keeps what it has
    cases.append(('store behind the marker', root_with('2026-12-27', {'checked': True, 'session': '2026-12-28'}), 'ok'))

    try:
        for name, root, want in cases:
            got, reason = verdict(root)
            check('%s -> %s' % (name, want), got == want, reason[:110])
    finally:
        for _, root, _ in cases:
            shutil.rmtree(root, ignore_errors=True)

    # the real tree, read as it stands: whatever it says, it must say it without crashing
    got, reason = verdict(HERE)
    print('real tree: %s (%s)' % (got, reason[:140]))
    check('the real tree answers', got in ('ok', 'refuse'))
    print('')
    if FAILS:
        print('FAILED: %d case(s): %s' % (len(FAILS), ', '.join(FAILS)))
        return 1
    print('blessed session guard: 6 cases and the real tree held')
    return 0


if __name__ == '__main__':
    sys.exit(main())
