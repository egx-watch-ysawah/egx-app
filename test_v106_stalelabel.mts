// A card must not hold two sentences about two files and say nothing about which is which. Written 26 December 2026:
// the home panel's header named a settled close from opportunities.json while the note under it said the session's
// prices were "still before the close", read from live_prices.json's 14:43 capture. Both true, jointly unreadable, and
// it reads as the fault he has blown up over twice. The rule this pins: a body must not talk about the close its own
// file does not carry - it says what price it has, from which file, at what time, and leaves the close to the header.
import fs from 'fs';
(globalThis as any).window = {};
const P: any = await import('./ui2026/PriceStale.tsx');
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };

// live_prices.json as it stood on 24 December: the session's own day, captured 12:43:58Z (14:43 Cairo), no settled field.
const live = { session_date: '2026-12-24', fetched_at_utc: '2026-12-24T12:43:58Z', prices: {} };
const note = P.priceFeedNote({ live, ready: true }, '2026-12-24') as string;
t('L1 the note exists for a pre-settlement capture', !!note, note);
t('L2 it names the file it speaks for', note.indexOf('ملف الأسعار اللحظية') > 0, note);
t('L3 it says it is not a close, without claiming to know the close', note.indexOf('مش سعر إقفال') > 0 && note.indexOf('لسه قبل الإقفال') < 0, note);
t('L4 it gives the price its own time', note.indexOf('14:43') > 0, note);
t('L5 it no longer argues about the close', note.indexOf('الإقفال بيتحسب') < 0, note);

// The header names its own file, so the two sentences can no longer be read as one contradiction.
const oc = fs.readFileSync('ui2026/OpportunityCard.tsx', 'utf8');
t('L6 the opportunities header names the opportunities scan', oc.indexOf('مسح الفرص اتعمل الساعة') > 0);
t('L7 and the live note is not rendered on the same surface as a close claim', fs.readFileSync('ui2026/HomePanel.tsx', 'utf8').indexOf('<PriceStale') > 0);
process.exit(bad ? 1 : 0);
