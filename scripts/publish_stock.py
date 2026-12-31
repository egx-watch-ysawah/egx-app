#!/usr/bin/env python3
"""publish_stock.py CODE: is this stock finished, and may it publish?

ONE ENTRY POINT, FIVE THINGS, ONE ANSWER. A stock is taken once and comes out finished: the two numbers, the verdict,
the per-number arrow, the prose converted to shape, and the rest of the page unchanged. This refuses unless all five
are present and names the ones that are not. There is no flag to force it: a publish path that can be told to skip a
check is the failure this file exists to stop, and the only way past a refusal is to finish the stock.

Exit 0 and READY when all five are there; exit 1 with the missing list otherwise. Exit 2 when the code cannot be read
at all - a check that cannot see its subject has not checked it.

Usage: python3 scripts/publish_stock.py CODE [--root .] [--json]
"""
import argparse, json, os, re, subprocess, sys

# THE ELEVEN, IN THE ORDER HE WROTE THEM (main, 28 December 2026). A runner that checks five and reports eleven is the
# same fault as a prose check with no caller, so every one of the eleven is printed on every run with what happened to
# it: checked and present, checked and missing, or NOT CHECKED YET with the reason. Silence is not an option.
ELEVEN = (
    ('1_price', 'a real close with its date and the source on the record'),
    ('2_statements', 'the latest published statements with source and statement date'),
    ('3_shares', 'the share count after rights and splits, checked against the statements'),
    ('4_numbers', 'earnings, book value, ROCE or ROE, FCF, multiples'),
    ('5_peers_range', 'the range when the peers are enough, a written reason when they are not'),
    ('6_verdict', 'one of ادخل / استنى / متدخلش with one reason sentence'),
    ('7_arrow', 'three one-line answers beside every number'),
    ('8_prose', 'a number written once, an absence as a chip'),
    ('9_reference', 'the whole page against the COMI/TMGH reference'),
    ('10_qa', 'the المجلس الدولي review and QA'),
    ('11_page_unchanged', 'the page unchanged under the record'),
)
# A CHECK THAT IS NOT WIRED SAYS SO BY NAME. An empty tuple here would have printed "ok" for a check this file never
# runs, which is the exact fault the gate exists to stop: a report that says ok where nothing looked.
NOT_YET = {
    '1_price': 'not checked yet: the price and its date are read from the card, but the source is not on the record',
    '2_statements': 'not checked yet: the statement period and date are prose on the page, not a checked field',
    '3_shares': 'not checked yet: the share count is prose on the page, not a field',
    '9_reference': 'not checked yet: the COMI/TMGH reference is not a record in the tree',
    '10_qa': 'not checked yet: the QA record has not been identified as data',
}
ARROW_PREFIX = ('معناها', 'بتأثر', 'مقارنة')
# A number the record may carry as a value, or as a refusal with its reason: a refusal is a decision, a blank is not.
NUMBERS = ('roce', 'fcf')


def load(root, rel):
    try:
        return json.load(open(os.path.join(root, rel), encoding='utf-8'))
    except Exception:
        return None


def numbers(rec, missing):
    """The two numbers: a value, or a refusal that says why. Neither is a blank."""
    for k in NUMBERS:
        b = rec.get(k) or {}
        if isinstance(b.get('value'), (int, float)):
            continue
        if b.get('refused') and str(b.get('reason_ar') or '').strip():
            continue
        missing.append('%s: %s has neither a value nor a refusal with a reason' % ('roce_fcf', k))


WORDS = ('\u0627\u062f\u062e\u0644', '\u0627\u0633\u062a\u0646\u0649', '\u0645\u062a\u062f\u062e\u0644\u0634')


def verdict(root, code, missing):
    """THE WORD COMES FROM THE FILE THE READER'S CHIP IS DRAWN FROM (main, 31 December 2026).

    The chip on the card is drawn from fairvalue/verdicts.json, so the finish line reads the same file: a check that
    reads a different file from the one the page draws from can refuse a card whose chip renders, and pass one whose
    chip does not - which is exactly what this check did while it read the record's verdict block.

    A word is one of the three, with its reason sentence beside it in the same file. A record the rule refused is NOT
    finished: a refusal is a recorded judgment, not a word. A record with neither is refused by name here rather than
    passing quietly, and a record absent from verdicts.json fails - the gate never passes a card on the record alone.
    """
    vj = load(root, 'fairvalue/verdicts.json') or {}
    words = vj.get('words') or {}
    why_ar = vj.get('why_ar') or {}
    refused = vj.get('refused') or {}
    w = str(words.get(code) or '').strip()
    if w in WORDS:
        if not str(why_ar.get(code) or '').strip():
            missing.append('verdict: %s carries \u00ab%s\u00bb with no reason sentence in verdicts.json' % (code, w))
    elif w:
        missing.append('verdict: %s carries \u00ab%s\u00bb, which is not one of the three words' % (code, w))
    elif code in refused:
        missing.append('verdict: refused by the rule in verdicts.json (%s)' % str(refused.get(code) or '')[:60])
    else:
        missing.append('verdict: no word and no refusal in verdicts.json')


