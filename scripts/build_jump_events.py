"""One jump, one record: turn the detector's legs into episodes with the pair inside them.

The detector writes `jumps_detail`, one entry per leg over 25 percent. An episode that drops and recovers therefore
appears twice, and a reader of the list cannot tell two events from one event seen from both sides. This script groups
the legs into episodes, keeps both legs inside the record, and gives each episode a cause or an explicit unknown.

It reads `scripts/jump_causes_audited.json` when that file exists. That file holds only causes established from a
company's disclosure and written up in ~/egx-scoring/corp-actions/; the script itself never asserts a cause it cannot
see in the bars.

Usage: python3 scripts/build_jump_events.py [root]
Idempotent: a second run writes the same bytes and reports zero changes.
"""
import json, glob, os, sys

MAX_SESSIONS = 4  # a reversal this close to the leg before it is the same episode
RESTORED = 0.05   # the level after the episode this close to the level before it means the print was undone

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
audit_path = os.path.join(root, 'scripts', 'jump_causes_audited.json')
audit = json.load(open(audit_path, encoding='utf-8')) if os.path.exists(audit_path) else {}


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def sign(x):
    return 1 if x > 0 else (-1 if x < 0 else 0)


def episodes_for(code, d):
    legs = d.get('jumps_detail') or []
    if not legs:
        return None
    pos = {b[0]: i for i, b in enumerate(d.get('bars') or [])}
    import datetime as _dt

    def gap_between(a, b):
        # sessions when both dates sit inside the stored bars, calendar days when a leg predates them
        if a in pos and b in pos:
            return pos[a] - pos[b]
        da = _dt.date.fromisoformat(a); db = _dt.date.fromisoformat(b)
        return abs((da - db).days)
    legs = sorted(legs, key=lambda x: x['date'])

    groups = []
    for leg in legs:
        if groups:
            last = groups[-1][-1]
            gap = gap_between(leg['date'], last['date'])
            if sign(leg['move']) == -sign(last['move']) and 0 <= gap <= MAX_SESSIONS:
                groups[-1].append(leg)
                continue
        groups.append([leg])

    out = []
    for g in groups:
        key = code + ' ' + g[0]['date']
        extra = (audit.get(key) or {}).get('extra_legs') or []
        if extra:
            g = sorted(g + extra, key=lambda x: x['date'])
        first, last = g[0], g[-1]
        cum = (last['to_close'] / first['from_close'] - 1) if first['from_close'] else None
        rec = {
            'first_date': first['date'],
            'last_date': last['date'],
            'legs': [{'date': l['date'], 'from_date': l['from_date'], 'from_close': l['from_close'],
                      'to_close': l['to_close'], 'move': l['move']} for l in g],
            'cum_move': None if cum is None else round(cum, 4),
        }
        if cum is not None and len(g) >= 2 and abs(cum) <= RESTORED:
            rec['cause'] = 'reversed_print'
            rec['cause_basis'] = 'the level after the episode is within %d percent of the level before it' % int(RESTORED * 100)
        elif len(g) >= 2:
            rec['cause'] = 'unresolved_partial_reversal'
            rec['cause_basis'] = 'the episode reverses only part of the move'
        else:
            rec['cause'] = 'unknown'
            rec['cause_basis'] = 'one leg and no reversal recorded within %d sessions' % MAX_SESSIONS
        a = audit.get(key)
        if a:
            rec['cause'] = a['cause']
            rec['cause_basis'] = a['cause_basis']
        out.append(rec)
    return out


files = changed = legs_in = eps_out = 0
for p in sorted(glob.glob(f'{root}/store/*.json')):
    name = os.path.basename(p)
    if name in ('index.json', 'manifest.json'):
        continue
    raw = open(p, encoding='utf-8').read()
    d = json.loads(raw)
    code = d.get('code') or name[:-5]
    eps = episodes_for(code, d)
    if eps is None:
        continue
    files += 1
    legs_in += sum(len(e['legs']) for e in eps)
    eps_out += len(eps)
    if d.get('jump_events') != eps:
        d['jump_events'] = eps
        open(p, 'w', encoding='utf-8').write(dump(d) + ('\n' if raw.endswith('\n') else ''))
        changed += 1

print('series with legs:', files, '| legs read:', legs_in, '| episodes written:', eps_out, '| files rewritten:', changed)
