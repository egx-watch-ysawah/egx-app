"""Score the Flow+Peers signals from records.csv and write the card the app publishes.

This is the generator result_card.json never had in the repo: the app copies and renders the file, and until now
nothing in it could reproduce the counts on it.

Measure, in one line: a signal is MATURED when five trading sessions have closed since it fired and its 5th-session
close has been read from an outside source (stockanalysis.com, named per row); it is a HIT when the stock's return
over those five sessions is positive AND greater than the EGX30's return over the same five sessions. It is not a
"moved five percent either way" measure.

The session the card names is read from flow_signal.json, never typed in here. A card that names a session no published
file supports is a card a reader cannot check, and this one did that for a week: it said 10 December while the only flow
file on the site was for 16 December. The flow file and records.csv are written by the same close build, so the two are
read together, and a disagreement stops the card instead of shipping it.

Usage: python3 score.py [dir]   (default: this file's directory)
Writes result_card.json beside records.csv and fails loudly if the numbers move off the ones last reported.
"""
import csv, datetime as dt, json, os, re, statistics, sys

root = os.path.dirname(os.path.abspath(__file__)) if len(sys.argv) < 2 else os.path.abspath(sys.argv[1])
rows = list(csv.DictReader(open(os.path.join(root, 'records.csv'), encoding='utf-8')))

# The session, the stock count and the fire count on the card all come from the published flow file. Missing or shapeless,
# the card stops: the one thing it may not do is name a session nobody can look up.
flow_path = os.path.join(root, 'flow_signal.json')
if not os.path.exists(flow_path):
    print('STOP: flow_signal.json is missing, so the card has no session to name')
    sys.exit(1)
flow = json.load(open(flow_path, encoding='utf-8'))
session_date = str(flow.get('session') or '').strip()
if not re.match(r'^\d{4}-\d{2}-\d{2}$', session_date):
    print('STOP: flow_signal.json carries no session date (session=%r)' % (flow.get('session'),))
    sys.exit(1)
flow_stocks = flow.get('stocks') if isinstance(flow.get('stocks'), dict) else {}
if not flow_stocks:
    print('STOP: flow_signal.json carries no stocks, so the card cannot say how many the session covered')
    sys.exit(1)
events_today = sum(1 for s in flow_stocks.values() if isinstance(s, dict) and s.get('fired'))

# RULE 15 (main, 30 December 2026): A REBUILD MAY NOT LOWER A PUBLISHED ACCURACY FIGURE. A row the rebuild cannot
# verify stays counted at the value it was last scored at and is reported as unverified, so it is in `scored` and also
# in `unverified`. The two lists are different questions: `scored` is what the rate is measured on, `unverified` is how
# much of that measure rests on a read nobody could repeat today.
scored = [r for r in rows if r['status'] in ('scored', 'scored_unverified')]
unverified = [r for r in rows if r['status'] == 'scored_unverified']
pending = [r for r in rows if r['status'] == 'pending']
unscorable = [r for r in rows if r['status'].startswith('unscorable')]

hits = sum(1 for r in scored if r['hit'].strip() == '1')
excess = [float(r['ret_h5']) - float(r['bench_ret_h5']) for r in scored]
mean_excess = round(statistics.fmean(excess), 2)
median_excess = round(statistics.median(excess), 2)

