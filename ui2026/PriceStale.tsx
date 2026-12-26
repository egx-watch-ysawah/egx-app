// Every price on a page has to agree about which session it came from. This note is the one place that says so:
// the home market panel and the signals page both render it, and it reads three things, never the clock alone:
//   - live_prices.json's session_date (the price side),
//   - each index block's own date, cross-checked against the stamp carried with that value (the index box),
//   - whether the price store has finished loading (the "بيتحمّل الأسعار" state).
// The index date is the date of the value inside the block, never the day the file was fetched: egx30_level.json
// carries session_date = today while every index inside it is dated the previous session, so reading the file's
// stamp would call yesterday's level today's. When a block's date and the stamp with its value disagree, the older
// of the two wins: a block that pairs today's date with yesterday's value then reads stale, which is the failure
// that would otherwise pass silently.
// One sentence per state, and the states are the real ones: everything stale, prices arriving while the index box
// is still on the previous close, and nothing to say. The condition is the files' own dates, so the note clears
// itself the moment they carry the expected session. The reason is named only when a stamp says which it is.
import React from 'react';
import { expectedPriceSession } from './session';

const ISO = /^\d{4}-\d{2}-\d{2}$/;
const dm = (d: string) => d.slice(8, 10) + '/' + d.slice(5, 7);
const cairoDay = (iso: string) => { const t = Date.parse(iso); return isNaN(t) ? '' : new Date(t).toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' }); };
const cairoTime = (iso: string) => { const t = Date.parse(iso); return isNaN(t) ? '' : new Date(t).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); };
const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });

// The Cairo day of a stamp that may be unix seconds or an ISO string. '' when it carries neither.
const stampDay = (x: any): string => {
  if (x === null || x === undefined || x === '') return '';
  if (typeof x === 'number' || /^\d+$/.test(String(x))) { const n = Number(x); return isFinite(n) && n > 1e9 ? new Date(n * 1000).toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' }) : ''; }
  const t = Date.parse(String(x)); return isNaN(t) ? '' : new Date(t).toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });
};
// The date a value is really from: its own date field, but never later than the stamp carried with that value.
export const valueDay = (date?: string, stamp?: any): string | undefined => {
  const d = typeof date === 'string' && ISO.test(date) ? date : '';
  const u = stampDay(stamp);
  if (!d) return u || undefined;
  if (!u) return d;
  return d < u ? d : u;
};

export type FeedFacts = {
  live?: any;                        // live_prices.json as the app holds it
  idxDates?: (string | undefined)[]; // the date of each index value on screen, from valueDay()
  ready?: boolean;                   // the price store finished loading
};

export function priceFeedNote(f: FeedFacts, exp: string = expectedPriceSession()): string | null {
  const live = f.live;
  const ps = live && typeof live.session_date === 'string' && ISO.test(live.session_date) ? live.session_date : '';
  const idx = (f.idxDates || []).filter((d): d is string => !!d && ISO.test(d) && d < exp).sort();
  const pricesStale = !!ps && ps < exp;
  if (!ps && !idx.length) return null; // no dated price and no dated index: nothing to judge, so say nothing
  const st = live && typeof live.fetched_at_utc === 'string' && !isNaN(Date.parse(live.fetched_at_utc)) ? live.fetched_at_utc : '';
  const time = st ? cairoTime(st) : '';
  const n = live && live.prices ? Object.keys(live.prices).length : 0;
  const idxClause = idx.length ? ' ومؤشرات EGX 30 و EGX 70 ' + (idx.length === 1 ? 'على إقفال ' : 'لسه على إقفال ') + dm(idx[0]) + '.' : '';
  if (pricesStale) {
    const why = !st ? '' : cairoDay(st) !== today()
      ? ' وملف الأسعار نفسه ما اتحدثش من ' + (cairoDay(st) === ps ? 'ساعتها' : dm(cairoDay(st)) + ' ' + time) + '.'
      : ' وملف الأسعار اتحدث النهارده ' + time + '، بس جلسة النهارده لسه ما وصلتش من المصدر.';
    return 'أسعار النهارده مش بتتحدث: اللي معروض إقفال جلسة ' + dm(ps) + (time ? '، وآخر وقت للسعر ' + time : '') + '.' + why + idxClause;
  }
  // The file carries the expected session: prices are arriving. What is still old, or still loading, is the story.
  if (f.ready === false) return 'الأسعار لسه بتتحمّل النهارده' + (n ? ': ' + n + ' سهم بس وصلوا لحد دلوقتي' : '') + '.' + idxClause;
  // A CAPTURE TAKEN BEFORE THE SETTLEMENT IS NOT THE CLOSE (main, 25 December 2026). live_prices.json now says which kind of
  // capture it is, and on 24 December the last round of the session was 14:43 - 23 of 224 rows between 1.5 and 5.2 per cent
  // from the settled close, presented as the session's price. The number is still the best price there is; the label was
  // what was wrong, so the label says it.
  // THE STAMP DECIDES IT, NOT THE FIELD (main, 25 December 2026). live_prices.json began carrying `settled` on 25 December,
  // so every file written before that carries no field at all - and a rule that reads the field says nothing about the files
  // already in the tree, which is exactly the state the live file was in when this was found. A capture stamped on the
  // session's own day at a Cairo time before the 15:30 settlement is a pre-settlement capture whatever the field says, and
  // a file with no stamp is left to the field rather than assumed either way.
  const settledStamp = ((): boolean | null => {
    if (!st) return null;
    if (cairoDay(st) !== (ps || exp)) return null;
    const hm = /^(\d{1,2}):(\d{2})$/.exec(cairoTime(st));
    if (!hm) return null;
    return Number(hm[1]) * 60 + Number(hm[2]) >= 15 * 60 + 30;
  })();
  if (settledStamp === false || (live && live.settled === false)) {
    // A BODY MUST NOT TALK ABOUT THE CLOSE ITS OWN FILE DOES NOT CARRY (main, 26 December 2026). This sentence used to say
    // the session's prices were "before the close", and a header above it could truthfully name a settled close from
    // another file - two correct sentences making one unreadable card, which is the contradiction he has blown up over
    // twice. It now says what it has and where it came from: the live read, its time, and that it is a trading price and
    // not a close. The close is the header's to name, and this sentence no longer competes with it.
    return 'آخر أسعار تداول وصلتنا' + (time ? ' من قراءة ' + time : '') + ' يوم ' + dm(ps || exp) +
      ' (ملف الأسعار اللحظية، مش سعر إقفال).' + idxClause;
  }
  if (!idx.length) return null; // prices current and the index box is current: nothing to say
  return 'أسعار النهارده ' + (n ? n + ' سهم بس' : 'لسه بتوصل') + '،' + idxClause.replace(/^ /, ' ') + ' فالأرقام دي مش من نفس اليوم.';
}

export function PriceStale(props: FeedFacts & { className?: string }) {
  const t = priceFeedNote(props);
  return t ? <p className={'pf-stale' + (props.className ? ' ' + props.className : '')} data-price-stale="1" role="status">{t}</p> : null;
}
