#!/usr/bin/env python3
"""band_page_guard.py ROOT

One question per page: does this page assert a band, quote one, or point a reader at one, while the card
beside it withholds the band?

Three surfaces carry band text and they were written independently: fairvalue/ranges.json is the plan,
studies_rest/studies_rest/pb/<CODE>.json is the card, studies_rest/studies_rest/pages/<CODE>.json is the
prose the page renders. band_guard_below.py only ever asked the first, so its count was the count of the
surface it reached. On 20 December 2026 MOIN and NIPH printed a band on pages whose cards said the
valuation was suspended, and neither code was in the twenty the guard had listed.

The question is not "does the word النطاق appear". A page may say the range is present and waiting
(CRST, KWIN, NARE), or that it was removed (OCPH), and both are true. A mention is clean when it also
carries the state: withheld, removed, not absent, suspended, waiting for an input. A mention without a
state word is the page asserting or quoting a band it does not print.

The list this prints is the count. Nothing else is.
Usage: python3 scripts/band_page_guard.py [ROOT] [--check]

--check turns the report into a gate: exit 1 when a hit is not on scripts/band_page_baseline.json,
or when the count grows past the baseline it records. The baseline may not grow (same rule as
scripts/caller_allow.json), it names who clears each entry and by when, and a missing baseline file
fails the check rather than passing it in silence. Without --check the script stays the report it was
and exits 0, so a person reading the list is not confused by an exit code.
"""
import glob
import json
import os
import re
import sys

BAND_WORD = re.compile(r'نطاق')
NOT_THE_BAND = re.compile(r'52\s*أسبوع|٥٢')

# Words that say what happened to the band rather than describing it. A sentence carrying one of these is
# telling the reader the state, which is the point of the withheld card and not a leak.
STATE_WORDS = re.compile(r'محتجز|متحفظ|مش ناقص|مفيش نطاق|اتشال|اتشالت|متشال|موقوف|مستني|مستنية|مش بنعرضه|مش منشور|مش معروض|لسه ما|لسه مش|لما يتحسب|ملغي|اتأجل|مش متاح|تحت المراجعة|قيد المراجعة|مش محسوب|مش جاهز|بيتحسب لما')

# THE RETROSPECTIVE IS NOT A LICENCE (29 December 2026). A sentence saying «النطاق اللي كان معروض» is telling the
# reader the band is history, which is the state the withheld card is trying to state. But the same phrase in front of
# the withheld band's own numbers («النطاق اللي كان معروض من 12.5 لـ 30.0») prints the band the card withholds, and a
# state word must never buy that. So the retrospective excuses a mention only when the sentence does not reproduce a
# bound from that code's own band, and it is NOT simply added to STATE_WORDS. A code with no band recorded anywhere has
# nothing to leak, which is the case the four market-multiple sentences are in: they describe how a withdrawn range was
# computed, with no number from it.
RETRO = re.compile(r'كان\s+معروض|اللي\s+كان\s+معروض')
DIGIT = re.compile(r'[0-9\u0660-\u0669]')

WITHHELD_REASONS = {'band_far_below_price', 'band_far_above_price', 'peer_band_far_below',
                    'shares_count_unresolved'}


