"""price_only_sync.py: move a card's price to the store's latest close even when the card has no range.

A card's price is written from the repricing plan, and the plan only carries a price for rows that are
computed and not withheld, so a card whose range was withheld, never computed, or removed by hand keeps
whatever price it last had. The price is not a valuation: it has to follow the close whatever the range
does. This pass owns that write for exactly those cards.

Per card whose price_date is behind the latest bar in store/<CODE>.json:
  - sets price and price_date from that bar (the store bars are the authority, not store/index.json,
    which can lag a bar behind for a single name),
  - rewrites the old price figure and the old close date wherever the card prints them,
  - for a card that still has a range, recomputes the marker, the distance in percent and every
    price-derived sentence through price_sync.sync_card, the same pass the close build uses,
  - writes the new price and date back into the plan row so the two never disagree.
It refuses (and lists) any card where the old figure survives the swap, or where the card has no store
bars at all. Idempotent: a second run changes nothing.
Usage: python3 scripts/price_only_sync.py <root> [--check]
"""
import glob, json, os, re, sys

MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']


def ar_date(iso):
    return '%d %s %s' % (int(iso[8:10]), MONTHS[int(iso[5:7]) - 1], iso[:4])


def fmt_like(new, old):
    """print the new figure with the same number of decimals the old one used"""
    s = str(old)
    dp = len(s.split('.')[1]) if '.' in s else 0
    return ('%.' + str(dp) + 'f') % new


def swap_text(s, old_price, new_price, old_date, new_date):
    """replace the printed price and close date inside one string; returns the new string"""
    if not isinstance(s, str):
        return s
    for op in sorted({str(old_price), '%.2f' % old_price, '%.3f' % old_price}, key=len, reverse=True):
        s = re.sub(r'(?<![0-9.])' + re.escape(op) + r'(?![0-9])', fmt_like(new_price, op), s)
    if old_date:
        for d in {ar_date(old_date), old_date, '%02d/%02d/%s' % (int(old_date[8:10]), int(old_date[5:7]), old_date[:4])}:
            if d and d in s:
                if d == ar_date(old_date):
                    nd = ar_date(new_date)
                elif d == old_date:
                    nd = new_date
                else:
                    nd = '%02d/%02d/%s' % (int(new_date[8:10]), int(new_date[5:7]), new_date[:4])
                s = s.replace(d, nd)
    return s


