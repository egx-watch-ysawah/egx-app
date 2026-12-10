// While live_prices.json's session_date is older than the session the market should be carrying, nothing on the
// page may read yesterday's close as the last value. One sentence, the same words on every surface that shows a
// price, so the home market panel, the index box under it and the signals page cannot tell three stories.
// The condition is the file's own session_date, not the clock, so the line clears itself the moment today's
// prices write. The reason is named only when the file's own stamp says which of the two it is: the file was not
// refreshed, or it was refreshed and the source has not published the session yet.
import React from 'react';
import { useLivePrices } from '../livepx';
import { expectedPriceSession } from './session';

const ISO = /^\d{4}-\d{2}-\d{2}$/;
const dm = (d: string) => d.slice(8, 10) + '/' + d.slice(5, 7);
const cairoDay = (iso: string) => { const t = Date.parse(iso); return isNaN(t) ? '' : new Date(t).toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' }); };
const cairoTime = (iso: string) => { const t = Date.parse(iso); return isNaN(t) ? '' : new Date(t).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); };
const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });

export function priceStaleText(f: any, exp: string = expectedPriceSession()): string | null {
  const sd = f && typeof f.session_date === 'string' && ISO.test(f.session_date) ? f.session_date : '';
  if (!sd || !ISO.test(exp) || sd >= exp) return null; // current session, or the field is not there to judge by
  const st = f && typeof f.fetched_at_utc === 'string' && !isNaN(Date.parse(f.fetched_at_utc)) ? f.fetched_at_utc : '';
  const stampDay = st ? cairoDay(st) : '';
  const time = st ? cairoTime(st) : '';
  const why = !st ? '' : stampDay !== today()
    ? ' وملف الأسعار نفسه ما اتحدثش من ' + (stampDay === sd ? 'ساعتها' : dm(stampDay) + ' ' + time) + '.'
    : ' وملف الأسعار اتحدث النهارده ' + time + '، بس جلسة النهارده لسه ما وصلتش من المصدر.';
  return 'أسعار النهارده مش بتتحدث: اللي معروض إقفال جلسة ' + dm(sd) + (time ? '، وآخر وقت للسعر ' + time : '') + '.' + why;
}

export function PriceStale({ className }: { className?: string }) {
  const f = useLivePrices();
  const t = priceStaleText(f);
  return t ? <p className={'pf-stale' + (className ? ' ' + className : '')} data-price-stale="1" role="status">{t}</p> : null;
}
