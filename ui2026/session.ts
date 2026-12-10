// When the close on the page is not the last session the market has had, the page has to say so.
// EGX trades Sunday to Thursday. close-build runs after 16:40 Cairo and takes a few minutes, so
// before 17:30 on a trading day today's close legitimately does not exist yet and the previous
// session is the expected one. Holidays are the same list MarketClock uses, bundled at build time.
// The warning is only as good as egx_holidays.json: a holiday nobody has entered yet reads as a
// trading day, so the day after it the expected session comes out one weekday early and the line
// would show when it should not. Keep the list ahead of the calendar.
import HOLS from '../egx_holidays.json';

const CLOSE_READY_MIN = 17 * 60 + 30;
const ISO = /^\d{4}-\d{2}-\d{2}$/;
const HOL: Set<string> = new Set<string>(((HOLS as any).dates || []).filter((x: any) => typeof x === 'string'));

function cairo(now: Date): { date: string; mins: number } {
  const f = new Intl.DateTimeFormat('en-CA', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false });
  const p: any = {};
  f.formatToParts(now).forEach(x => { p[x.type] = x.value; });
  return { date: p.year + '-' + p.month + '-' + p.day, mins: (+p.hour) * 60 + (+p.minute) };
}
const shift = (d: string, n: number) => { const t = new Date(d + 'T00:00:00Z'); t.setUTCDate(t.getUTCDate() + n); return t.toISOString().slice(0, 10); };
const trading = (d: string) => { const w = new Date(d + 'T00:00:00Z').getUTCDay(); return w !== 5 && w !== 6 && !HOL.has(d); };

export function lastExpectedSession(now: Date = new Date()): string {
  const { date, mins } = cairo(now);
  let d = mins >= CLOSE_READY_MIN && trading(date) ? date : shift(date, -1);
  for (let i = 0; i < 21 && !trading(d); i++) d = shift(d, -1);
  return d;
}

// The session a live price feed should be carrying right now: today while today is a trading day, otherwise
// the last trading day. Not the same question as lastExpectedSession, which waits until 17:30 because a close
// is not written before then; a live price file is expected to carry today's session from the open.
export function expectedPriceSession(now: Date = new Date()): string {
  const { date } = cairo(now);
  let d = date;
  for (let i = 0; i < 21 && !trading(d); i++) d = shift(d, -1);
  return d;
}

const dm = (d: string) => d.slice(8, 10) + '/' + d.slice(5, 7);

// One sentence, the same everywhere it appears. Null when the close is the expected session.
export function staleCloseLine(closeDate?: string, expected?: string): string | null {
  if (!closeDate || !expected || !ISO.test(closeDate) || !ISO.test(expected)) return null;
  if (closeDate >= expected) return null;
  return 'الإقفال اللي فوق من يوم ' + dm(closeDate) + '، وإقفال يوم ' + dm(expected) + ' لسه ما نزلش.';
}
