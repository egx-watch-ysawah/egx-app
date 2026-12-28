#!/usr/bin/env python3
"""apply_corrections.py MIRROR CORRECTIONS [--check]

Applies recorded corrections over the fetched fundamentals mirror. It runs AFTER the fetch and never inside it: the
fetch writes what the vendor says, this writes what we know to be right, so a daily refresh cannot undo a correction
and a correction cannot pretend to be the vendor's number.

Each correction names the code, the field, the corrected value, the source it came from with its date, and when it was
applied. A corrected stock carries an `overrides` map beside the value, so a reader comparing the app to a data
provider can tell which side is right without reading this code.

Prints three counts every run: applied, already current, not found. A not-found code is LOUD - it fails the job - so a
code that drops out of the vendor file cannot silently take its correction with it.

--check reports without writing; exit 1 when anything would change or a code is missing.
Stdlib only."""
import json, sys

def main(argv):
    if len(argv) < 3:
        raise SystemExit("usage: apply_corrections.py MIRROR CORRECTIONS [--check]")
    mirror_path, corr_path = argv[1], argv[2]
    check_only = '--check' in argv
    mirror = json.load(open(mirror_path, encoding='utf-8'))
    doc = json.load(open(corr_path, encoding='utf-8'))
    stocks = mirror.get('stocks') or {}
    applied, current, missing = [], [], []
    for c in doc.get('corrections') or []:
        code, field, value = c.get('code'), c.get('field'), c.get('value')
        if code not in stocks:
            missing.append(f"{code}.{field}")
            continue
        row = stocks[code]
        if row.get(field) == value and (row.get('overrides') or {}).get(field):
            current.append(f"{code}.{field}")
            continue
        if row.get(field) == value:
            current.append(f"{code}.{field}")
            # value already right (the vendor caught up): keep the record, no marker is needed
            continue
        vendor_value = row.get(field)
        row[field] = value
        row.setdefault('overrides', {})[field] = {
            'value': value, 'vendor_value': vendor_value,
            'source': c.get('source'), 'source_date': c.get('source_date'),
            'applied_at': c.get('applied_at'), 'why': c.get('why')}
        applied.append(f"{code}.{field}")
    print(f"corrections: {len(applied)} applied, {len(current)} already current, {len(missing)} not found")
    for x in applied: print(f"  applied {x}")
    for x in missing: print(f"  NOT FOUND {x} - the code is not in the mirror; remove the entry deliberately or fix the code")
    if not check_only and applied:
        json.dump(mirror, open(mirror_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    if missing:
        print("corrections: a recorded correction has no row to apply to")
        return 1
    if check_only and applied:
        print("corrections: --check would change the mirror")
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv))
