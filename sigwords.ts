// Reviewer-approved wording (1 Dec 2026) for two lines that spoke of "today" or of a hold without saying what it waits for.
const MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dAr = (iso: string, year: boolean) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || '')); return m ? Number(m[3]) + ' ' + MON[Number(m[2]) - 1] + (year ? ' ' + m[1] : '') : ''; };
// #/signals, block "إشارات آخر إقفال": no fired signal on the 6 held stocks at the last close (the date is the bar date, never "النهاردة").
export const noFireLine = (barIso: string): string => { const d = dAr(barIso, false); return d ? 'مفيش إشارة اتفعلت على أي سهم بإقفال ' + d + '.' : 'مفيش إشارة اتفعلت على أي سهم بآخر إقفال.'; };
// #/spark: a held session whose counts are equal (n of n) says what it waits for instead of "محتجزة ... 6 من 6".
export const heldEqualLine = (dateIso: string): string => { const d = dAr(dateIso, true); return (d ? 'جلسة ' + d : 'جلسة') + ' لسه ما اتحسبتش في الدفتر، مستنية باقي الأسهم.'; };
