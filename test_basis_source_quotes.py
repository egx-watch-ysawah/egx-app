#!/usr/bin/env python3
"""test_basis_source_quotes.py: every basis a record states is backed by a line somebody can find.

The rule (main, 1 January 2027): when a basis is stated, quote the line it was read from. A quote nobody can find on the
page is worse than no quote, because it reads as evidence. This suite is that rule as a check rather than an assertion
made once: it runs over every record in fairvalue/capital_returns.json that carries a basis_source and fails, naming the
code, when a quote does not appear verbatim in the page beside it.

Two kinds of quote are legitimate and only one of them is a page quote:
- an Arabic line from the stock's page (studies_rest/studies_rest/pages/CODE.json) - checked as a verbatim substring;
- a heading from the statement document itself, which is Latin script and cannot appear in the Arabic page - accepted only
  where the record also names the document it came from (statement_url), so the quote is still checkable by a person.

It also holds the two fields together: a record whose basis_source says the basis was read must carry a basis value. GRCA
carries 'mixed' for exactly that reason - its record knew the basis was mixed while the card said it was not recorded.

THE PERIOD IS THE SAME RULE ONE FIELD OVER (main, 1 January 2027, from EOSB): a record's period label must name the same
length the page's own statements line names, because a nine-month label over six-month figures is a wrong number rather than
a wrong label - and every check we had compared figure to record and record to page, and none compared the label to the
statement. Where the two sides name different lengths the record carries an open period_note and the suite counts it; the
exemption lives on the record with its reason, so it is visible and countable rather than muted in a list here.

Run: python3 test_basis_source_quotes.py
"""
import glob
import json
import os
import re
import sys

# OVERRIDABLE SO THE VOCABULARY CHECK CAN BE MADE TO BITE ON PURPOSE (test_shard_adapter.py does it with a basis the
# card cannot name): a check with no case it has actually failed on is a claim.
CR = os.environ.get('CR_PATH') or 'fairvalue/capital_returns.json'
PAGES = 'studies_rest/studies_rest/pages'
MANIFESTS = sorted(glob.glob('fairvalue/statement_reader_manifest*.json'))
RENDERER = 'ui2026/CapitalReturns.tsx'
ARABIC = re.compile(r'[\u0600-\u06ff]')

MONTHS = {m: i + 1 for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])}


def period_end(per):
    """The last day a period label names, as ISO, or None when the label names no date."""
    m = re.search(r'(\d{1,2})\s+([A-Z][a-z]{2})[a-z]*\s+(\d{4})', str(per or ''))
    if m:
        return '%s-%02d-%02d' % (m.group(3), MONTHS[m.group(2)], int(m.group(1)))
    m = re.search(r'(\d{4}-\d{2}-\d{2})', str(per or ''))
    return m.group(1) if m else None


# A QUOTE AND A NOTE ABOUT THE BASIS ARE TWO THINGS SHARING ONE FIELD, AND THE FIELD'S NAME SAYS QUOTE (main, 2 January
# 2027). Seven records carried a sentence in `quote` that cites itself - "The record rests on the consolidated set; the
# document's own heading or the record's notes say so." - which reads as evidence in the record and can be checked by
# nobody. Refusing the exact strings would catch those seven and miss the eighth variant somebody writes next month, so
# this refuses the shape: a quote carries a figure, names a document, or names a party. A sentence that only describes
# where the basis came from is a note.
SELF_REFERENTIAL = (
    "the record rests on", "the document's own", "say so", "the record's notes say", "the record's own words",
    "or the record", "the document or the record",
)
DOCUMENT_WORDS = (
    "income statement", "balance sheet", "statement of financial position", "statement of changes", "cash flow",
    "financial statements", "appendix", "annual report", "quarterly", "interim",
    "قائمة الدخل", "الميزانية", "المركز المالي", "التدفقات النقدية", "قوائم", "القوائم", "إفصاح", "تقرير", "بيان",
)
NOT_A_NAME = {"The", "A", "An", "This", "It", "In", "On", "For", "And", "Or", "If", "No", "Both", "Each", "All"}