def arrow(rec, missing):
    """Every number the record carries needs its three one-line answers, tagged with which number it belongs to."""
    notes = [str(x) for x in (rec.get('drawer_notes') or [])]
    why = rec.get('why') if isinstance(rec.get('why'), dict) else {}
    for k in NUMBERS:
        b = rec.get(k) or {}
        if not (isinstance(b.get('value'), (int, float)) or b.get('refused')):
            continue
        # THE STRUCTURED BLOCK IS THE ONE WRITER (main, 28 December 2026: "do not leave two writers of one record's
        # numbers"). Where a record carries why[limb].short, that is what the card draws and therefore what this check
        # must read; the tagged prose stays as the fallback for the records that predate it. Reading the frozen copy
        # let a stale line pass a check while the page drew something else.
        entry = why.get(k) if isinstance(why.get(k), dict) else {}
        short = [str(x) for x in (entry.get('short') or [])]
        src = short if short else notes
        for p in ARROW_PREFIX:
            if not any(n.strip().startswith(p) for n in src):
                missing.append('arrow: %s has no «%s» line' % (k, p))


def prose(root, code, missing):
    """The rules' own check, run as the build runs it. If it cannot run, the prose is not measured and the stock is not
    finished: a check that cannot see what it measures has not measured anything."""
    p = subprocess.run([sys.executable, os.path.join(root, 'scripts', 'card_page_prose_check.py')],
                       capture_output=True, text=True, cwd=root)
    if p.returncode != 0:
        missing.append('prose: the check did not run (%s)' % (p.stderr.strip().splitlines()[-1:] or 'no output'))
        return
    for line in p.stdout.splitlines():
        m = re.match(r'\s+([A-Z0-9]{2,6})\s+r1=(\d+)\s+r3=(\d+)\s+r4=(\d+)\s+r5=(\d+)', line)
        if m and m.group(1) == code and any(int(m.group(i)) for i in (2, 3, 4, 5)):
            missing.append('prose: %d sentence(s) the rules say should be a shape (r1=%s r3=%s r4=%s r5=%s)'
                           % (sum(int(m.group(i)) for i in (2, 3, 4, 5)), m.group(2), m.group(3), m.group(4), m.group(5)))
            return


def peers_range(root, code, missing):
    """ONE OR THE OTHER, NEVER BOTH AND NEVER NEITHER. A card that carries a range and a written reason for withholding
    it tells two readers two different things, and a card that carries neither tells nobody anything. BONY carried both
    on 28 December while this was being written. (main, 28 December 2026)"""
    pb = load(root, 'studies_rest/studies_rest/pb/%s.json' % code) or {}
    has_range = bool(pb.get('range'))
    has_reason = bool(str(pb.get('no_range_reason_ar') or '').strip())
    if has_range and has_reason:
        missing.append('peers_range: the card carries a range AND a written reason for withholding it')
    elif not has_range and not has_reason:
        missing.append('peers_range: neither a range nor a written reason for not showing one')


def page_unchanged(root, code, missing):
    """The rest of the page must be what is already published. A stock that comes back for patching is the thing he
    told us not to do, so a working-tree page that differs from the committed one is refused rather than published."""
    rel = 'studies_rest/studies_rest/pages/%s.json' % code
    p = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', rel], cwd=root)
    if p.returncode != 0:
        missing.append('page_unchanged: %s differs from the published page' % rel)


def check(root, code):
    recs = load(root, 'fairvalue/capital_returns.json') or {}
    rec = recs.get(code)
    missing = []
    if rec is None:
        return None, ['the record: %s is not in fairvalue/capital_returns.json, so none of the eleven can be read' % code]
    numbers(rec, missing)
    verdict(root, code, missing)
    arrow(rec, missing)
    prose(root, code, missing)
    peers_range(root, code, missing)
    page_unchanged(root, code, missing)
    return rec, missing


# What each of the eleven maps to in this file today. A check that is not wired says so by name.
WIRED = {
    '1_price': ('NOT_YET',), '2_statements': ('NOT_YET',), '3_shares': ('NOT_YET',),
    '4_numbers': ('roce_fcf',), '5_peers_range': ('peers_range',), '6_verdict': ('verdict',),
    '7_arrow': ('arrow',), '8_prose': ('prose',), '9_reference': ('NOT_YET',), '10_qa': ('NOT_YET',),
    '11_page_unchanged': ('page_unchanged',),
}


def statuses(missing):
    have = {m.split(':')[0] for m in missing}
    out = []
    for key, what in ELEVEN:
        w = WIRED.get(key, ('NOT_YET',))
        if 'NOT_YET' in w:
            out.append((key, what, NOT_YET[key]))
        elif [x for x in w if x in have]:
            out.append((key, what, 'MISSING'))
        else:
            out.append((key, what, 'ok'))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('code')
    ap.add_argument('--root', default='.')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    code = a.code.strip().upper()
    rec, missing = check(root, code)
    if rec is None:
        print('REFUSED %s: %s' % (code, missing[0]))
        sys.exit(2)
    st = statuses(missing)
    checked = [k for k, _, v in st if v in ('ok', 'MISSING')]
    unchecked = [k for k, _, v in st if v not in ('ok', 'MISSING')]
    if missing:
        print('REFUSED %s: not finished - %d of the five checks that are wired say no' % (code, len({m.split(':')[0] for m in missing})))
        for m in missing:
            print('  - ' + m)
    else:
        print('READY %s: every wired check present' % code)
    print('  the eleven, as this run sees them (%d checked, %d not checked yet):' % (len(checked), len(unchecked)))
    for k, what, v in st:
        print('    %-18s %s' % (k, v if v not in ('ok',) else 'ok'))
    sys.exit(0 if not missing else 1)


if __name__ == '__main__':
    main()