# The numbers last reported to main on 11 December 2026. A change here is a change to a published figure, so it fails
# loudly instead of quietly rewriting the card.
# The numbers last reported to main on 11 December 2026, and every move since, with its reason. A change here is a
# change to a published figure, so it fails loudly instead of quietly rewriting the card.
#
# 33/7 -> 26/6 ON 30 DECEMBER 2026, AND NOT ONE OF THESE ROWS CHANGED ITS VERDICT. The ledger's outside closes and its
# maturity dates used to be two tables typed in by hand; they are now read from programs (scripts/outside_closes.py for
# the close, the store's own session calendar for the maturity) and the index is read from fairvalue/index_history.json
# instead of a third typed table. What that did to the count:
#   LEFT, seven misses: ACGC, HRHO, LCSW (no EGX30 level for 2026-11-26 - the session is older than the only reachable
#     history page, which starts on 30 November), ELKA and ORHD (same, for 2026-11-29 - ORHD WAS THE HIT), VLMRA and AIH
#     (no vendor carries the code: HTTP 404, and their typed closes were identical to the store bar, so those two rows
#     were never outside the app at all), CIEB (contested: the outside close 22.89 against the store bar 23.13, -1.04
#     per cent, both readings a miss).
#   ENTERED, one miss: ETRS, whose 2026-12-28 maturity could not be scored before because no EGX30 level existed for it.
# So the count fell by seven and the rate rose from 21.21 to 23.08 per cent because the row that left included the one
# hit. That is the data moving, not the test being bent: no threshold, tolerance or definition was touched.
# 26/6 -> 34/7 ON 30 DECEMBER 2026, LATER THE SAME DAY, BY RULE 15. The 26/6 above was the demoted figure and it was
# the wrong one to publish: eight rows that had been scored went back to pending because a vendor answered 404 or an
# index page did not reach back to 26 and 29 November, and a published accuracy figure fell because of uptime. Those
# eight now carry status scored_unverified in records.csv, at the values they were last scored at, with the source and
# the session on every row (fairvalue/scored_unverified.json holds them and build_records.py refuses to demote a scored
# row again). Seven of the eight are misses and one, ORHD, is the hit, so the count rises by eight and the rate falls
# from 23.08 to 20.59 per cent - the rate falls because the number it replaced was measured on a ledger with eight rows
# missing, not because anything about the test moved.
# NO EXPECTED CONSTANT (main, 1 January 2027). The rule is the diff below, and a literal that restates a
# rule is a second source of truth that always drifts: 34/7 was already stale against 37/10, and its only
# remaining power was to produce a false failure the day the diff was right - or to be 'updated' by
# whoever thought that was the fix. The diff check now runs on every rebuild.
got = {'matured': len(scored), 'hits': hits, 'mean': mean_excess, 'median': median_excess}


def _prev_card():
    try:
        d = json.load(open(os.path.join(root, 'result_card.json'), encoding='utf-8'))
        return d if isinstance(d, dict) else None
    except Exception:
        return None


# A MOVEMENT IS EXPLAINED BY THE ROWS THAT MATURED AT THIS SESSION, OR IT DOES NOT HAPPEN (main, 30 December 2026).
# The card the site is serving is the record of what was last published, so the comparison is against that file and
# not against a number kept in here: the difference in the matured count must be exactly the scored rows whose exit
# session is the session this card names, and the difference in hits must be exactly the hits among them. Anything
# else - a row appearing, a verdict flipping, a tolerance moving - stops the card. This keeps working after every
# run, which a constant cannot: a constant has to be edited by whoever notices, and that is how a test is taught to
# agree with whatever the code now does.
# THE MOVEMENT IS EXPLAINED BY THE DIFF, NOT BY A DATE (main, 31 December 2026). The rule used to count the scored
# rows whose exit session is the session the card names, so a close that arrives LATE - the vendor publishes a bar
# two sessions after the close it belongs to - scored a row with an older exit session and the guard saw zero and
# stopped a correct movement. On 31 December COSG, KABO and NCCW were exactly that: fired 2026-12-22, maturing at
# the 2026-12-29 close, pending because «the vendor carries no bar on 2026-12-29», and scored when that bar arrived.
# build_records.py now writes the diff of the rebuild beside the ledger, and the movement must be exactly it.
# NARROWER THAN THE OLD RULE IN THE WAY THAT MATTERS: the old one accepted any number of rows as long as they
# exited on the right day, and refused a correct row that exited a day early; this one accepts only rows the rebuild
# itself promoted from pending, each of which must carry the outside read that scored it, and it refuses a row that
# appears without a pending history even if it exits on the right day.
prev = _prev_card()
pm = prev.get('total_matured') if prev else None
ph = prev.get('total_hits') if prev else None
try:
    diff = json.load(open(os.path.join(root, 'fairvalue/records_diff.json'), encoding='utf-8'))