def is_quote(q):
    """Whether this text is a line somebody could find on a page, rather than a sentence about where it came from."""
    s = str(q or '').strip()
    low = s.lower()
    if any(t in low for t in SELF_REFERENTIAL):
        return False
    if re.search(r'[0-9\u0660-\u0669]', s):
        return True
    if any(w in low for w in DOCUMENT_WORDS):
        return True
    named = [w for w in re.findall(r"[A-Z][A-Za-z'&-]+", s) if w not in NOT_A_NAME]
    return len(named) >= 2


fails = 0


def report(ok, name, detail=''):
    global fails
    if not ok:
        fails += 1
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, ('  ' + detail) if not ok and detail else ''))


def reader_notes(code):
    """Every string a reader wrote about this code in a manifest. A quote that is not on the page can still be a real line -
    the reader's own note naming the document's title - and that is checkable here rather than waved through."""
    out = []
    for m in MANIFESTS:
        try:
            d = json.load(open(m, encoding='utf-8'))
        except Exception:
            continue
        # a manifest is shaped more than one way - a flat code map, an `entries` map, an `entries` list, a `codes` list - and
        # a reader note that lives in the shape this function does not know is a note this suite silently ignores, which is
        # how ICID's and OIH's basis notes were invisible to the first version of this check.
        cands = []
        for key in ('entries', 'codes', 'records'):
            v = d.get(key)
            if isinstance(v, dict):
                cands.append(v.get(code))
            elif isinstance(v, list):
                cands.extend(x for x in v if isinstance(x, dict) and x.get('code') == code)
        if isinstance(d, dict) and isinstance(d.get(code), dict):
            cands.append(d.get(code))
        e = next((x for x in cands if isinstance(x, dict)), None)
        if not isinstance(e, dict):
            continue

        def walk(o):
            if isinstance(o, dict):
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
            elif isinstance(o, str):
                out.append(o)
        walk(e)
    return out


def card_vocabulary():
    """The basis words the card knows, read out of basisAr itself rather than restated here: a list kept in two places is
    the drift this suite exists to catch, one level up."""
    src = open(RENDERER, encoding='utf-8').read()
    body = src.split('export function basisAr')[1].split('\n}')[0]
    # THE VOCABULARY IS WHATEVER basisAr COMPARES AGAINST, INCLUDING MULTI-WORD WORDS: 'single set' arrived on six reader
    # entries and this regex could not see it, so the suite would have reported the card's own vocabulary as unknown.
    return set(re.findall(r"s === '([a-z ]+)'", body))


AR_DIGITS = '٠١٢٣٤٥٦٧٨٩'
PERIOD_NUM = re.compile(r'(\d{1,2})\s*(?:M\b|شهور|شهر\b|month)')


def period_lengths(text):
    s = str(text or '')
    for i, d in enumerate(AR_DIGITS):
        s = s.replace(d, str(i))
    return sorted({int(m.group(1)) for m in PERIOD_NUM.finditer(s)})


def period_state(rec_len, pg_len, note):
    """Which of the four states this record is in, in one place so the count and the control cannot disagree.

    unverified  one side names no length, or a side names more than one (a page naming both 9 and 12 months is
                describing two statements, and choosing the first match would invent a disagreement)
    agree       both sides name the same single length
    settled     they differ, and the note opens with 'settled': the document settled it and the page is the side that
                is wrong, so this is the page builder's queue rather than a reader's
    open        they differ, and the note says it has not been resolved: a reader's queue
    fail        they differ, and the record carries no note at all - nothing says the disagreement was noticed
    """
    if not rec_len or not pg_len or len(rec_len) > 1 or len(pg_len) > 1:
        return 'unverified'
    if rec_len == pg_len:
        return 'agree'
    n = str(note or '').strip().lower()
    if n.startswith('settled'):
        return 'settled'
    if n:
        return 'open'
    return 'fail'