def texts(node, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        for v in node.values():
            texts(v, out)
    elif isinstance(node, list):
        for v in node:
            texts(v, out)
    elif isinstance(node, str):
        out.append(node)
    return out


def dump_like(obj, raw, original):
    """write JSON in whatever style the file already uses, so a two-figure change stays a two-line diff"""
    for sep in ((',', ':'), None):
        for ind in (None, 1, 2, 4):
            kw = {'ensure_ascii': False}
            if sep: kw['separators'] = sep
            if ind: kw['indent'] = ind
            try:
                body = json.dumps(original, **kw)
            except Exception:
                continue
            for tail in ('', '\n'):
                if (body + tail).encode('utf8') == raw:
                    return (json.dumps(obj, **kw) + tail).encode('utf8')
    return json.dumps(obj, ensure_ascii=False, indent=2).encode('utf8') + b'\n'


def walk(node, fn):
    if isinstance(node, dict):
        return {k: walk(v, fn) for k, v in node.items()}
    if isinstance(node, list):
        return [walk(v, fn) for v in node]
    return fn(node)


# A NUMBER IN A MULTIPLES OR PEER BLOCK IS NOT THE SHARE PRICE, EVEN WHEN THE DIGITS ARE THE SAME (main, 28 December 2026).
# AMPI's price 2.86 was also its own peer-multiple quartile: peer_stats.q1 = 2.86, multiples.low = 2.86, and the label
# prints «(2.86 / 3.79 / 6.58 مرة)» about eight loss-making peers, frozen at 26 November. Two faults met on that card.
# The swap rewrote every string in the card, so it was one step from printing that peer quartile as the new close; and
# the refusal searched the whole serialised card for the old figure, so it refused the card it had already fixed, and
# would have refused every price-sync from then on while AMPI fell a session further behind each day.
# Both now stop at the same boundary: a multiples or peer block is not the price, whatever digits it holds. A survivor
# anywhere else still refuses, and every survivor is named with its JSON path, so the next collision explains itself
# instead of costing an hour.
NON_PRICE_SUBTREES = ('multiples', 'peer_stats', 'peers', 'peer_compare', 'peer_overrides')


def _non_price_path(path):
    """is this JSON path inside a block whose numbers are peer statistics or multiples, never the share price

    The index has to come off the segment before the comparison: _join_path writes a list index onto the end of the
    key before the dot, so a figure inside peers[17] arrives here as the segment 'peers[17]', which matched none of
    NON_PRICE_SUBTREES and was therefore counted as a surviving share price. On 28 December 2026 that refused BONY -
    its price moved 4.15 to 4.09 and a peer row happened to print 4.15, so the card was left a session behind by a
    figure that was never the share price. The figure is still named in nonprice_survivors, so it is reported, not
    hidden; it just no longer blocks the move."""
    return any(re.sub(r'\[[0-9]+\]$', '', str(seg)) in NON_PRICE_SUBTREES for seg in path)


def swap_tree(node, old_price, new_price, old_date, new_date, path=()):
    """swap_text over every string outside a multiples or peer block, so the peer statistics keep their own figures"""
    if isinstance(node, dict):
        return {k: swap_tree(v, old_price, new_price, old_date, new_date, path + (str(k),)) for k, v in node.items()}
    if isinstance(node, list):
        return [swap_tree(v, old_price, new_price, old_date, new_date, path) for v in node]
    if isinstance(node, str) and not _non_price_path(path):
        return swap_text(node, old_price, new_price, old_date, new_date)
    return node


def survivors(node, old_price, path=()):
    """[(json path, 'text' or 'number', value)] for every place the old price figure still stands, so a refusal can
    say where it looked instead of only that the card is wrong.

    A sentence outside a peer block cannot survive the swap - swap_tree rewrites every one of them - so the survivors
    that matter are the numbers: a second field that holds the share price and that a string swap can never reach."""
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            out += survivors(v, old_price, path + (str(k),))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            out += survivors(v, old_price, path + ('[%d]' % i,))
    elif isinstance(node, str):
        if re.search(r'(?<![0-9.])' + re.escape(str(old_price)) + r'(?![0-9])', node):
            out.append((_join_path(path), 'text', node))
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        try:
            if abs(float(node) - float(old_price)) < 1e-9:
                out.append((_join_path(path), 'number', node))
        except (TypeError, ValueError):
            pass
    return out


def _join_path(path):
    """'multiples.labels[2]' from ('multiples', 'labels', '[2]')"""
    s = ''
    for p in path:
        s = (s + p) if p.startswith('[') else (p if not s else s + '.' + p)
    return s


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    CHECK = '--check' in sys.argv
    sys.path.insert(0, os.path.join(root, 'scripts'))
    import price_sync as ps
    try:
        inp = (json.load(open(os.path.join(root, 'fairvalue/inputs.json')))['rows'] or {})
    except Exception:
        inp = {}
    try:
        T = (json.load(open(os.path.join(root, 'fairvalue/card_templates.json'), encoding='utf8'))['rows'] or {})
    except Exception:
        T = {}
    plan_path = os.path.join(root, 'fairvalue/ranges.json')
    plan_raw = open(plan_path, 'rb').read()
    P = json.loads(plan_raw.decode('utf8'))
    moved, refused, nobars = [], [], []
    rerendered, rerendered_kept = [], []
    nonprice_survivors = []
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        code = os.path.basename(f)[:-5]
        d = json.load(open(f, encoding='utf8'))
        sp = os.path.join(root, 'store/%s.json' % code)
        bars = (json.load(open(sp, encoding='utf8')).get('bars') or []) if os.path.exists(sp) else []
        if not bars:
            nobars.append(code)
            continue
        bdate, bclose = str(bars[-1][0]), float(bars[-1][4])
        cdate = str(d.get('price_date') or '')
        # A RESTATEMENT CHANGES THE PRICE AT A DATE THE CARD ALREADY CARRIES (main, 25 December 2026). The skip below
        # compared dates only, so when corporate_action_restate rewrote EASB's 2026-12-16 close from 5.47 to 4.376 the
        # card kept 5.47 at that same date and nothing re-synced it: the correction reached the store and stopped there,
        # and a released card printed the pre-action price for a day with nothing red. Same date, different close is a
        # card that has to move.
        _cp = d.get('price')
        if cdate == bdate and not (isinstance(_cp, (int, float)) and abs(float(_cp) - bclose) > 1e-9):
            continue
        old_price, old_date = d.get('price'), cdate or None
        raw = open(f, 'rb').read()
        d2 = swap_tree(d, old_price, bclose, old_date, bdate) if old_price is not None else d
        d2['price'] = bclose
        d2['price_date'] = bdate
        rg = d2.get('range') or {}
        has_range = bool(rg.get('low') and rg.get('high'))
        if has_range:
            L, H = rg['low'], rg['high']
            d2['price_marker'] = 'above' if bclose > H else 'below' if bclose < L else 'inside'
            d2['above_range_flag'] = d2['price_marker'] == 'above'
            d2['above_range_pct'] = round((bclose / H - 1) * 100, 1) if d2['price_marker'] == 'above' else None
            d2['below_range_pct'] = -round((1 - bclose / L) * 100, 1) if d2['price_marker'] == 'below' else None
            # THE PRICE THE TEXT WAS WRITTEN AT GOES INTO THE RE-RENDER, and this branch is where it was missing. The
            # swap above is a string edit: it moves a figure that QUOTES the price and cannot reach a figure DERIVED
            # from it, so a ratio computed at the old close survives the swap and the card then contradicts itself on
            # its own line (COSG, 24 December 2026: price moved 1.35 -> 1.62, the ratio stayed 1.92 = 1.35 / 0.7026,
            # and the scan called it unverified rather than wrong because no price the card carried explained it).
            # sync_card takes the price the text was written at as prev_price and re-derives every figure from it; the
            # no-range branch below has passed it since it was written and this one never did.
            try:
                ch, probs, _ = ps.sync_card(d2, inp.get(code), code, old_price)
                if probs:
                    refused.append((code, 'sync: ' + '; '.join(probs[:2])))
                    continue
            except Exception as e:
                refused.append((code, 'sync error: %s' % e))
                continue
        # A no-range card is never re-rendered by pb_reprice (it skips every row with no plan price), so this pass
        # moves the price and the multiple the sentence prints stays at the old close (EMFD, 9 Dec 2026: 12.40
        # printed against 0.97). Render this card's templated fields at the new price with pb_reprice's rule: a
        # template that does not reproduce the stored line is not that line's template, and an empty render never
        # deletes a line. Only inside the no-range branch, so a card with a range is untouched here.
        if not has_range:
            t = T.get(code) or {}
            if t.get('fields') and t.get('templated'):
                import card_templates as ct
                d_old = dict(d2)
                d_old['price'] = old_price if old_price is not None else d2['price']
                d_old['price_date'] = old_date or d2['price_date']
                c_old = ct.ctx_of(d_old, inp.get(code))
                c_new = ct.ctx_of(d2, inp.get(code))
                for k, tv in t['fields'].items():
                    if k not in d2:
                        continue
                    if isinstance(d2[k], list):
                        kept = (t.get('index_map') or {}).get(k)
                        if kept is None or len(kept) != len(tv):
                            continue
                        m = dict(zip(kept, tv)); out = []
                        for i, orig in enumerate(d2[k]):
                            s_ = m.get(i)
                            if s_ is None:
                                out.append(orig); continue
                            try:
                                if ct.render_field(s_, c_old, k) != orig:
                                    rerendered_kept.append([code, k, i]); out.append(orig); continue
                                n = ct.render_field(s_, c_new, k)
                            except Exception:
                                out.append(orig); continue
                            out.append(n if n else orig)
                        if out != d2[k]:
                            rerendered.append([code, k]); d2[k] = out
                    elif isinstance(tv, str):
                        try:
                            if ct.render_field(tv, c_old, k) != d2[k]:
                                rerendered_kept.append([code, k]); continue
                            n = ct.render_field(tv, c_new, k)
                        except Exception:
                            continue
                        if n:
                            rerendered.append([code, k]); d2[k] = n
        if not has_range:
            # THE PRICE MOVED AND THE CARD'S DERIVED NUMBERS HAVE TO MOVE WITH IT. The block above re-renders only the
            # lines a template covers, and a no-range card's body sentence often prints a book or an earnings multiple
            # the template never carried: that figure keeps the price it was written at. Six cards did exactly that on
            # 23 December 2026 - ELKA printed 0.41 at 1.35 (1.35 / 3.3529 = 0.40), IDRE 9.32, MOSC 145.64, NHPS 3.96,
            # SNFC 42.6, SUGR 2.98 - and price_check found all six. sync_card is the same pass pb_reprice runs on every
            # card whether or not it has a range, so it runs here too, at the price this pass just moved the card to.
            try:
                ch, probs, _ = ps.sync_card(d2, inp.get(code), code, old_price)
                if probs:
                    refused.append((code, 'sync: ' + '; '.join(probs[:2])))
                    continue
            except Exception as e:
                refused.append((code, 'sync error: %s' % e))
                continue
        # the old figure may still be printed when it rounds to the same string as the new one (126.11 -> "126"),
        # so only a figure whose printed form actually changed counts as surviving
        surv = survivors(d2, old_price) if old_price is not None else []
        nonprice = [s for s in surv if _non_price_path(s[0].split('.'))]
        printed = [s for s in surv if not _non_price_path(s[0].split('.'))]
        if nonprice:
            # named, never silent: a figure that stands in a peer block is expected to stay, and a run that says so
            # is what tells the next reader this was looked at rather than missed
            nonprice_survivors.append([code, [[p, t] for p, t, _ in nonprice]])
        if old_price is not None and fmt_like(bclose, str(old_price)) != str(old_price) and abs(old_price - bclose) > 1e-9 \
                and printed:
            refused.append((code, 'old price %s still printed after the swap at %s' % (
                old_price, ', '.join('%s (%s)' % (p, t) for p, t, _ in printed[:4]))))
            continue
        # a sentence that explains the card-vs-market gap names two closes with two prices; once the card
        # moves to the latest close, that sentence claims a newer close than the market's and needs a hand
        # rewrite rather than a swap
        dual = None
        nd = ar_date(bdate)
        for t in texts(d2):
            if nd not in t:
                continue
            dates = set(re.findall(r'[0-9]{1,2}\s+(?:' + '|'.join(MONTHS) + r')\s+[0-9]{4}', t))
            if len(dates) < 2:
                continue
            vals = set()
            for dt in dates:
                for m in re.finditer(re.escape(dt) + r'[^0-9]{0,25}([0-9]+(?:[.,][0-9]+)?)', t):
                    vals.add(m.group(1))
            def same(v):
                dp = len(v.split('.')[1]) if '.' in v else 0
                return round(bclose, dp) == round(float(v.replace(',', '.')), dp)
            if any(same(v) for v in vals) and not all(same(v) for v in vals):
                dual = t[:160]
                break
        if dual:
            refused.append((code, 'names two closes with two prices, so the swap would leave it claiming a newer close than the market: needs a hand rewrite -> %s' % dual))
            continue
        moved.append((code, cdate, bdate, old_price, bclose, has_range))
        if not CHECK:
            open(f, 'wb').write(dump_like(d2, raw, d))
            r = P['rows'].get(code)
            if isinstance(r, dict):
                # the plan row carries the same price, and the marker that goes with it: a row left with a price
                # and no marker stops pb_reprice on the next build, which reads r['marker'] for any priced row
                rg2 = r.get('range') or {}
                lo2, hi2 = rg2.get('low'), rg2.get('high')
                if lo2 and hi2:
                    if bclose < lo2: r['marker'], r['gap_pct'] = 'below', round((bclose / lo2 - 1) * 100, 2)
                    elif bclose > hi2: r['marker'], r['gap_pct'] = 'above', round((bclose / hi2 - 1) * 100, 2)
                    else: r['marker'], r['gap_pct'] = 'inside', None
                else:
                    r['marker'], r['gap_pct'] = None, None
                r['price'] = bclose
                r['price_date'] = bdate
    # a plan row that carries a price but no marker stops pb_reprice on the next build (it reads r['marker'] for any
    # priced row), so every priced row leaves here with a marker, whether or not its card moved in this run
    plan_changed = bool(moved)
    for code, r in P['rows'].items():
        if not isinstance(r, dict) or 'marker' in r:
            continue
        px = r.get('price'); rg2 = r.get('range') or {}
        lo2, hi2 = rg2.get('low'), rg2.get('high')
        if px is None:
            r['marker'], r['gap_pct'] = None, None
        elif lo2 and hi2 and px < lo2:
            r['marker'], r['gap_pct'] = 'below', round((px / lo2 - 1) * 100, 2)
        elif lo2 and hi2 and px > hi2:
            r['marker'], r['gap_pct'] = 'above', round((px / hi2 - 1) * 100, 2)
        else:
            r['marker'], r['gap_pct'] = ('inside' if lo2 and hi2 else None), None
        plan_changed = True
    if plan_changed and not CHECK:
        open(plan_path, 'wb').write(dump_like(P, plan_raw, json.loads(plan_raw.decode('utf8'))))
    print(json.dumps({'moved': len(moved), 'refused': len(refused), 'no_store_bars': len(nobars), 'text_rerendered': len(rerendered), 'text_kept': len(rerendered_kept), 'non_price_survivors': len(nonprice_survivors), 'written': not CHECK}, ensure_ascii=False))
    for code, where in nonprice_survivors:
        print('  KEPT %-6s the old figure stands in a peer or multiple block, which is not the price: %s' % (
            code, ', '.join(p for p, _ in where[:4])))
    for row in rerendered_kept:
        print('  KEPT %s %s%s: the template does not reproduce the stored line, so it is carried through untouched' % (row[0], row[1], ('[%d]' % row[2]) if len(row) > 2 else ''))
    for m in moved:
        print('  MOVE %-6s %s -> %s  price %s -> %s%s' % (m[0], m[1] or 'none', m[2], m[3], m[4], '' if m[5] else '  (no range: price only)'))
    for c, why in refused:
        print('  REFUSED %-6s %s' % (c, why))
    if nobars:
        print('  NO STORE BARS: ' + ' '.join(nobars))
    stamp_dates(root, P, CHECK)


def stamp_dates(root, P, CHECK):
    """put the two band-side dates on the card itself, taken from the plan row: the multiple date and the base date.

    A range has two dates that drift apart: the multiple is a peer band that refreshes with the close, the base is a
    reviewed study figure that cannot refresh daily. The card names each one where they differ, so both live on the card.
    """
    wrote = []
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        code = os.path.basename(f)[:-5]
        r = (P.get('rows') or {}).get(code) or {}
        if not isinstance(r, dict):
            continue
        iso = lambda v: v if isinstance(v, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', v) else None
        want = {'base_date': iso(r.get('base_date')), 'mult_date': iso(r.get('mult_date'))}
        d = json.load(open(f, encoding='utf8'))
        if all(d.get(k) == v for k, v in want.items()):
            continue
        raw = open(f, 'rb').read()
        d.update(want)
        wrote.append(code)
        if not CHECK:
            open(f, 'wb').write(dump_like(d, raw, json.loads(raw.decode('utf8'))))
    print(json.dumps({'dates_stamped': len(wrote), 'written': not CHECK}, ensure_ascii=False))
    if wrote:
        print('  DATES ' + ' '.join(wrote))


if __name__ == '__main__':
    main()
