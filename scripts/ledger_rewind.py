#!/usr/bin/env python3
"""ledger_rewind.py DATE [--root .]: one-off repair for signals_live_ledger.json. Sets official_through and processed_through back to DATE (a session that was fully
processed on complete data), drops entries fired after DATE and the partial / held / tv_chain / tv_reconcile state that came from an incomplete read, and keeps
everything else. The next signals_gen.py run then processes the later sessions again from the shared bar layer. Keeps the file's byte format (indent 1, trailing newline)."""
import argparse, json, os
def main(root, date):
    p = os.path.join(root, 'signals_live_ledger.json'); d = json.load(open(p, encoding='utf8'))
    n0 = len(d.get('entries') or []); d['entries'] = [e for e in d.get('entries') or [] if str(e.get('fired_at')) <= date]
    d['official_through'] = date; d['processed_through'] = date
    d['tv_reconcile'] = []; d['partial_sessions'] = []; d.pop('held_back', None); d['tv_chain'] = {'dates': [], 'gap': None}
    open(p, 'w', encoding='utf8').write(json.dumps(d, ensure_ascii=False, indent=1) + '\n')
    print('rewound to %s: entries %d -> %d' % (date, n0, len(d['entries'])))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('date'); ap.add_argument('--root', default='.'); a = ap.parse_args(); main(os.path.abspath(a.root), a.date)