def strings(node, path=''):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from strings(v, path + '/' + k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from strings(v, '%s[%d]' % (path, i))
    elif isinstance(node, str):
        yield path, node


def band_mention_is_clean(s, nums):
    """One predicate for both surfaces that carry band text: the page prose and the market-multiple sentence.

    A mention is clean when the sentence carries no band word, when it is the 52-week range, when it names the band's
    STATE, when it is a RETROSPECTIVE that does not reproduce a bound from the code's own band, or when it carries no
    digit at all. The last two are the 29 December additions. The retrospective is not in STATE_WORDS because the same
    words in front of the band's own numbers print exactly what the card withholds; and a mention with no number in it
    cannot print a band, so flagging it only teaches the reader of this list to ignore it.
    """
    if not BAND_WORD.search(s) or NOT_THE_BAND.search(s):
        return True
    if STATE_WORDS.search(s):
        return True
    if RETRO.search(s) and not _reproduces_a_bound(s, nums):
        return True
    # A MENTION WITH NO NUMBER CANNOT PRINT A BAND (29 December 2026). NIPH's label «حساسية النطاق» and its two mean
    # lines name the band and carry no figure at all; a guard that flags them teaches whoever reads its list to ignore
    # it, which is the opposite fault from missing a leak and just as expensive. The three real hits on this tree all
    # carry numbers (KWIN's bounds, MOIN's multiples), so this rule clears the vocabulary hits and keeps the leaks.
    if not DIGIT.search(s):
        return True
    return False


def _reproduces_a_bound(s, nums):
    """True when the sentence prints a number from the code's own band. The retrospective is excused only when this
    is False, so a state word can never launder the band's own bounds onto the page."""
    for b in nums:
        for v in {('%g' % b), ('%g' % b).replace('.', ','), str(b)}:
            if v and re.search(r'(?<![\d.])' + re.escape(v) + r'(?![\d])', s):
                return True
    return False


def main():
    unread = []   # an input this guard could not read: a failure, never a smaller clean population
    check = '--check' in sys.argv[1:]
    rest = [a for a in sys.argv[1:] if a != '--check']
    root = rest[0] if rest else '.'
    rows = (json.load(open(os.path.join(root, 'fairvalue/ranges.json'), encoding='utf8')).get('rows') or {})
    withheld = {}
    for code, row in rows.items():
        if str((row or {}).get('reason') or '') in WITHHELD_REASONS:
            withheld[str(code).upper()] = str(row.get('reason'))
    # A card that withholds says so on its own field. Take that too: the plan row and the card can disagree,
    # and the card is what the reader sees.
    band_nums = {}
    def _add_band(code, obj):
        if not isinstance(obj, dict):
            return
        nums = [obj.get(k) for k in ('low', 'base', 'high') if isinstance(obj.get(k), (int, float))]
        if nums:
            band_nums.setdefault(code, set()).update(nums)
    for _c, _r in rows.items():
        _add_band(str(_c).upper(), (_r or {}).get('range'))
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        d = json.load(open(f, encoding='utf8'))
        code = str(d.get('code') or os.path.basename(f)[:-5]).upper()
        if str(d.get('range_state') or '').startswith('withheld'):
            withheld.setdefault(code, str(d.get('range_state')))
        _add_band(code, d.get('range'))

    # The held state is a fourth input: a card whose valuation is suspended prints no band to a reader, whatever
    # its own range field still says. MOIN and NIPH carried a full range on the card while the page said
    # «التقييم موقوف», and no guard reading ranges.json alone could see it.
    held = set()
    # fairvalue/card_status.json is the record the held chip reads (heldcard.ts), so it is the authority on which
    # codes are suspended. MOIN and NIPH are here and nowhere else.
    try:
        cs = json.load(open(os.path.join(root, 'fairvalue/card_status.json'), encoding='utf8'))
        held.update(str(k).upper() for k, v in (cs.get('rows') or {}).items()
                    if (v or {}).get('status') == 'withhold')
    except Exception as e:
        # AN UNREADABLE INPUT IS A FAILURE, NOT A SMALLER POPULATION (main, 28 December 2026). This used to swallow:
        # card_status.json is the authority on which codes are suspended, so failing to read it silently removed every
        # held code from the population and the guard then reported a smaller clean number.
        unread.append('fairvalue/card_status.json (%s) - the held set is unknown, so the population is unknown' % type(e).__name__)
    hits = []
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))):
        j = json.load(open(f, encoding='utf8'))
        for code, st in (j.get('stocks') or {}).items():
            up = str(code).upper()
            if up not in withheld and up not in held:
                continue
            for path, s in strings(st):
                if band_mention_is_clean(s, band_nums.get(up, ())):
                    continue
                hits.append({'code': up, 'reason': withheld.get(up) or 'held (التقييم موقوف)', 'file': os.path.basename(f),
                             'field': path, 'text': s[:400]})

    # A fourth surface: the market-multiple sentence the peers tab prints, from fairvalue/market_multiple_cards.json.
    # MOIN's sentence carried «(8.9 لـ 20.0 مرة) مطبقة على ربحية السهم 1.64», and 1.64 x 8.9 is 14.6 and 1.64 x 20
    # is 32.8: the withheld band, both bounds, one multiplication away, on a code whose card the app hides.
    try:
        mm = json.load(open(os.path.join(root, 'fairvalue/market_multiple_cards.json'), encoding='utf8'))
        rows = mm.get('rows') or mm
        for code, v in rows.items():
            up = str(code).upper()
            if up not in withheld and up not in held:
                continue
            s_ = str((v or {}).get('sentence_ar') or '')
            if not band_mention_is_clean(s_, band_nums.get(up, ())):
                hits.append({'code': up, 'reason': withheld.get(up) or 'held (التقييم موقوف)',
                             'file': 'market_multiple_cards.json', 'field': 'sentence_ar', 'text': s_[:400]})
    except Exception as e:
        unread.append('fairvalue/market_multiple_cards.json (%s) - its band sentences were not examined' % type(e).__name__)

    # A code on the held list whose card still carries a band is fine only while it is on that list: the day it
    # leaves, the chip goes and the band appears, and nobody connects the two. Say it out loud so removing a code
    # from that list is a decision rather than a drift.
    #
    # NONE OF THE FIVE PRINTS ITS BAND TODAY, and that is both why this list exists and why it will read like a false
    # positive to whoever meets it next. The app's held branch runs for every one of these codes, so the card prints the
    # hold sentence and the band sits unread in the file. The fault is invisible until a hold lifts, and then the band is
    # already there with nothing connecting the lifting to it. A check that is quiet today and right on the day it fires
    # is worth keeping.
    #
    # Each code is printed with the condition that releases it, read from card_status.json's own `settles` field. A
    # latent risk named beside its repair is a plan; the same risk named alone is a note nobody acts on.
    held_with_a_band = []
    settles = {}
    try:
        _cs = json.load(open(os.path.join(root, 'fairvalue/card_status.json'), encoding='utf8')).get('rows') or {}
        settles = {str(k).upper(): (v or {}).get('settles') for k, v in _cs.items()}
    except Exception as e:
        unread.append('fairvalue/card_status.json settles (%s) - the settle dates were not examined' % type(e).__name__)
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        d = json.load(open(f, encoding='utf8'))
        up = str(d.get('code') or os.path.basename(f)[:-5]).upper()
        if up in held:
            r = d.get('range') or {}
            if isinstance(r, dict) and r.get('low') is not None:
                held_with_a_band.append({'code': up, 'settles': settles.get(up)})

    codes = sorted({h['code'] for h in hits})
    print(json.dumps({'withheld_cards': len(withheld), 'held_cards': len(held),
                      'held_codes_whose_card_still_carries_a_band': [h['code'] for h in held_with_a_band],
                      'held_settles': {h['code']: h['settles'] for h in held_with_a_band},
                      'codes_judged': len(set(withheld) | set(held)), 'pages_carrying_a_band': len(codes),
                      'pages': codes, 'hits': len(hits),
                      'keys': [hit_key(h) for h in hits]}, ensure_ascii=False))
    for h in hits:
        print('  %-6s %-42s %s' % (h['code'], h['field'], h['text'][:180]))
    for h in held_with_a_band:
        print('  HELD %-6s band on the card, not printed today; released by: %s' % (h['code'], h['settles'] or 'no settle condition recorded'))
    # AN UNREADABLE INPUT IS A FAILURE, NEVER A SMALLER CLEAN NUMBER (main, 28 December 2026). Checked before any
    # early return, because the point of it is that a run which could not read its inputs does not report success.
    if unread:
        for u in unread:
            print('UNREAD %s' % u)
        print('BAND PAGE GUARD: %d input(s) could not be read, so this run examined a smaller population than the'
              ' repository holds. That is a failure, not a clean number.' % len(unread))
        return 1
    if not check:
        return 0
    return check_baseline(root, hits)


