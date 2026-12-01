// Reviewer-approved wording (1 Dec 2026) for a range card whose price is a not-yet-final TradingView print.
// Flag names are read in ONE place (PROV_FLAG, WITHHELD_FLAG). If the data engineer names them differently, change those two constants only.
export const PROV_FLAG = 'price_provisional', WITHHELD_FLAG = 'direction_withheld', UNCONFIRMED_FLAG = 'price_unconfirmed';
const MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dAr = (iso: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || '')); return m ? Number(m[3]) + ' ' + MON[Number(m[2]) - 1] : ''; };
// Label on the price line: "إقفال مبدئي 30 نوفمبر" (the date is the row's price_date, never typed here).
export const provisionalLabel = (priceDate: string): string => { const d = dAr(priceDate); return d ? 'إقفال مبدئي ' + d : 'إقفال مبدئي'; };
// Replaces the above / inside / below verdict only when direction is withheld.
export const DIRECTION_WITHHELD_LINE = 'الاتجاه بيتأكد بعد الإقفال النهائي.';
// A flag counts only when it is the boolean true. Missing, null, "true" strings: not provisional (old data keeps today's page).
export const provisionalView = (row: any): { label: string; withheld: boolean } | null => {
  if (!row || row[PROV_FLAG] !== true) return null;
  return { label: provisionalLabel(String(row.price_date || row.as_of || '')) + (row[UNCONFIRMED_FLAG] === true ? ' (قيد التأكيد)' : ''), withheld: row[WITHHELD_FLAG] === true };
};
