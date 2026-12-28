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

scored = [r for r in rows if r['status'] == 'scored']
pending = [r for r in rows if r['status'] == 'pending']
unscorable = [r for r in rows if r['status'].startswith('unscorable')]

hits = sum(1 for r in scored if r['hit'].strip() == '1')
excess = [float(r['ret_h5']) - float(r['bench_ret_h5']) for r in scored]
mean_excess = round(statistics.fmean(excess), 2)
median_excess = round(statistics.median(excess), 2)

# The numbers last reported to main on 11 December 2026. A change here is a change to a published figure, so it fails
# loudly instead of quietly rewriting the card.
EXPECTED = {'matured': 33, 'hits': 7, 'mean': -3.29, 'median': -3.53}   # moved 24 December 2026: the eleven
# December fires matured and the ledger was given the outside closes it had never been given. 22/5 was the last
# reported set; 33/7 is the reviewer's own count, arrived at by the writer rather than by appending rows.
got = {'matured': len(scored), 'hits': hits, 'mean': mean_excess, 'median': median_excess}
if got != EXPECTED:
    print('STOP: the scored set moved off the last reported figures')
    print('  expected', EXPECTED)
    print('  computed', got)
    print('  a new matured batch is a real change: update EXPECTED in this file with the new numbers and say so in the report')
    sys.exit(1)

MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
day_ar = lambda d: '%d %s' % (int(d[8:10]), MON[int(d[5:7]) - 1])

# A batch that matures at the session the flow file already covers means records.csv has not been rebuilt for it yet.
# The card may not say no batch matured at that session while one is sitting there unread.
late = [r for r in pending if re.search(r'matures ' + session_date + r'(\s|$)', r.get('source_h5') or '')]
if late:
    print('STOP: %d pending row(s) mature at the %s close the flow file already covers, so records.csv is behind it'
          % (len(late), session_date))
    print('  run build_records.py first: the card may not say no batch matured at that session while one is waiting')
    sys.exit(1)

next_dates = sorted({r['source_h5'].split('matures ')[-1].split(' close')[0] for r in pending if 'matures' in r['source_h5']})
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
_due_of = lambda r: (r['source_h5'].split('matures ')[-1].split(' close')[0] if 'matures' in (r.get('source_h5') or '') else '')
_dated = [d for d in next_dates if d and d <= _COV]
_undated = len([r for r in pending if _due_of(r) > _COV])
next_ar_dated = ' و'.join(day_ar(d) for d in _dated)

# A DATE SLOT WITH NOTHING IN IT (todo-01MAW0K2AVKRM0ZZ8AAATB3Z1E, 28 December 2026). With nothing pending the sentence
# read «باقي 0 إشارة، بتستحق .» - a clause that promises a date and then stops. Zero pending is a real state and it gets
# its own words; the clause is dropped rather than left holding an empty slot, and the guard below refuses to write one.
_pl = 'إشارات' if 3 <= len(pending) <= 10 else 'إشارة'
if not pending:
    _pending_clause_ar = 'مفيش إشارة مستنية دلوقتي'
elif not _undated:
    _pending_clause_ar = 'باقي %d %s، بتستحق %s' % (len(pending), _pl, next_ar)
elif not _dated:
    _pending_clause_ar = 'باقي %d %s، ولسه ما كملش خمس جلسات بعد إشارته' % (len(pending), _pl)
else:
    _pending_clause_ar = ('باقي %d %s: %d بتستحق %s، والباقي لسه ما كملش خمس جلسات بعد إشارته'
                          % (len(pending), _pl, len(pending) - _undated, next_ar_dated))
_pending_tail_ar = (' ' + _pending_clause_ar + '.') if pending else ' ومفيش إشارة مستنية دلوقتي.'

# as_of is when this card was written, so it is this run's clock, stamped on the offset the flow file was written on.
try:
    off = dt.datetime.fromisoformat(str(flow.get('generated_at') or '')).utcoffset()
except ValueError:
    off = None
as_of = dt.datetime.now(dt.timezone(off or dt.timedelta(hours=2))).replace(microsecond=0).isoformat()

# Both claims below are read off the flow file and records.csv, not typed: the session it covers, how many stocks it
# carried, how many fires it produced, and that nothing matured at that session (guarded above, so it is true here).
if events_today:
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
_rate = round(100 * hits / len(scored), 2) if scored else None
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