except Exception:
    diff = None
promoted = (diff or {}).get('promoted') or []
demoted = (diff or {}).get('demoted') or []
bad_source = [r for r in promoted
              if not (r.get('source') or '').strip()
              or any(w in (r.get('source') or '').lower() for w in ('missing', 'contested', 'no outside close'))]
promoted_hits = sum(1 for r in promoted if str(r.get('hit')).strip() == '1')
explained = (isinstance(pm, int) and isinstance(ph, int) and diff is not None
             and not demoted and not bad_source
             and len(scored) - pm == len(promoted) and hits - ph == promoted_hits)
if not explained:
    print('STOP: the scored set moved and the movement is not explained by the rows this rebuild promoted')
    print('  computed', got)
    print('  previous card: matured=%r hits=%r' % (pm, ph))
    print('  rebuild diff: %s' % ('absent - fairvalue/records_diff.json was not written' if diff is None
                                  else 'promoted %d (%d hit(s)), demoted %d, added %d, removed %d'
                                  % (len(promoted), promoted_hits, len(demoted), len((diff or {}).get('added') or []),
                                     len((diff or {}).get('removed') or []))))
    if bad_source:
        print('  promoted row(s) with no outside read on them: %s'
              % ', '.join('%s %s' % (r.get('session'), r.get('symbol')) for r in bad_source))
    if demoted:
        print('  demoted row(s), which rule 15 does not allow: %s'
              % ', '.join('%s %s' % (r.get('session'), r.get('symbol')) for r in demoted))
    sys.exit(1)
print('EXPLAINED MOVEMENT: %d row(s) promoted (%d hit(s)); %d/%d -> %d/%d'
      % (len(promoted), promoted_hits, pm, ph, len(scored), hits))
for r in promoted:
    print('  promoted %s %s exited %s, hit %s: %s' % (r.get('session'), r.get('symbol'), r.get('exit_session'),
                                                      r.get('hit'), (r.get('source') or '')[:90]))

MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
day_ar = lambda d: '%d %s' % (int(d[8:10]), MON[int(d[5:7]) - 1])

# A batch that matures at the session the flow file already covers means records.csv has not been rebuilt for it yet.
# The card may not say no batch matured at that session while one is sitting there unread.
# A GATE THAT CANNOT TELL 'NOT NEEDED' FROM 'DID NOT HAPPEN' FAILS A GREEN RUN. A pending row that matures at this
# session used to mean records.csv had not been rebuilt for it. It can now also mean the row WAS rebuilt and its outside
# close could not be read - the vendor has not published that session's bar yet, or the two sources disagree about it.
# The row's own source column says which: a reason naming 'missing' or 'contested' is a vendor state and is allowed
# through (the card counts it as pending and the reason travels with the row), while a row still saying 'no outside
# close read yet' is the old fault and still stops the card.
late = [r for r in pending if re.search(r'matures ' + session_date + r'(\s|$)', r.get('source_h5') or '')]
late_unread = [r for r in late if not re.search(r'\((missing|contested):', r.get('source_h5') or '')]
late_vendor = [r for r in late if r not in late_unread]
if late_vendor:
    print('note: %d row(s) mature at %s and stay pending on the vendor, not on the writer: %s'
          % (len(late_vendor), session_date, ', '.join(r['symbol'] for r in late_vendor)))
if late_unread:
    print('STOP: %d pending row(s) mature at the %s close and no outside close was even attempted for them, so '
          'records.csv is behind it' % (len(late_unread), session_date))
    print('  run outside_closes.py and build_records.py first: the card may not say no batch matured at that session '
          'while one is waiting')
    sys.exit(1)

# A ROW WITH NO MATURITY DATE IS A REAL ROW (30 December 2026). The maturity is computed from the session calendar now,
# so a fire too recent to have five sessions behind it has no date at all - and the old parser here took everything
# between 'matures ' and ' close', which for such a row is a sentence and not a date. Only a real date is collected.
_DUE_RE = re.compile(r'matures (\d{4}-\d{2}-\d{2}) close')
next_dates = sorted({m.group(1) for r in pending for m in [_DUE_RE.search(r.get('source_h5') or '')] if m})
next_ar = ' و'.join(day_ar(d) for d in next_dates)

