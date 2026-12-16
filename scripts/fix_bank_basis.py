#!/usr/bin/env python3
# one-off: put the five bank cards (FAIT SAUD ADIB COMI HDBK) on the feed basis in fairvalue/pilot_peer_bvps.json. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_bank_basis.py (idempotent). Usage: python3 scripts/fix_bank_basis.py <root>
CIEB: the frozen factors of FAIT SAUD ADIB COMI HDBK CANA came from CIEB's own printed table; the other bank cards (CANA EXPA FAIT HDBK) use the feed basis for the same stocks.
Feed basis everywhere (option A): CIEB takes the same factors as the CANA / EXPA tables (CANA from EXPA's table, the rest from CANA's).
Also: the English peer_stats.note of CANA EXPA FAIT HDBK carried old per-card numbers; the numbers are removed, nothing else in the clause changes."""
import json, sys
root = sys.argv[1]; p = root + '/fairvalue/pilot_peer_bvps.json'; raw = open(p, encoding='utf-8').read(); d = json.loads(raw); R = d['rows']; n = 0
for pc in ('FAIT', 'SAUD', 'ADIB', 'COMI', 'HDBK'):
    new = R['CANA'][pc]
    if R['CIEB'][pc] != new: R['CIEB'][pc] = dict(new); n += 1; print('CIEB', pc, '->', round(new['bvps'], 4))
new = R['EXPA']['CANA']
if R['CIEB']['CANA'] != new: R['CIEB']['CANA'] = dict(new); n += 1; print('CIEB CANA ->', round(new['bvps'], 4))
if n: open(p, 'w', encoding='utf-8').write(json.dumps(d, indent=1, ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else ''))
NOTE = 'canonical bank P/B table (feed basis); EXPA/FAIT share counts unconfirmed/inferred; HDBK aggregated unconfirmed; NBKE not in table'
for c in ('CANA', 'EXPA', 'FAIT', 'HDBK'):
    f = root + '/studies_rest/studies_rest/pb/' + c + '.json'; r2 = open(f, encoding='utf-8').read(); k = json.loads(r2)
    if k['peer_stats'].get('note') != NOTE:
        assert k['peer_stats']['note'].startswith('canonical bank P/B table'); k['peer_stats']['note'] = NOTE
        open(f, 'w', encoding='utf-8').write(json.dumps(k, indent=2, ensure_ascii='\\u' in r2) + ('\n' if r2.endswith('\n') else '')); print(c, 'note')
