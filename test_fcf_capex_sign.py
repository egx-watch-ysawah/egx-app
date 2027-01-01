#!/usr/bin/env python3
"""test_fcf_capex_sign.py: capex is the cash spent, and the free cash flow is the three figures the record carries.

The rule (main, 1 January 2027, from the reader's finding): fifteen records held a bracketed outflow as a negative capex,
which adds to free cash flow instead of subtracting. That is not fifteen errors, it is one convention - a sign read off the
page's brackets instead of off the field - and a build that cannot see it will produce the next fifteen the same way.

Two checks, both against the record's own three fields and neither needing a page:
1. a record whose capex is negative fails. capex is the cash spent; the page's brackets are not the field's sign.
2. a record whose fcf is not ocf - capex fails. That one catches the whole class even if a sign slips back, because it
   compares the three figures the record already carries.

The failure message is the reader's own line, because it names the cause.

Run: python3 test_fcf_capex_sign.py
"""
import json
import os
import sys

# THE PATH IS OVERRIDABLE SO THE GUARD CAN BE MADE TO BITE ON PURPOSE (test_shard_adapter.py does exactly that): a check
# that has never failed on a known-bad input is a claim, not a check.
CR = os.environ.get('CR_PATH') or 'fairvalue/capital_returns.json'
CAPEX_LINE = 'capex is the cash spent; the page\'s brackets are not the field\'s sign.'

# THE FINDING THE OLD SKIP HID (main, 1 January 2027). A record with a numeric free cash flow and no ocf or capex is not
# "nothing to check": it is the exact shape a reader produces when it holds the answer and not the working, and it is the
# shape that would have arrived with 32 figures from a shard carrying no ocf and no capex. The card cannot print those
# figures, so the data must not pretend it can. The population below is frozen at tonight's 63, which are already honest
# on the card - each prints the sentence that says the two lines are not recorded. A code OUTSIDE this list that carries
# a figure without its inputs FAILS the build, so the class cannot grow quietly; a code inside it that gains its inputs is
# printed as ready to come out, because the list is meant to shrink to nothing and a baseline nobody prunes is a lie.
NO_INPUTS_BASELINE = ('AALR', 'ADPC', 'ADRI', 'AFDI', 'AIDC', 'AIH', 'ALUM', 'AMII', 'AMPI', 'ARCC', 'AREH', 'ASPI', 'ATQA', 'BIGP', 'BINV', 'BQDC', 'BTFH', 'CANA', 'CEFM', 'CERA', 'CICH', 'CLHO', 'CNFN', 'COMI', 'COPR', 'COSG', 'CPCI', 'CPME', 'CRST', 'DSCW', 'EAST', 'EEII', 'EFIC', 'EFID', 'EFIH', 'EGAS', 'EGBE', 'EHDR', 'EPCO', 'FNAR', 'GBCO', 'GIHD', 'GRCA', 'HDBK', 'ICFC', 'IEEC', 'JUFO', 'MASR', 'OCDI', 'OIH', 'ORAS', 'ORHD', 'POUL', 'PRMH', 'RKAZ', 'RREI', 'RUBX', 'SCEM', 'SCFM', 'SCTS', 'SWDY', 'TMGH', 'UNIP')

fails = 0


def report(ok, name, detail=''):
    global fails
    if not ok:
        fails += 1
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, ('  ' + detail) if not ok and detail else ''))


def num(v):
    """A figure the record carries, or None. Booleans are not figures and strings are not read as numbers: a value that is
    not a number is a missing value here, not a zero."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def figures(rec):
    """(ocf, capex, fcf) from whichever of the two shapes the record uses: an fcf object carrying all three, or a bare fcf
    value beside top-level ocf and capex. Returns None for a field the record does not carry."""
    fcf = rec.get('fcf')
    if isinstance(fcf, dict):
        return num(fcf.get('ocf')), num(fcf.get('capex')), num(fcf.get('value'))
    return num(rec.get('ocf')), num(rec.get('capex')), num(fcf)


def main():
    cr = json.load(open(CR, encoding='utf-8'))
    negative = []
    broken = []
    carried = 0
    no_inputs = []
    for code, rec in sorted(cr.items()):
        if not isinstance(rec, dict):
            continue
        ocf, capex, fcf = figures(rec)
        if capex is None and fcf is None:
            continue
        carried += 1
        if capex is not None and capex < 0:
            negative.append((code, capex))
        # A FIGURE WITHOUT ITS WORKING IS A FINDING, NOT A SKIP: it is counted here and named below.
        if fcf is not None and (ocf is None or capex is None):
            no_inputs.append(code)
        # the identity is checked where the record carries all three; where it carries two, the missing one is absent
        # rather than zero, so there is nothing to compare and it is counted as not carried instead of passing silently
        if ocf is not None and capex is not None and fcf is not None:
            tol = max(1.0, abs(ocf) * 1e-9)
            if abs(fcf - (ocf - capex)) > tol:
                broken.append((code, ocf, capex, fcf, round(fcf - (ocf - capex), 2)))
    new_no_inputs = [c for c in no_inputs if c not in NO_INPUTS_BASELINE]
    ready = [c for c in NO_INPUTS_BASELINE if c not in no_inputs]
    report(not negative, 'no record holds a negative capex  ' + CAPEX_LINE,
           json.dumps(negative, ensure_ascii=False)[:900])
    report(not new_no_inputs,
           'no free cash flow outside the frozen baseline is carried without its ocf and capex  '
           '(a figure the card cannot print is not a figure the data may claim)',
           json.dumps(new_no_inputs, ensure_ascii=False)[:900])
    report(not broken, 'every free cash flow is its own ocf less its own capex  (code, ocf, capex, fcf, difference)',
           json.dumps(broken, ensure_ascii=False)[:900])
    print('  %d record(s) carry a free-cash-flow figure; %d negative capex, %d that do not subtract, '
          '%d with no ocf or capex (%d of them in the frozen baseline, %d ready to come out of it)'
          % (carried, len(negative), len(broken), len(no_inputs), len(no_inputs) - len(new_no_inputs), len(ready)))
    print('\n%d failure(s)' % fails)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