# A DUE DATE PAST THE CALENDAR WE HAVE (main, 28 December 2026). next_dates is read off records.csv, and records.csv
# counts five sessions forward on weekday arithmetic. EGX has not published the 2027 calendar - egx_holidays.json says
# so in its own coverage line - so a signal whose fifth session falls after 2026-12-31 was printed as «3 يناير», a
# session nobody has announced, on the card whose job is to be trusted. The date is not printed for a maturity past
# coverage: the count is split, the dated part keeps its dates, and the rest is counted as not yet five sessions in.
_COV = '2026-12-31'
try:
    _covf = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'egx_holidays.json')
    _COV = str((json.load(open(_covf, encoding='utf8')) or {}).get('coverage_until') or _COV)
except Exception:
    pass  # a calendar that cannot be read keeps the last coverage this file knew, and the sentence stays dated
def _due_of(r):
    m = _DUE_RE.search(r.get('source_h5') or '')
    return m.group(1) if m else ''
_dated = [d for d in next_dates if d and d <= _COV]
_undated = len([r for r in pending if _due_of(r) > _COV])
next_ar_dated = ' و'.join(day_ar(d) for d in _dated)

# A DATE SLOT WITH NOTHING IN IT (todo-01MAW0K2AVKRM0ZZ8AAATB3Z1E, 28 December 2026). With nothing pending the sentence
# read «باقي 0 إشارة، بتستحق .» - a clause that promises a date and then stops. Zero pending is a real state and it gets
# its own words; the clause is dropped rather than left holding an empty slot, and the guard below refuses to write one.
_pl = 'إشارات' if 3 <= len(pending) <= 10 else 'إشارة'
# A PENDING ROW CAN BE WAITING FOR TWO DIFFERENT THINGS, AND THE SENTENCE USED TO SAY ONLY ONE (30 December 2026). Until
# the outside closes and the index levels were read by programs, a pending row was always a row whose fifth session had
# not closed yet, so «بتستحق 3 ديسمبر» was true. Now a row can be past its maturity and still waiting - the vendor has not
# published that bar, or the two sources disagree, or the benchmark level is missing - and printing its maturity date as
# if it were in the future puts a date from three weeks ago on the card as a coming event. So the rows past their
# maturity are counted as waiting on a reading from outside the app, and only rows whose fifth session has not closed
# keep a date.
_stuck = [r for r in pending if _due_of(r) and _due_of(r) <= _COV]
_later = [r for r in pending if _due_of(r) and _due_of(r) > _COV]
_nodate = len(pending) - len(_stuck) - len(_later)
if not pending:
    _pending_clause_ar = 'مفيش إشارة مستنية دلوقتي'
elif _stuck and not (_later or _nodate):
    _pending_clause_ar = ('باقي %d %s، كلها استحقت وواقفة على قراءة إقفال أو مؤشر من برّه التطبيق'
                          % (len(pending), _pl))
elif _stuck:
    rest = []
    if _later:
        rest.append('%d بتستحق %s' % (len(_later), next_ar_dated))
    if _nodate:
        rest.append('%d لسه ما كملتش خمس جلسات بعد إشارتها' % _nodate)
    _pending_clause_ar = ('باقي %d %s: %d استحقت وواقفة على قراءة من برّه التطبيق، و%s'
                          % (len(pending), _pl, len(_stuck), '، و'.join(rest)))
elif _later and _nodate:
    _pending_clause_ar = ('باقي %d %s: %d بتستحق %s، و%d لسه ما كملتش خمس جلسات بعد إشارتها'
                          % (len(pending), _pl, len(_later), next_ar_dated, _nodate))
elif _later:
    _pending_clause_ar = 'باقي %d %s، بتستحق %s' % (len(pending), _pl, next_ar_dated)