def page_period(code):
    p = os.path.join(PAGES, '%s.json' % code)
    if not os.path.exists(p):
        return []
    out = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ('statements_period_ar', 'statements_line_date_ar') and isinstance(v, str):
                    out.append(v)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.load(open(p, encoding='utf-8')))
    return period_lengths(' '.join(out))


def page_texts(code):
    p = os.path.join(PAGES, '%s.json' % code)
    if not os.path.exists(p):
        return None
    out = []

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            out.append(o)
    walk(json.load(open(p, encoding='utf-8')))
    return out


def main():
    if not os.path.exists(CR):
        print('FAIL no %s in this tree' % CR)
        return 1
    cr = json.load(open(CR, encoding='utf-8'))
    allowed = card_vocabulary()
    report(bool(allowed), 'the card\'s basis vocabulary could be read from basisAr', ','.join(sorted(allowed)))
    unknown = sorted((c, str(r.get('basis'))) for c, r in cr.items()
                     if isinstance(r, dict) and str(r.get('basis') or '').strip()
                     and str(r.get('basis')).strip().lower() not in allowed)
    # A BASIS THE CARD CANNOT NAME IS A BUILD FAILURE, NOT A SILENT ABSENCE (main, 1 January 2027). SCFM carried
    # «separate» and the card printed «الأساس مش مسجل.» - the card denying what the record held. Any value outside the
    # vocabulary basisAr knows closes that class rather than the instance.
    report(not unknown, 'every basis value is one the card can name', json.dumps(unknown, ensure_ascii=False))
    checked = document_quotes = note_quotes = unsupported = 0
    bad = []
    no_basis = []
    for code, rec in sorted(cr.items()):
        if not isinstance(rec, dict):
            continue
        src = rec.get('source') if isinstance(rec.get('source'), dict) else {}
        bs = src.get('basis_source') or rec.get('basis_source')
        if not isinstance(bs, dict):
            continue
        # the two fields agree: a basis that was read is a basis the card can print
        if str(bs.get('state') or '') in ('read', 'corrected') and not str(rec.get('basis') or '').strip():
            no_basis.append(code)
        # AN UNSUPPORTED BASIS IS A RECORD OF WHY THERE IS NO BASIS, so it carries a reason instead of a quote (main, 1 January
        # 2027: a basis that cannot be supported by a document we can open is not a basis, and the honest card is the absence
        # sentence). The reason is required: an entry that says only "unsupported" is a deletion with no explanation.
        if str(bs.get('state') or '') == 'unsupported':
            if not str(bs.get('why') or '').strip():
                bad.append((code, bs.get('field'), 'unsupported with no reason'))
            else:
                unsupported += 1
            continue
        quotes = []
        if isinstance(bs.get('quote'), str) and bs['quote'].strip():
            quotes.append(bs['quote'].strip())
        for q in (bs.get('quotes') or []):
            if isinstance(q, str) and q.strip():
                quotes.append(q.strip())
        if not quotes:
            bad.append((code, bs.get('field'), 'no quote at all'))
            continue
        texts = page_texts(code)
        for q in quotes:
            if texts is not None and any(q in t for t in texts):
                checked += 1
                continue
            # a document quote: the record has to name the document it came from, so a person can check it there. The
            # script is not the test (1 January 2027): a statement's own heading is Arabic far more often than Latin, and
            # requiring Latin script meant an Arabic heading could only pass by being a quote from our page - which is the
            # one thing it is not. ASPI's title page is the case: «القوائم المالية الدورية المجمعة عن التسعة أشهر المنتهية
            # في ٣٠ سبتمبر ٢٠٢٦» is the company's line, our page does not carry it, and it was failing as if it were invented.
            if not ARABIC.search(q) and (bs.get('statement_url') or str(bs.get('field') or '') == 'appendix_title'):
                document_quotes += 1
                continue
            if ARABIC.search(q) and (bs.get('statement_url') or bs.get('document')) and str(bs.get('field') or '') in (
                    'statement title page', 'statement heading', 'appendix_title', 'contents_page'):
                document_quotes += 1
                continue
            # the reader's own note, naming the document's own words: a real line, and one this suite can find in the tree
            if any(q in t for t in reader_notes(code)):
                note_quotes += 1
                continue
            bad.append((code, bs.get('field'), q[:120]))
    # the period, one field over
    #
    # FOUR STATES, NOT TWO (main, 1 January 2027). A record whose label disagrees with its page can be in one of two
    # conditions that are not the same thing: the length is still unverified, or it was settled from the document and the
    # page is the side that is wrong. The first is a reader's work and the second is the page builder's, and one count
    # called them both "open", so a reader could not tell whether six periods were unread or three were read and waiting
    # on a page. The middle state is named here rather than inferred from the prose: a note that opens with "settled" is a
    # settlement and says which document settled it, and any other note is a period nobody has resolved yet.
    p_ok = p_settled = p_open = p_unv = p_bad = 0
    p_fail = []
    for code, rec in sorted(cr.items()):
        if not isinstance(rec, dict):
            continue
        rec_len = period_lengths(str(rec.get('period') or '') + ' ' + str(rec.get('period_ar') or ''))
        pg_len = page_period(code)
        state = period_state(rec_len, pg_len, str(rec.get('period_note') or ''))
        if state == 'unverified':
            p_unv += 1
        elif state == 'agree':
            p_ok += 1
        elif state == 'settled':
            p_settled += 1
        elif state == 'open':
            p_open += 1
        else:
            p_bad += 1
            p_fail.append((code, rec_len[0], pg_len[0]))
    # THE TOTAL RECONCILES OR THE LABELS CHANGED THE POPULATION. The four states have to add up to the records this loop
    # walked, or a bucket is losing records to a condition nobody named.
    p_total = p_ok + p_settled + p_open + p_unv + p_bad
    p_walked = sum(1 for r in cr.values() if isinstance(r, dict))
    report(p_total == p_walked, 'the four period states account for every record, none lost between the buckets',
           '%d in the states, %d records walked' % (p_total, p_walked))
    # NEGATIVE CONTROL, built in rather than demonstrated once by hand: the same record in each state lands in exactly one
    # bucket, and a settlement never counts as an unsettled period or as an agreement with the page.
    controls = [
        (['9M'], ['9M'], 'settled 1 January 2027 from the document', 'agree'),
        (['9M'], ['6M'], 'settled 1 January 2027 from the document', 'settled'),
        (['9M'], ['6M'], 'open: neither side has been settled', 'open'),
        (['9M'], ['6M'], '', 'fail'),
        ([], ['6M'], 'settled', 'unverified'),
    ]
    bad_controls = [(r, p, n, want, period_state(r, p, n)) for r, p, n, want in controls
                    if period_state(r, p, n) != want]
    report(not bad_controls, 'each period state is reachable and none of them swallows another',
           json.dumps(bad_controls, ensure_ascii=False)[:600])
    report(not p_fail, 'every period label names the length its own page names',
           json.dumps(p_fail, ensure_ascii=False)[:600])
    # THE DATE ON THE RECORD IS THE PERIOD IT COVERS (main, 2 January 2027). statement_date carried the day the PDF was
    # published on twelve records - weeks after the period closed - so the field said "30 Sep" only where the filing
    # happened to land on the period end. Checked before changing them: no surface renders statement_date. The card's
    # only read of it is a shape test (ui2026/Why.tsx: looksLikeRecord), and the news box dates itself from the disclosure
    # feed's own date_ar, which is where CLHO's «إفصاح 7 ديسمبر 2026» comes from. One job, so this is the job. A record
    # whose period names no date cannot be checked here and is counted rather than passed.
    s_bad, s_unchecked, s_checked = [], 0, 0
    for code, rec in sorted(cr.items()):
        if not isinstance(rec, dict):
            continue
        sd = str(rec.get('statement_date') or '').strip()
        if not sd:
            continue
        end = period_end(rec.get('period'))
        if not end:
            s_unchecked += 1
            continue
        s_checked += 1
        if sd != end:
            s_bad.append((code, sd, end))
    report(not s_bad, 'every statement date is the end of the period its record states',
           json.dumps(s_bad, ensure_ascii=False)[:600])

    # THE FIELD NAMED quote HOLDS A QUOTE (main, 2 January 2027). Every quote a record carries - Arabic or Latin, found on
    # the page or accepted from a reader's note - must be a line somebody could find. Seven records carried a
    # self-referential sentence instead; the gate now names them, because a red gate over seven named records is a better
    # state than seven records quietly claiming evidence. The population is printed so the number is countable.
    notes_as_quotes = []
    pt_cache = {}
    for code, rec in sorted(cr.items()):
        if not isinstance(rec, dict):
            continue
        src = rec.get('source') if isinstance(rec.get('source'), dict) else {}
        bs = src.get('basis_source') or rec.get('basis_source')
        if not isinstance(bs, dict):
            continue
        quotes = []
        for f in ('quote', 'quotes'):
            q = bs.get(f)
            if isinstance(q, str):
                quotes.append(q)
            elif isinstance(q, list):
                quotes.extend(x for x in q if isinstance(x, str))
        names_doc = bool(bs.get('statement_url') or bs.get('document'))
        for q in quotes:
            if not q.strip() or is_quote(q):
                continue
            # a note about where the basis came from is not a quote even when the record names its document: the fault is
            # the sentence, not the missing source
            if any(t in q.lower() for t in SELF_REFERENTIAL):
                notes_as_quotes.append((code, str(bs.get('field') or ''), q.strip()[:70]))
                continue
            # anything else that names its document is checkable by opening it, whatever shape the line has
            if names_doc:
                continue
            # a line found verbatim on the page is a quote whatever shape it has - AMPI's heading is the company's own
            # name, which carries no figure and no document word and is still exactly what the statement prints
            texts = pt_cache.get(code)
            if texts is None:
                texts = pt_cache[code] = page_texts(code)
            if any(q.strip() in t for t in texts):
                continue
            notes_as_quotes.append((code, str(bs.get('field') or ''), q.strip()[:70]))
    shape_controls = [
        ('The basis came from the consolidated set the auditor signed.', False),
        ('The record rests on the standalone set; the notes say so.', False),
        ('The basis was read from the numbers the auditor signed.', False),
        ('APPENDIX 1: CONSOLIDATED INCOME STATEMENT', True),
        ('قائمة الدخل المجمعة للسنة المنتهية في 31 ديسمبر 2025', True),
        ('Statement of financial position, page 7', True),
    ]
    bad_shape = [(q, want) for q, want in shape_controls if is_quote(q) != want]
    report(not bad_shape, 'the shape rule separates a quote from a note on lines it has never seen',
           json.dumps(bad_shape, ensure_ascii=False)[:400])
    report(not notes_as_quotes, 'every text in a quote field is a line somebody could find, not a note about the basis',
           json.dumps(notes_as_quotes, ensure_ascii=False)[:800])

    report(not bad, 'every stated basis quotes a line that can be found', json.dumps(bad, ensure_ascii=False)[:600])
    report(not no_basis, 'a basis read from a page is a basis the record carries', ','.join(no_basis))
    print('  QUOTE FIELDS: %d hold a note about the basis instead of a quote' % len(notes_as_quotes))
    print('  STATEMENT DATE: %d equal their period end, %d carry no period to compare against' % (s_checked, s_unchecked))
    print('  PERIOD: %d agree with the page, %d settled from the document and the page owed, %d open (a reader\'s work), '
          '%d unverified (no length on one side or several on one side)' % (p_ok, p_settled, p_open, p_unv))
    print('\n%d page quote(s) matched verbatim, %d document quote(s) accepted with their source named, '
          '%d quote(s) found in the reader\'s own note, %d recorded as unsupported with a reason, %d failure(s)'
          % (checked, document_quotes, note_quotes, unsupported, fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
