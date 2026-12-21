// Reviewer-approved wording (1 Dec 2026) for two lines that spoke of "today" or of a hold without saying what it waits for.
const MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dAr = (iso: string, year: boolean) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || '')); return m ? Number(m[3]) + ' ' + MON[Number(m[2]) - 1] + (year ? ' ' + m[1] : '') : ''; };
// A page may print the date of the data it evaluated, and it may say that a later close is not yet evaluated, but
// it may never print a date it did not look at (main, 20 December 2026). On 20 December the price feed carried that
// day's bar while the signals had only been evaluated to 17 December, and the page told the reader no signal had
// fired at the 20 December close - a fact nobody had established. The evaluation date comes from the signals file.
// #/signals, block "إشارات آخر إقفال": no fired signal on the held stocks at the last evaluated close.
export const noFireLine = (evaluatedIso: string, priceIso?: string): string => {
  const d = dAr(evaluatedIso, false), p = dAr(String(priceIso || ''), false);
  const ev = String(evaluatedIso || '').slice(0, 10), px = String(priceIso || '').slice(0, 10);
  if (d && p && ev && px && ev !== px) return 'آخر إقفال اتقيّم لإشارات الأسهم الستة اللي بيتابعها القسم ده ' + d + '. إقفال ' + p + ' لسه ما اتقيّمش، والنتيجة دي مش معناها إن مفيش إشارة.';
  return d ? 'مفيش إشارة اتفعلت على أي من الأسهم الستة اللي بيتابعها القسم ده بإقفال ' + d + '.' : 'مفيش إشارة اتفعلت على أي من الأسهم الستة اللي بيتابعها القسم ده بآخر إقفال.';
};
// #/spark: a held session whose counts are equal (n of n) says what it waits for instead of "محتجزة ... 6 من 6".
export const heldEqualLine = (dateIso: string): string => { const d = dAr(dateIso, true); return (d ? 'جلسة ' + d : 'جلسة') + ' لسه ما اتحسبتش في الدفتر، مستنية باقي الأسهم.'; };