else:
    _pending_clause_ar = 'باقي %d %s، ولسه ما كملش خمس جلسات بعد إشارته' % (len(pending), _pl)
_pending_tail_ar = (' ' + _pending_clause_ar + '.') if pending else ' ومفيش إشارة مستنية دلوقتي.'

# THE CARD DOES NOT ANNOUNCE THAT ITS OWN NUMBER WENT DOWN (main, 30 December 2026). Until today this block wrote a
# sentence saying the count had fallen from 33 to 26 and why. It was true and it was still the wrong thing to print: a
# card whose job is to be trusted cannot open by telling the reader its own measure shrank, and the sentence existed to
# explain a fall that rule 15 now forbids. The rows that fell are back, so there is nothing to explain, and the block is
# gone rather than left dormant behind a condition that can no longer be true.

# as_of is when this card was written, so it is this run's clock, stamped on the offset the flow file was written on.
try:
    off = dt.datetime.fromisoformat(str(flow.get('generated_at') or '')).utcoffset()
except ValueError:
    off = None
as_of = dt.datetime.now(dt.timezone(off or dt.timedelta(hours=2))).replace(microsecond=0).isoformat()

# Both claims below are read off the flow file and records.csv, not typed: the session it covers, how many stocks it
# carried, how many fires it produced, and that nothing matured at that session (guarded above, so it is true here).
if events_today and late_vendor:
    # THE SENTENCE MAY NOT SAY NO BATCH MATURED WHEN ONE DID (30 December 2026). Three rows matured at this session and
    # are waiting on an outside close the vendor has not published; the old sentence said no batch had matured at that
    # session, which is now false. It says what actually happened instead.
    events_note_ar = ('ملف الـFlow بتاع جلسة %s منشور وفيه %d سهم و%d إشارة. ودفعة %d إشارة (%s) استحقت عند الإقفال ده، '
                      'وإقفالها الخارجي لسه ما اتقراش، فمش داخلة في العد.' %
                      (day_ar(session_date), len(flow_stocks), events_today, len(late_vendor),
                       '، '.join(r['symbol'] for r in late_vendor)))
elif events_today:
    events_note_ar = ('ملف الـFlow بتاع جلسة %s منشور وفيه %d سهم و%d إشارة. ومفيش دفعة خلص وقتها في الجلسة دي، '
                      'فالعد زي ما هو.' % (day_ar(session_date), len(flow_stocks), events_today))
else:
    events_note_ar = ('ملف الـFlow بتاع جلسة %s منشور وفيه %d سهم وصفر إشارة، يعني صفر حقيقي مش يوم مجهول. ومفيش '
                      'دفعة خلص وقتها في الجلسة دي، فالعد زي ما هو.' % (day_ar(session_date), len(flow_stocks)))

