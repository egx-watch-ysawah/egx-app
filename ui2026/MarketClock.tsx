import React, { useEffect, useState } from 'react';

// EGX session: Sunday to Thursday, Cairo time: continuous trading 10:00 to 14:15, closing auction 14:15 to 14:25 (the day's price is
// fixed when the auction stops, at a random moment between 14:23 and 14:25), trade at the closing price 14:25 to 14:30. Source:
// exchange decision 681/2021 and the exchange's own trading-hours table. The clock names the phase, so it never calls the auction
// "open" and never disagrees with More.tsx, which shows the session as 10:00 to 14:15 with the auction to 14:30.
// Holidays: official national holidays 2026 from presidency.eg (read 2026-11-27). Dates after 2026 are NOT known here: no invented dates.
import HOLS from '../egx_holidays.json';
import { SESSION_OPEN as OPEN, CONTINUOUS_END, CLOSE_SETTLED, DAY_END, isTradingDay } from '../feed'; // the three session ends and one holiday list, shared with the data window
const H_YEAR = 2026;
const HOL: Record<string, string> = ((HOLS as any).names || {}) as Record<string, string>; // names and dates come from egx_holidays.json only
if (typeof console !== 'undefined' && !((HOLS as any).dates || []).length) console.warn('egx_holidays.json has no dates');
const DAYS = ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت'];
const MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];

const cairo = (d: Date) => {
  const p = new Intl.DateTimeFormat('en-US', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(d);
  const g = (t: string) => Number(p.find(x => x.type === t)!.value);
  return { y: g('year'), m: g('month'), d: g('day'), min: g('hour') * 60 + g('minute') };
};
const key = (y: number, m: number, d: number) => y + '-' + String(m).padStart(2, '0') + '-' + String(d).padStart(2, '0');
const dow = (y: number, m: number, d: number) => new Date(Date.UTC(y, m - 1, d)).getUTCDay();
const addDay = (y: number, m: number, d: number) => { const t = new Date(Date.UTC(y, m - 1, d + 1)); return { y: t.getUTCFullYear(), m: t.getUTCMonth() + 1, d: t.getUTCDate() }; };
const trading = isTradingDay;
const fmtD = (y: number, m: number, d: number) => DAYS[dow(y, m, d)] + ' ' + d + ' ' + MONTHS[m - 1];
const hm = (min: number) => { const h = Math.floor(min / 60), mm = min % 60; return (h > 12 ? h - 12 : h) + ':' + String(mm).padStart(2, '0') + (h >= 12 ? ' م' : ' ص'); };

export function marketState(now: Date) {
  const c = cairo(now);
  const k0 = key(c.y, c.m, c.d);
  const isHol = !trading(c.y, c.m, c.d) && dow(c.y, c.m, c.d) <= 4;
  const hol = isHol ? (HOL[k0] || 'إجازة رسمية') : undefined;
  const today = trading(c.y, c.m, c.d);
  let next = { y: c.y, m: c.m, d: c.d };
  let unknown = false;
  if (!(today && c.min < OPEN)) { next = addDay(c.y, c.m, c.d); }
  for (let i = 0; i < 14 && !trading(next.y, next.m, next.d); i++) next = addDay(next.y, next.m, next.d);
  if (next.y > H_YEAR || c.y > H_YEAR) unknown = true;
  let st: 'continuous' | 'auction' | 'tradeAtClose' | 'pre' | 'closed' | 'holiday' | 'weekend';
  if (today && c.min >= OPEN && c.min < CONTINUOUS_END) st = 'continuous';
  else if (today && c.min >= CONTINUOUS_END && c.min < CLOSE_SETTLED) st = 'auction';
  else if (today && c.min >= CLOSE_SETTLED && c.min < DAY_END) st = 'tradeAtClose';
  else if (today && c.min < OPEN) st = 'pre';
  else if (isHol) st = 'holiday';
  else if (today) st = 'closed';
  else st = 'weekend';
  return { st, c, hol, next, unknown };
}

export function MarketClock() {
  const [now, setNow] = useState(() => new Date());
  const [more, setMore] = useState(false);
  useEffect(() => { const t = setInterval(() => setNow(new Date()), 30000); return () => clearInterval(t); }, []);
  const s = marketState(now);
  const nxt = fmtD(s.next.y, s.next.m, s.next.d) + ' ' + hm(OPEN);
  const line = s.st === 'continuous' ? 'السوق مفتوح الآن، التداول المستمر لحد ' + hm(CONTINUOUS_END)
    : s.st === 'auction' ? 'التداول المستمر قفل ' + hm(CONTINUOUS_END) + '، ومزاد الإغلاق شغال، وسعر الإقفال بيتحدد قبل ' + hm(CLOSE_SETTLED)
    : s.st === 'tradeAtClose' ? 'سعر الإقفال اتحدد، والتداول بسعر الإقفال لحد ' + hm(DAY_END)
    : s.st === 'pre' ? 'السوق لسه ما فتحش، بيفتح النهاردة ' + hm(OPEN)
    : s.st === 'holiday' ? 'السوق مقفول النهاردة (إجازة: ' + s.hol + ')، الجلسة الجاية ' + nxt
    : s.st === 'closed' ? 'السوق قفل النهاردة ' + hm(DAY_END) + '، الجلسة الجاية ' + nxt
    : 'السوق مقفول (الجمعة والسبت إجازة)، الجلسة الجاية ' + nxt;
  return <div className={'mc ' + (s.st === 'continuous' || s.st === 'auction' || s.st === 'tradeAtClose' ? 'on' : '')} role="status">
    <span className="mc-d" aria-hidden="true" />
    <div style={{ flex: 1, minWidth: 0 }}>
      <button type="button" aria-expanded={more} onClick={() => setMore(v => !v)} style={{ width: '100%', minHeight: 44, display: 'flex', alignItems: 'center', gap: 8, background: 'transparent', border: 0, padding: 0, color: 'inherit', font: 'inherit', cursor: 'pointer', textAlign: 'start' }}><b style={{ flex: 1 }}>{line}</b><span aria-hidden="true" style={{ color: '#25b896', fontSize: 16 }}>{more ? '⌃' : '⌄'}</span></button>
      {more ? <>
      <small>بتوقيت القاهرة الآن {hm(s.c.min)} · تداول متواصل 10:00 ص–2:15 م، ومزاد إقفال لحد 2:30 م (الأحد للخميس).</small>
      {s.unknown ? <small>إجازات بعد 2026: لسه مش موجود هنا، راجع موقع البورصة قبل ما تعتمد على الموعد.</small> : null}
      <small>المواعيد: stock-market-hours.com، الإجازات الرسمية 2026: presidency.eg، قُرئت 27/11/2026. البورصة ممكن تغيّر أو تقفل أيام تانية، وهي اللي بتعلن عنها.</small></> : null}</div>
  </div>;
}
