"""Score the Flow+Peers signals from records.csv and write the card the app publishes.

This is the generator result_card.json never had in the repo: the app copies and renders the file, and until now
nothing in it could reproduce the counts on it.

Measure, in one line: a signal is MATURED when five trading sessions have closed since it fired and its 5th-session
close has been read from an outside source (stockanalysis.com, named per row); it is a HIT when the stock's return
over those five sessions is positive AND greater than the EGX30's return over the same five sessions. It is not a
"moved five percent either way" measure.

Usage: python3 score.py [dir]   (default: this file's directory)
Writes result_card.json beside records.csv and fails loudly if the numbers move off the ones last reported.
"""
import csv, json, os, statistics, sys

root = os.path.dirname(os.path.abspath(__file__)) if len(sys.argv) < 2 else os.path.abspath(sys.argv[1])
rows = list(csv.DictReader(open(os.path.join(root, 'records.csv'), encoding='utf-8')))

scored = [r for r in rows if r['status'] == 'scored']
pending = [r for r in rows if r['status'] == 'pending']
unscorable = [r for r in rows if r['status'].startswith('unscorable')]

hits = sum(1 for r in scored if r['hit'].strip() == '1')
excess = [float(r['ret_h5']) - float(r['bench_ret_h5']) for r in scored]
mean_excess = round(statistics.fmean(excess), 2)
median_excess = round(statistics.median(excess), 2)

# The numbers last reported to main on 11 December 2026. A change here is a change to a published figure, so it fails
# loudly instead of quietly rewriting the card.
EXPECTED = {'matured': 22, 'hits': 5, 'mean': -3.19, 'median': -3.56}
got = {'matured': len(scored), 'hits': hits, 'mean': mean_excess, 'median': median_excess}
if got != EXPECTED:
    print('STOP: the scored set moved off the last reported figures')
    print('  expected', EXPECTED)
    print('  computed', got)
    print('  a new matured batch is a real change: update EXPECTED in this file with the new numbers and say so in the report')
    sys.exit(1)

next_dates = sorted({r['source_h5'].split('matures ')[-1].split(' close')[0] for r in pending if 'matures' in r['source_h5']})
next_ar = ' و'.join('%d %s' % (int(d.split('-')[2]), {1: 'يناير', 2: 'فبراير', 3: 'مارس', 4: 'أبريل', 5: 'مايو', 6: 'يونيو', 7: 'يوليو', 8: 'أغسطس', 9: 'سبتمبر', 10: 'أكتوبر', 11: 'نوفمبر', 12: 'ديسمبر'}[int(d.split('-')[1])]) for d in next_dates)

MIN = 30
card = {
    # as_of is when this card was written; session_date is the last trading session whose flow file was read.
    'as_of': '2026-12-12T10:10:00+02:00',
    'session_date': '2026-12-10',
    'events_today': 0,
    'hits_today': 0,
    'events_today_note_ar': 'ملف الـFlow بتاع جلسة 10 ديسمبر منشور وفيه 95 سهم وصفر إشارة، يعني صفر حقيقي مش يوم مجهول. ومفيش دفعة خلص وقتها في الجلسة دي، فالعد زي ما هو.',
    'total_matured': len(scored),
    'total_hits': hits,
    'hit_rate_total': None,
    'mean_excess_pct': mean_excess,
    'median_excess_pct': median_excess,
    'total_pending': len(pending),
    'pending_note_ar': 'باقي %d %s، بتستحق %s.' % (len(pending), 'إشارات' if 3 <= len(pending) <= 10 else 'إشارة', next_ar),
    'total_unscorable': len(unscorable),
    'unscorable_note_ar': 'يوم 29 نوفمبر مفيش ملف Flow منشور، فمتسجل «مجهول» مش صفر، ومش داخل في العد.',
    'min_for_verdict': MIN,
    'state': 'early',
    'sentence_ar': 'اتقيّم %d إشارة، %d طلعت صح. لسه بدري نحكم: الحد اللي بنحكم عنده %d إشارة.' % (len(scored), hits, MIN),
    'method_note_ar': 'الإشارة بتتحسب صح لو السهم زاد وكسب مؤشر EGX30 بعد 5 جلسات تداول. على الـ%d إشارة اللي خلص وقتها، متوسط فرق السهم عن المؤشر %.2f%% والوسيط %.2f%%، والخسارة واسعة على كل الإشارات مش راجعة لإشارة واحدة. باقي %d %s بتستحق %s.' % (len(scored), mean_excess, median_excess, len(pending), 'إشارات' if 3 <= len(pending) <= 10 else 'إشارة', next_ar),
    'excess_note_ar': 'متوسط ووسيط الفرق عن المؤشر على الـ%d إشارة المحسوبة، والاتنين بيتحركوا مع كل دفعة جديدة.' % len(scored),
    'scored_rows': len(scored),
    'scored_note_ar': 'كل إقفال في السجل ده مقروء من stockanalysis.com كمان مصدر غير التطبيق، والمصدر مكتوب على كل صف في records.csv.',
    'generator': 'egx-scoring/score.py from records.csv',
    'sources_note_ar': 'الإقفالات من stockanalysis.com، ومكتوب على كل صف في السجل.',
}

out = os.path.join(root, 'result_card.json')
open(out, 'w', encoding='utf-8').write(json.dumps(card, ensure_ascii=False, indent=1) + '\n')
print(json.dumps({'matured': len(scored), 'hits': hits, 'rate_pct': round(100 * hits / len(scored), 2),
                  'mean_excess_pct': mean_excess, 'median_excess_pct': median_excess,
                  'pending': len(pending), 'unscorable': len(unscorable), 'next': next_dates}, ensure_ascii=False))
print('wrote', out)