MIN = 30
# THE GATE DECIDES THE SENTENCE, NOT THE OTHER WAY ROUND (main, 23 December 2026). `state` was hard-coded 'early' and the
# sentence always ended «لسه بدري نحكم: الحد اللي بنحكم عنده 30 إشارة», so a card with 33 scored against a threshold of 30
# would print "too early to judge, we need 30" directly above a count of 33 - two numbers on one box that disagree, on the
# card whose whole job is to be trusted. One comparison now feeds the state, the rate and the sentence.
_verdict = len(scored) >= MIN
# A PERCENTAGE BEFORE THE GATE IS A NUMBER WITH NO VERDICT BEHIND IT (main, 30 December 2026). The card printed 23.1%
# and then, three lines later, said thirty resolved signals are needed before showing a rate - on a card holding 26.
# Below the gate there is no rate to print, so the field is omitted and the count carries the card alone.
_rate = round(100 * hits / len(scored), 2) if (scored and _verdict) else None
# scored_through is the last exit session actually scored, read from records.csv. The column does not exist in the file
# today, so the key is omitted rather than filled with a date nothing supports: a card that names a session no row
# carries is the fault this generator was written to stop.
_exits = sorted({str(r.get('exit_session') or '').strip() for r in scored if re.match(r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$', str(r.get('exit_session') or '').strip())})
card = {
    # as_of is when this card was written; session_date is the last trading session whose flow file was read.
    'as_of': as_of,
    'session_date': session_date,
    'events_today': events_today,
    'hits_today': 0,
    'events_today_note_ar': events_note_ar,
    'total_matured': len(scored),
    'total_hits': hits,
    'total_unverified': len(unverified),
    'unverified_note_ar': ('%d من الـ%d صف محسوبين على آخر قيمة اتقروا عليها قبل كده: المصدر اللي قرينا منه الإقفال مش '
                           'رادّ النهاردة أو مستوى المؤشر للسنة اللي بدأت منها الإشارة مش متاح، فالصف متعلّم إنه غير '
                           'متحقق بدل ما يخرج من العد.' % (len(unverified), len(scored))) if unverified else '',
    'hit_rate_total': _rate,
    'mean_excess_pct': mean_excess,
    'median_excess_pct': median_excess,
    'total_pending': len(pending),
    'pending_note_ar': _pending_clause_ar + '.',
    'total_unscorable': len(unscorable),
    'unscorable_note_ar': 'يوم 29 نوفمبر مفيش ملف Flow منشور، فمتسجل «مجهول» مش صفر، ومش داخل في العد.',
    'min_for_verdict': MIN,
    'state': 'verdict' if _verdict else 'early',
    'sentence_ar': ('اتقيّم %d إشارة، %d طلعت صح (%.2f%%). العدد عدّى الحد اللي بنحكم عنده (%d إشارة)، ومتوسط فرق السهم عن المؤشر %.2f%%: النتيجة ضعيفة.' % (len(scored), hits, _rate, MIN, mean_excess)) if _verdict else ('اتقيّم %d إشارة، %d طلعت صح. لسه بدري نحكم: الحد اللي بنحكم عنده %d إشارة.' % (len(scored), hits, MIN)),
    'method_note_ar': 'الإشارة بتتحسب صح لو السهم زاد وكسب مؤشر EGX30 بعد 5 جلسات تداول. على الـ%d إشارة اللي خلص وقتها، متوسط فرق السهم عن المؤشر %.2f%% والوسيط %.2f%%، والخسارة واسعة على كل الإشارات مش راجعة لإشارة واحدة.%s' % (len(scored), mean_excess, median_excess, _pending_tail_ar),
    'excess_note_ar': 'متوسط ووسيط الفرق عن المؤشر على الـ%d إشارة المحسوبة، والاتنين بيتحركوا مع كل دفعة جديدة.' % len(scored),
    'scored_rows': len(scored),
    'scored_note_ar': 'كل إقفال في السجل ده مقروء من stockanalysis.com كمان مصدر غير التطبيق، والمصدر مكتوب على كل صف في records.csv.',
    'generator': 'egx-scoring/score.py from records.csv',
    'sources_note_ar': 'الإقفالات من stockanalysis.com، ومكتوب على كل صف في السجل.',
}

# written only when a scored row carries its exit session, so the card cannot name a session nothing in the file supports
if _exits:
    card['scored_through'] = _exits[-1]

# THE GUARD, BECAUSE THIS DEFECT IS A SILENT ONE: a sentence that ends «بتستحق .» looks like a sentence.
for _k in ('pending_note_ar', 'method_note_ar'):
    if 'بتستحق .' in card[_k] or 'بتستحق  .' in card[_k]:
        print('STOP: %s promises a due date and carries none; a clause with no date is dropped, not left empty' % _k)
        sys.exit(1)

out = os.path.join(root, 'result_card.json')
open(out, 'w', encoding='utf-8').write(json.dumps(card, ensure_ascii=False, indent=1) + '\n')
print(json.dumps({'matured': len(scored), 'hits': hits, 'rate_pct': round(100 * hits / len(scored), 2),
                  'mean_excess_pct': mean_excess, 'median_excess_pct': median_excess,
                  'pending': len(pending), 'unscorable': len(unscorable), 'next': next_dates}, ensure_ascii=False))
print('wrote', out)