def hit_key(h):
    return '%s|%s|%s' % (h['code'], h['file'], h['field'])


def check_baseline(root, hits):
    """A gate, not a count. Three ways to fail, and each names what it saw:

    a hit the baseline does not carry (a new page quoting a band its card withholds),
    a total larger than the baseline's, even if every key is known (a page that gained a second mention),
    and no baseline file at all - a check that cannot compare is not a check that passed."""
    path = os.path.join(root, 'scripts', 'band_page_baseline.json')
    try:
        base = json.load(open(path, encoding='utf8'))
    except Exception as e:
        print('BAND PAGE GUARD: no baseline at scripts/band_page_baseline.json (%s)' % e)
        return 1
    known = set(base.get('keys') or [])
    new = [h for h in hits if hit_key(h) not in known]
    if new:
        print('BAND PAGE GUARD FAILED: %d hit(s) not on the baseline' % len(new))
        for h in new:
            print('  NEW  %-6s %-42s %s' % (h['code'], h['field'], h['text'][:180]))
        return 1
    cap = int(base.get('baseline_hits') or 0)
    if len(hits) > cap:
        print('BAND PAGE GUARD FAILED: %d hits against a baseline of %d - the list grew' % (len(hits), cap))
        return 1
    # THE DATE IS A PROMISE, NOT A NOTE (main, 25 December 2026). empty_by was printed inside a sentence and compared to
    # nothing, so the deadline could pass with the list still full and no run would say so. It is compared now, and the
    # state prints on every run - a deadline that speaks only when it fails is the same as one nobody wrote.
    import datetime as _dt
    empty_by = str(base.get('empty_by') or '')
    days = None
    if empty_by:
        try:
            days = (_dt.date.fromisoformat(empty_by) - _dt.date.today()).days
        except Exception:
            days = None
    print('band baseline: %d hit(s), empty by %s%s'
          % (len(hits), empty_by or 'no date', (' (%d day(s) remaining)' % days) if days is not None else ' (the date is unreadable, so it is not a deadline)'))
    if days is not None and days < 0 and (len(hits) or cap):
        print('BAND PAGE GUARD FAILED: the baseline was due empty on %s and %d hit(s) remain' % (empty_by, len(hits)))
        return 1
    print('band page guard: %d hits, every one on the baseline (%d recorded)' % (len(hits), cap))
    return 0


if __name__ == '__main__':
    sys.exit(main())
