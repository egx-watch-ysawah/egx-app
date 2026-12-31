import React from 'react';
import { Arrow } from './Why';
import { useCapitalReturns } from './CapitalReturns';
import { srcAr } from '../srcname';
import { DATA } from '../data';
import { useStarta, inSessionNow } from '../feed';
import { useLivePrices, liveRow, IDXREF, HOLD_OLD_CLOSE, STALE_MIN, FILE_STALE_MIN, ageMin, olderThan, isLiveCode, lastGoodStamp } from '../livepx';
import { closedSnap, cairoYMD } from '../livestore';
import { CONT } from '../storestock';
import { loadStoreIndex } from '../storeindex';
import { isTradingDay, CLOSE_SETTLED, predatesClose } from '../feed';
import { tvRef, useTvFile, hasTvRow, tvFinalDm } from '../tvclose';
import type { TvRow } from '../tvclose';
const hm = (iso: string) => { const d = new Date(iso); return isNaN(+d) ? '' : d.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); };
const sg = (v: number, d: number) => (v > 0 ? '+' : v < 0 ? '-' : '') + Math.abs(v).toFixed(d);
// The day and month of a stamp in Cairo, the form the price lines use.
const snapDm = (iso: string) => new Date(iso).toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' });
// CPCI wording pilot only (owner-approved 17 Dec 2026 18:15, go-ahead 19:42): name the stored close and the missing sessions, never claim the stock did not trade.
const PILOT_CODES = ['CPCI'];
const AR_M = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const arDM = (x: string) => (+x.slice(8, 10)) + ' ' + (AR_M[+x.slice(5, 7) - 1] || '');
const missAr = (a: string[]) => (+a[0].slice(8, 10)) + ' و' + (+a[1].slice(8, 10)) + ' ' + (AR_M[+a[1].slice(5, 7) - 1] || '');
const missList = (a: string[]) => (a || []).map(x => +String(x).slice(8, 10)).join(' و');
// Official close = last shipped bar, used only when its date is the newest bar date across the universe. Day change is computed from it, never from the feed's own prev.
const lastDate = (() => { let m = ''; const st = (DATA as any).stocks || {}; for (const k of Object.keys(st)) { const b = st[k] && st[k].bars; const d = b && b.length ? String(b[b.length - 1][0]) : ''; if (d > m) m = d; } return m; })();
export const lastCloseDate = lastDate; // newest shipped bar date = the last confirmed close
export function official(k: string): number | null { const b = (DATA as any).stocks[k]?.bars; if (!b || !b.length) return null; const r = b[b.length - 1]; return String(r[0]) === lastDate && r[4] > 0 ? r[4] : null; }
const cairoToday = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });
// Reference close for the day change. After the nightly bar update the last bar can already be today's close; then the reference is the bar before it. Only when the feed's Cairo date is later than the last bar does the last bar serve as the reference.
const lastOf = (k: string) => (IDXREF[k] ? IDXREF[k][1] : '') || lastDate;
// One base rule: a TradingView close for the session after Starta's last bar (tv_close_rows.json) is the day-change base until Starta's bar arrives.
export function refClose(k: string): number | null { const tb = tvRef(k, lastOf(k)); if (tb) return tb.close; const b = (DATA as any).stocks[k]?.bars; if (!b || b.length < 2) { const x = IDXREF[k]; return x && x[0] > 0 && x[1] === lastDate && x[1] < cairoToday() ? x[0] : null; } const r = b[b.length - 1]; if (String(r[0]) !== lastDate) return null; const x = cairoToday() > lastDate ? r : b[b.length - 2]; return x[4] > 0 ? x[4] : null; }
export const lastBarIso = () => lastDate;
export const dataIsToday = () => lastDate === cairoToday();
export const lastBarAr = () => (lastDate ? lastDate.slice(8, 10) + '/' + lastDate.slice(5, 7) : '');
export function refDateAr(): string { const st = (DATA as any).stocks || {}; for (const k of Object.keys(st)) { const b = st[k] && st[k].bars; if (b && b.length > 1 && String(b[b.length - 1][0]) === lastDate) { const d = String(cairoToday() > lastDate ? lastDate : b[b.length - 2][0]); return d.slice(8, 10) + '/' + d.slice(5, 7); } } return ''; }
// Sanity guard. bad = price is more than 12% from the reference (daily limit is 10%): reject the row. noPrev = the feed's own prev differs from the reference: price only, no change.
const warned = new Set<string>();
export function guard(k: string, price: number, feedPrev: number | undefined, ref: number | null): 'ok' | 'bad' | 'noPrev' | 'noRef' {
  if (!ref) { if (!warned.has(k + 'noRef')) { warned.add(k + 'noRef'); console.warn('live row unverified, no reference close', k, price); } return 'noRef'; }
  let r: 'ok' | 'bad' | 'noPrev' | 'noRef' = 'ok';
  if (Math.abs(price / ref - 1) > 0.205) r = 'bad';
  else if (typeof feedPrev === 'number' && feedPrev > 0 && Math.abs(feedPrev - ref) > Math.max(0.005 * ref, 0.0015)) r = 'noPrev';
  if (r !== 'ok' && !warned.has(k + r)) { warned.add(k + r); console.warn('live row rejected', k, r, { price, feedPrev, ref }); }
  return r;
}
export type LiveQ = { tvb?: boolean; snap?: boolean; snapAt?: string; preClose?: boolean; bd?: string; ts?: string; price: number; ch: number | null; ab: number | null; src: string; at: string; hold: boolean; stale: boolean; oc: number | null; over?: boolean; np?: boolean; lt?: boolean; mp?: boolean; nt?: boolean; ut?: number; stu?: boolean }; // stu: the price moved between our files while the stamp stood still, so the stamp is not this row's price time // ut: the row's own update stamp, when the file carries one // nt: today's price with no announced time (the writer dated it from evidence, not from a feed stamp)
// Shared by the stock page block and the portfolio cards. null outside the session or with no usable row.
export function useLiveQ(k: string): LiveQ | null { useTvFile(); return quoteFor(useStarta(), useLivePrices(), k); }
// The one price rule for every screen: a fresh Starta row that has a reference close, else the file row, else nothing. Pure: callers pass the two feeds.
const rp = (v: number) => +(v >= 1 ? v.toFixed(2) : v.toFixed(3)); // percent from the prices as printed
export function quoteFor(f: ReturnType<typeof useStarta>, file: ReturnType<typeof useLivePrices>, k: string): LiveQ | null {
  const tvr = tvRef(k, lastOf(k)); const oc = refClose(k); let fprev: number | undefined;
  const bdTv = tvr ? tvr.date : undefined;
  if (!inSessionNow()) return null;
  if (file && file.held_back && file.held_back[k]) return null; // the writer holds this code back (over the limit, no trades, not trading): no block
  let price = 0, at = '', src = '', got = 0; let noRefRow = false; let lastTr = false; let mpRow = false; let nt = false; let utv = 0;
  const row = f && f.rows[k];
  if (row && !row.stale && row.price > 0 && oc) { price = row.price; src = row.src === 'tv' ? 'TradingView' : 'Starta Markets'; // THE DETAIL PATH READ THE SAME FILE DIFFERENTLY FROM THE TICKER (main, 24 December 2026, reverted the same morning when it
    // went out attached to an unrelated crash; landed alone 26 December). A tv row left `at` empty here, so the read-time branch
    // never fired and the delay was computed from nothing. The file's fetched_at is what we did - we read the source then - and
    // it is the field the ticker path already uses. Not the source's own stamp, which lags and moves backwards.
    at = row.src === 'tv' ? String((file && file.fetched_at_utc) || '') : row.at; got = row.got || 0; fprev = row.prev; utv = Number((row as any).ut) || 0; }
  else { const lv = liveRow(file, k, undefined); if (lv && !lv.stale) { price = lv.r.price; src = 'TradingView'; const raw: any = lv.r as any;
    // A PRICE WITH NO ANNOUNCED TIME SAYS SO (main, 23 December 2026). The writer dates a row today when three facts put the print after
    // yesterday's close and drops the feed's stamp with it, because that stamp lags and moves backwards. Falling back to the file's
    // fetched_at here would print the file's fetch time in the price's own time slot - a gap reading as a time. The row is marked
    // date_derived, so the page names the session it stands behind and says the time is not known instead of inventing one.
    nt = raw.date_derived === 'stale_stamp' && !(Number(raw.ut) > 0);
    // THE READ TIME, NOT THE SOURCE'S STAMP (main, 23 December 2026). This branch ran for one morning with the row's own ut preferred over the
    // file's stamp, on the assumption that ut was the price's time. It is not: TradingView's update_time lags the price it accompanies by
    // 15-30 minutes and moves in bursts, and on 23 December the price moved under a frozen stamp twice in one hour (ETEL 146.51->146.58 with
    // ut held at 10:02:50; AALR 210.55->209.25 with ut held at 10:01:28). Printing it puts a number the source admits is lagging into the slot
    // where a reader expects the price's own time, and it looks more specific than the truth. The file's fetched_at is what we did: we read
    // the source then. The render calls it a read and the delay label adds the source's own fifteen to its age, so the reader gets the total.
    at = nt ? '' : file!.fetched_at_utc; fprev = lv.r.prev; utv = Number((lv.r as any).ut) || 0; noRefRow = lv.r.has_ref === false; lastTr = lv.r.last_trade === true || lv.r.volume === 0; mpRow = lv.r.may_be_prev_session === true; } }
  // THE ROW'S OWN STAMP, READ FROM THE FILE, NOT FROM WHICHEVER BRANCH BUILT THE QUOTE (31 December 2026). The two
  // branches above read different objects and one of them carries no ut, so reading it from the branch left the chip
  // printing the read time on a row that was 137 minutes stale. The file's prices[k] is the one place the stamp lives.
  if (!utv && file && (file as any).prices && (file as any).prices[k]) utv = Number(((file as any).prices[k] as any).ut) || 0;
  // THE STAMP THAT DID NOT MOVE WITH ITS PRICE (31 December 2026, the user's «موافق»). The writer compares each round with the
  // one before it and marks a row whose price changed while its update stamp stood still. On that row the stamp is not the time
  // of the last price change - it is a stamp the source left behind - so the chip drops that half and keeps our read.
  const stu = !!(file && (file as any).prices && (file as any).prices[k] && ((file as any).prices[k] as any).stu === true);
  if (!(price > 0)) return null;
  if (noRefRow) { const rc = refClose(k); if (rc && Math.abs(price / rc - 1) > 0.205) return null; return { ts: at || (got ? new Date(got).toISOString() : ''), price, ch: null, ab: null, src, at, hold: false, stale: nt ? false : olderThan(at, FILE_STALE_MIN), oc: null, lt: lastTr, nt, ut: utv || undefined, stu: stu || undefined }; } // no official close at the writer: price only
  const g = guard(k, price, fprev, oc);
  // No reference close in the app for this code (its last official bar is older than the feed's prev, e.g. Starta stale since 26/11 and no TradingView base yet): the live price is still a real, dated TradingView price, so show it alone with no change and no verdict, exactly like a row the writer has no close for. The feed's own prev is the only sanity check left (12%, the same bound the guard uses). Without a usable prev it stays hidden.
  if (g === 'noRef') { if (!(typeof fprev === 'number' && fprev > 0) || Math.abs(price / fprev - 1) > 0.205) return null;
    // The app has no reference close of its own for this code (not in the bundled bars, and idx/index.json has no usable row):
    // the feed row's own previous close is a real, dated base - the writer marks has_ref false when it has none - so the change
    // is measured from it rather than dropped. Where refClose resolves above it still wins, so one code cannot show two changes.
    return { ts: at || (got ? new Date(got).toISOString() : ''), price, ch: 100 * (rp(price) / rp(fprev) - 1), ab: +(rp(price) - rp(fprev)).toFixed(3), src, at, hold: false, stale: nt ? false : olderThan(at, FILE_STALE_MIN), oc: rp(fprev), lt: lastTr, nt, ut: utv || undefined, stu: stu || undefined }; }
  const hold = HOLD_OLD_CLOSE.includes(k); const stale = nt ? false : src === 'TradingView' && !at ? (!got || Date.now() - got > STALE_MIN * 60000) : olderThan(at, src === 'TradingView' ? FILE_STALE_MIN : STALE_MIN);
  return { tvb: !!tvr, bd: bdTv, ts: at || (got ? new Date(got).toISOString() : ''), nt, price, ch: !hold && !mpRow && oc && g === 'ok' ? 100 * (rp(price) / rp(oc) - 1) : null, ab: !hold && !mpRow && oc && g === 'ok' ? +(rp(price) - rp(oc)).toFixed(3) : null, src, at, hold, stale, oc, over: g === 'bad', np: g === 'noPrev', lt: lastTr, mp: mpRow || undefined, ut: utv || undefined, stu: stu || undefined };
}
export const liveDate = refDateAr();
// Market closed: the stock page shows the same snapshot price the lists show (closedSnap: dated after the shipped close, on a trading day, stamped at or after 14:30, previous close matching ours), with the shipped close date as its base.
export function useClosedQ(k: string): LiveQ | null { return closedQuote(useStarta(), useLivePrices(), k); }
// The store already holds today's TradingView bar, fetched at or after the 15:00 cutoff (Youssef 20:11): that bar is final and an older live tick must not replace it.
export const storeFinalToday = (st: any): boolean => { if (!st || !st.storeFetched || !Array.isArray(st.bars) || !st.bars.length) return false; if (!(st.tvBars && st.tvBars.last_bar_from_tv === true) && !(st.storeLastSrc === 'TradingView' && st.storeTvVolFinal === true)) return false; const lb = String(st.bars[st.bars.length - 1][0]); const d = tvFinalDm(st.storeFetched); return !!d && lb.slice(8, 10) + '/' + lb.slice(5, 7) === d; };
// Stocks outside data.json are store-loaded by the page hook, not in DATA.stocks: the page registers its store stock so closedQuote sees the same final bar.
const STORE_PAGE: Record<string, any> = {}; export const registerStorePage = (k: string, s: any) => { if (s && s.storeFile) STORE_PAGE[k] = s; };
// A code whose series does not reach the market's last session carries the store's own record of it (store/<CODE>.json
// continuity, written by store_extend_session.py). The page reads that record rather than inferring a reason from a gap.
// FAIL CLOSED (main, 17 December): a lookup that can miss must not mean "fine". The store index carries every code's
// own last bar and the market's last session; a code whose bar is the market session is trading, one behind it has
// stopped, and no row at all is UNKNOWN - which withholds the comparison rather than asserting it.
export function useCont(k: string): { known: boolean; suspended: boolean; as_of: string; cont: any } {
  const [si, setSi] = React.useState<any>(null);
  React.useEffect(() => { let on = true; loadStoreIndex().then(x => { if (on) setSi(x); }); return () => { on = false; }; }, []);
  const cont = contOf(k);
  const row = si && si.rows && si.rows[String(k).toUpperCase()];
  const max = si && si.as_of_max;
  const as_of = row && row.date ? String(row.date) : (cont && cont.as_of ? String(cont.as_of) : '');
  const known = !!(as_of && max);
  const suspended = known ? as_of < String(max) : false;
  return { known, suspended, as_of, cont };
}
export const contOf = (k: string): any => { const a = (DATA as any).stocks && (DATA as any).stocks[k]; return (a && a.storeContinuity) || (STORE_PAGE[k] && STORE_PAGE[k].storeContinuity) || CONT[String(k).toUpperCase()] || null; };
export function closedQuote(f: ReturnType<typeof useStarta>, file: ReturnType<typeof useLivePrices>, k: string): LiveQ | null {
  if (inSessionNow()) return null;
  { const st = storeFinalToday((DATA as any).stocks[k]) || !STORE_PAGE[k] ? (DATA as any).stocks[k] : STORE_PAGE[k]; const td = file ? cairoYMD(file.fetched_at_utc) : null; if (storeFinalToday(st) && (!td || td.d <= String(st.bars[st.bars.length - 1][0]))) return null; } // only a tick dated after the store bar may still show as a newer snapshot
  const tb = tvRef(k, lastOf(k)); const x = IDXREF[k]; const base = tb ? tb.close : x ? x[0] : refClose(k); const bd = tb ? tb.date : x ? x[1] : lastDate;
  if (!(base > 0) || !bd) { // no shipped close to compare with: the file's snapshot price only (same price the Others list shows), no change
    const v: any = file && file.prices[k]; const t = file ? cairoYMD(file.fetched_at_utc) : null;
    if (!v || !(v.price > 0) || !file || (file.held_back && file.held_back[k]) || !t || !isTradingDay(t.y, t.mo, t.da) || t.m < CLOSE_SETTLED) return null;
    const qAt = Number(v.ut) > 0 ? new Date(Number(v.ut) * 1000).toISOString() : file.fetched_at_utc; // the price's own time, not the writer's stamp
    return { snap: true, ts: qAt, snapAt: qAt, preClose: predatesClose(qAt), price: rp(v.price), ch: null, ab: null, src: 'TradingView', at: qAt, hold: false, stale: false, oc: null };
  }
  const cs = closedSnap({ feed: f, file } as any, k, base, bd); if (!cs || cs === 'over') return null;
  // A snapshot carries what it is: the price's own time and whether it was taken before the session close. The caller can
  // no longer receive a snapshot it cannot tell from a close.
  return { tvb: !!tb, snap: true, bd, ts: cs.at, snapAt: cs.at, preClose: cs.preClose, price: cs.price, ch: cs.ch, ab: +(cs.price - rp(base)).toFixed(3), src: cs.src, at: cs.at, hold: false, stale: false, oc: base };
}
// After the close the TradingView close row (tv_close_rows.json) is the price and change. base = the last official Starta close the change is measured from.
export function LivePrice({ k, tv, base, prev, bsrc }: { bsrc?: string; k: string; tv?: TvRow | null; base?: { date: string; close: number }; prev?: { date: string; close: number } | null }) { const tvf = useTvFile(); return !isLiveCode(k) ? null : <><style>{`html[data-theme=light] body section.lp p.chp-x,html[data-theme=light] body section.lp p.chp-x *{color:gainsboro !important;opacity:1 !important}html[data-theme=light] body section.lp span[style*='a5aab2'],html[data-theme=light] body section.lp span[style*='165, 170, 178']{color:lightgray !important}`}</style>{ tv && !inSessionNow() ? <TvPriceBlock k={k}  tv={tv} base={base} at={tvf && (tvf as any).built_at_cairo} /> : <LivePriceBlock k={k} official={tv ? undefined : base} prev={prev} bsrc={bsrc} />}</>; }
// The source line under the stock header names TradingView only when this page really shows a TradingView price.
// THE SAME TWO TIMES ON THIS LINE (31 December 2026). This note still printed «متأخر حوالي N دقيقة» from our read age plus the
// source's fifteen - the shape the chip dropped an hour earlier, on the same page, under the same price. It printed 18 minutes
// over EGBE's row whose own stamp was 11:51, which is the claim the relabel exists to stop. It now carries the row's own change
// time and our read, the same words as the chip, and takes the same stu guard when the writer says the stamp did not move.
export function TvSrcNote({ k }: { k: string }) { const q0 = useLiveQ(k); const qc = useClosedQ(k); const q = inSessionNow() ? q0 : qc; const tvf = useTvFile(); const post = !inSessionNow() && hasTvRow(tvf, k); const chg = q ? ((q as any).pca || (Number((q as any).ut) > 0 ? new Date(Number((q as any).ut) * 1000).toISOString() : '')) : ''; const line = q ? stampLine(chg, q.at, !(q as any).pca && !!q.stu) : ''; return q ? <span>{post ? '· السعر والشمعة من TradingView' : '· السعر والشمعة من TradingView' + (line ? ' (' + line + ')' : '')}</span> : null; }
// No live row and no TradingView close for this stock: show the last official close with its date and say plainly why there is no newer price.
function OfficialBlock({ k, base, prev, bsrc }: { bsrc?: string; k: string; base: { date: string; close: number }; prev?: { date: string; close: number } | null }) {
  const whyRec = useCapitalReturns(k);
  const tvf = useTvFile(); const d = (x: string) => x.slice(8, 10) + '/' + x.slice(5, 7); const price = base.close; if (!(price > 0)) return null;
  const ok = !!prev && prev.close > 0; const ch = ok ? 100 * (rp(price) / rp(prev!.close) - 1) : null; const ab = ok ? +(rp(price) - rp(prev!.close)).toFixed(3) : null; const up = (ch || 0) >= 0;
  const newer = tvf && tvf.date && tvf.date > base.date ? tvf.date : null; const cont = contOf(k); const stop = !!cont && !!cont.as_of && cont.as_of === base.date;
  const pilot = PILOT_CODES.indexOf(k) >= 0 && !!cont && Array.isArray((cont as any).missing) && (cont as any).missing.length === 2 && /^\d{4}-\d{2}-\d{2}$/.test(String(base.date));
  // AN OFFICIAL CLOSE IS FINAL, SO IT CARRIES NO DELAY NUMBER (main, 30 December 2026, asked for the judgement rather than a
  // copy of COMI's sentence). «متأخر N دقيقة» describes a quote that is still moving; this number is the settled close of a
  // named session and cannot arrive late - it is the session's own figure. What a reader needs instead is which session and
  // that it is official, so the line names both. The read time is not printed here either: the only clock in this component
  // belongs to the TradingView file, and stamping an official close with another file's read time would be the same fault
  // this week has been about, a number correct about its own object printed beside a different one.
  //
  // THIS PATH IS WHERE A CARD LANDS WHEN ITS TRADINGVIEW ROW GOES AWAY, AND THAT HAPPENED ON 30 DECEMBER AT 18:07:24 CAIRO.
  // tv_close_rows.json was rebuilt with zero rows and a null date, so COMI and MASR left TvPriceBlock in one step and their
  // cards stopped naming a delay - not because anything suppressed the sentence, but because an official close has none to
  // name. A reader sees two stocks side by side, one saying how late it is and one saying nothing, with no page explaining
  // the difference; main has that on the list as one card-text addition («إقفال رسمي، مش متأخر») to raise with Youssef before
  // it lands, since card-text additions are frozen unless he has heard about them. Do not add the sentence on the way past.
  return <section className="lp" data-official-close="1" aria-label="آخر إقفال رسمي" style={{ margin: '8px 0', padding: '10px 12px', background: '#111822', border: '1px solid #1e252f', borderRadius: 12 }}>
    <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap' }} dir="ltr">
      <b style={{ fontSize: 26 }}>{price.toLocaleString('en-US', { minimumFractionDigits: price < 1 ? 3 : 2, maximumFractionDigits: price < 1 ? 3 : 2 })}</b>
      <Arrow rec={whyRec} limb="price" />
      {stop ? (pilot ? null : <span style={{ color: '#d5dce5', fontWeight: 600 }}>بياناتنا واقفة عند {d(cont.as_of)}</span>) : ch !== null && ab !== null ? <><span style={{ color: Math.abs(ch) < 0.005 ? '#a5aab2' : up ? '#25b896' : '#de575b', fontWeight: 600 }}>{Math.abs(ch) < 0.005 ? '–' : up ? '▲' : '▼'} {Math.abs(ch) < 0.005 ? '0.00' : sg(ch, 2)}%</span><span style={{ color: '#a5aab2' }}>{sg(ab, price < 1 ? 3 : 2)}</span></> : null}
    </div>
    {stop ? (pilot ? <p data-continuity="1" style={{ margin: '6px 0 0', color: '#f0c46b', fontSize: 13, fontWeight: 600 }}>آخر إقفال محفوظ في التطبيق: {price.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} جنيه يوم {arDM(String(base.date))}. إقفال {missAr((cont as any).missing)} لسه مش محفوظ عندنا.</p> : <p data-continuity="1" style={{ margin: '6px 0 0', color: '#f0c46b', fontSize: 13, fontWeight: 600 }}>السعر اللي فوق آخر إقفال محفوظ عندنا يوم {arDM(String(base.date))}. {cont.kind === 'no_source_row' ? 'جلسة ' + missList((cont as any).missing) + ' مجابتش سطر للسهم من المصدر' : cont.kind === 'fetch_disagrees' ? 'إقفال ' + missList((cont as any).missing) + ' مش محفوظ عندنا لأن لقطة المصدر اختلفت عن إقفالنا' : 'بياناتنا واقفة عند اليوم ده والسوق قفل بعده، وناقص عندنا ' + (((cont as any).missing || []).length) + ' جلسات'}، فالسعر اللي فوق مش سعر النهارده.</p>) : null}
    <p className="chp-x" style={{ margin: '4px 0 0', color: '#d5dce5', fontSize: 12.5 }}>إقفال رسمي {d(base.date)} {srcAr(bsrc) ? ' · من ' + srcAr(bsrc) : ''}{!stop && ch !== null && prev ? <> · التغيير من إقفال <span style={{ whiteSpace: 'nowrap' }}>{d(prev.date)}</span></> : null}. {newer ? 'مفيش إقفال ' + d(newer) + ' من TradingView للسهم ده.' : inSessionNow() ? 'مفيش سعر لحظي للسهم ده دلوقتي.' : ''}</p>
  </section>;
}
function TvPriceBlock({ k, tv, base, at }: { k?: string; tv: TvRow; base?: { date: string; close: number }; at?: string }) {
  const whyRec = useCapitalReturns(k || '');
  // THE DELAY WORD WITH NO NUMBER (main, 30 December 2026). This sentence was a literal «متأخر وحجمه مش نهائي»: it told a
  // reader the price was late and never how late, on the branch every stock with a TradingView row takes after the close.
  // The stamp was already here - the file's built_at_cairo, which useTvFile() returns - so the number is the source's own
  // fifteen plus how long ago we read it, the same rule the live branch has used since 23 December. When the stamp is
  // genuinely absent delayLabel says the one true thing instead of a number built from nothing.
  const readAge = ageMin(at || ''); const delayMin = readAge === null ? null : 15 + Math.round(readAge);
  const price = tv.close; const prev = tv.prev_close as number; const okBase = !!base && base.close > 0 && prev > 0 && Math.abs(prev / base.close - 1) < 0.005;
  const ch = okBase ? 100 * (rp(price) / rp(prev) - 1) : null; const ab = okBase ? +(rp(price) - rp(prev)).toFixed(3) : null; const up = (ch || 0) >= 0; const d = (x: string) => x.slice(8, 10) + '/' + x.slice(5, 7);
  return <section className="lp" data-tv-close="1" aria-label="إقفال من TradingView" style={{ margin: '8px 0', padding: '10px 12px', background: '#111822', border: '1px solid #1e252f', borderRadius: 12 }}>
    <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap' }} dir="ltr">
      <b style={{ fontSize: 26 }}>{price.toLocaleString('en-US', { minimumFractionDigits: price < 1 ? 3 : 2, maximumFractionDigits: price < 1 ? 3 : 2 })}</b>
      <Arrow rec={whyRec} limb="price" />
      {ch !== null && ab !== null ? <><span style={{ color: Math.abs(ch) < 0.005 ? '#a5aab2' : up ? '#25b896' : '#de575b', fontWeight: 600 }}>{Math.abs(ch) < 0.005 ? '–' : up ? '▲' : '▼'} {Math.abs(ch) < 0.005 ? '0.00' : sg(ch, 2)}%</span><span style={{ color: '#a5aab2' }}>{sg(ab, price < 1 ? 3 : 2)}</span></> : null}
    </div>
    <p className="chp-x" style={{ margin: '4px 0 0', color: '#d5dce5', fontSize: 12.5 }}>آخر إقفال {d(tv.session_date)} من TradingView، {delayLabel(delayMin)}{at ? <> · قراءة <bdi dir="ltr">{hm(at)}</bdi></> : null} · وحجمه مش نهائي{ch !== null && base ? <> · التغيير من إقفال <span style={{ whiteSpace: 'nowrap' }}>{d(base.date)}</span></> : ' · مفيش إقفال سابق نحسب منه التغيير'}</p>
  </section>;
}
// THE DELAY A READER ACTUALLY FACES, and what to say when we cannot compute it (main, 26 December 2026). The source's own
// fifteen plus how long ago we read it; when the read time cannot be read, the total is unknown, and the sentence says the one
// thing we do know - the source is at least fifteen minutes behind - instead of printing a number derived from nothing.
// THE TIME IS NAMED BY WHAT IT MEASURES (main, 31 December 2026, the user's «موافق»). «متأخر حوالي N دقيقة» added the source's own
// fifteen minutes to our read age and printed the total as if the price had a clock we could see. The replacement names two real
// things and no total: the row's own update stamp - when the source last changed this price - and our file read, the one time we
// are certain of. Where the stamp did not move while the price did, it comes off for that row alone and only the read remains.
export const stampLine = (utIso: string, atIso: string, untrusted?: boolean): string => {
  const read = hm(atIso); if (!read) return '';
  const chg = untrusted ? '' : hm(utIso);
  return chg ? 'آخر تغيير في السعر ' + chg + ' · آخر قراءة ' + read : 'آخر قراءة ' + read;
};
export const stampTitle = (utIso: string, atIso: string, untrusted?: boolean): string => {
  const read = hm(atIso); if (!read) return 'مفيش وقت قراءة معروف';
  const chg = untrusted ? '' : hm(utIso);
  return chg ? 'آخر تغيير في السعر الساعة ' + chg + ' حسب ختم المصدر، وآخر قراءة عندنا الساعة ' + read + '. المصدر نفسه متأخر 15 دقيقة.'
    : 'السعر اتغير والمصدر ما حركش ختمه، فختمه مش وقت آخر تغيير في السهم ده. آخر قراءة عندنا الساعة ' + read + '.';
};
export const delayLabel = (delayMin: number | null): string => delayMin === null ? 'متأخر 15 دقيقة على الأقل' : 'متأخر حوالي ' + delayMin + ' دقيقة';
// ONE HELPER, EVERY SURFACE THAT PRINTS AN AGE (main, 30 December 2026). Six places printed «متأخر 15 دقيقة» as a literal:
// that is the SOURCE's claim about its own feed, and printed beside a read stamp it reads as the age of the price. The
// honest age is fifteen plus how old the read is, which is what this returns; when the read stamp cannot be read it says
// the one true thing instead of inventing a number.
export const delayFor = (at?: string | null): string => { const a = ageMin(String(at || '')); return delayLabel(a === null ? null : 15 + Math.round(a)); };
// NO THRESHOLD IN THE LIVE PATH (main, 31 December 2026, after the card understated two rows by twenty minutes). The 45 that
// stood here decided when the chip should stop dating a price by OUR read and start dating it by the row's own stamp. It made
// the error it was meant to prevent: ORHD's row was 38.3 minutes old and the card said about 18, TMGH's 36.9 and it said 19,
// because a gap under the threshold fell back to the read time. A delay shorter than the row's true age is the one direction
// this whole envelope exists to prevent, so during a session the delay comes from the row's ut with no fallback - and a row
// stamped at a previous close is not a delay at all but a close, which the closed branch says in its own words rather than
// through an age comparison. Do not reintroduce a number here: a tuned constant is the same defect with a better alibi.
export const delayTitle = (readAge: number | null, delayMin: number | null): string => delayMin === null || readAge === null
  ? 'المصدر نفسه متأخر 15 دقيقة، ووقت القراءة مش متاح'
  : 'المصدر نفسه متأخر 15 دقيقة، وقريناه من ' + Math.round(readAge) + ' دقيقة، فالمجموع حوالي ' + delayMin + ' دقيقة';
export function DelayNote({ src, at }: { src: string; at: string }) {
  if (src !== 'TradingView') return null;
  const readAge = ageMin(at); const delayMin = readAge === null ? null : 15 + Math.round(readAge);
  return <span data-delay="1" title={delayTitle(readAge, delayMin)}>{delayLabel(delayMin)}</span>;
}
// NO PRICE IS A STATE A READER HAS TO BE ABLE TO SEE (main, 26 December 2026). This path returned null, so a holding with no
// usable price vanished from the page and a reader could not tell "no price today" from "we do not cover this". One sentence
// where the number would be, and the reason in the small print from a fixed set - never a number derived from a missing input.
export function noQuoteReason(f: ReturnType<typeof useStarta>, file: ReturnType<typeof useLivePrices>, k: string): string {
  if (!inSessionNow()) return 'السوق قافل ومفيش لقطة لآخر جلسة عندنا.';
  // A FILE WE CANNOT DATE IS NOT A FILE WITH NO PRICES (main, 26 December 2026): say which it is, and since when.
  if (file && ageMin(file.fetched_at_utc) === null) {
    const _lg = String(lastGoodStamp() || '');
    return 'مقدرناش نقرا وقت قراءة الأسعار الحية، فمفيش سعر لحظي على الصفحة دي' + (_lg ? '، وآخر قراءة نعرفها كانت ' + _lg.slice(11, 16) + ' يوم ' + _lg.slice(8, 10) + '/' + _lg.slice(5, 7) : '، ومفيش عندنا قراءة سابقة نعرف وقتها') + '.';
  }
  if (file && file.held_back && file.held_back[k]) return 'المصدر حاجب السهم ده، فمفيش سعر معلن.';
  const row: any = f && (f as any).rows ? (f as any).rows[k] : null;
  if (!row) return 'مفيش صف سعر للسهم ده في ملف الأسعار.';
  if (!(row.price > 0) || row.stale) return 'السعر اللي وصلنا مش صالح للعرض.';
  return 'السعر اللي وصلنا مش متطابق مع إقفالنا، فمش بنعرضه.';
}
export function NoPriceBlock({ k }: { k: string }) {
  const why = noQuoteReason(useStarta(), useLivePrices(), k);
  return <section className="lp" data-no-price="1" aria-label="مفيش سعر متاح" style={{ margin: '8px 0', padding: '10px 12px', background: '#111822', border: '1px solid #1e252f', borderRadius: 12 }}>
    <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap' }} dir="rtl"><b style={{ fontSize: 18, color: '#d5dce5' }}>مفيش سعر متاح</b></div>
    <p className="chp-x" style={{ margin: '4px 0 0', color: '#a5aab2', fontSize: 12.5 }}>{why}</p>
  </section>;
}
function LivePriceBlock({ k, official, prev, bsrc }: { bsrc?: string; k: string; official?: { date: string; close: number }; prev?: { date: string; close: number } | null }) {
  const q0 = useLiveQ(k); const qc = useClosedQ(k); const q = inSessionNow() ? q0 : qc; if (!q) return official ? <OfficialBlock k={k} base={official} prev={prev} bsrc={bsrc} /> : <NoPriceBlock k={k} />; const { price, ch, ab, src, at, hold, stale, over, np, lt, mp } = q;
  if (stale) return <section className="lp" style={{ margin: '8px 0', padding: '10px 12px', background: '#111822', border: '1px solid #1e252f', borderRadius: 12 }}><p className="chp-x" style={{ margin: 0, color: '#d5dce5' }}>اللقطة قديمة. السعر تحت هو آخر إقفال.</p></section>;
  if (over) return <section className="lp" style={{ margin: '8px 0', padding: '10px 12px', background: '#111822', border: '1px solid #1e252f', borderRadius: 12 }}><p className="chp-x" style={{ margin: 0, color: '#d5dce5' }}>السعر لسه مش متأكد منه. حركة السهم النهارده عن إقفال {liveDate} أكبر من حد التداول، فمش بنعرض نسبة التغير ومش بنحسبها في المحفظة.</p></section>;
  const up = (ch || 0) >= 0;
  // THE DELAY A READER ACTUALLY FACES (main, 23 December 2026): the source's own fifteen plus however long ago we read it. The old label said
  // «متأخر 15 دقيقة» over a file written ten minutes earlier, so the number on the page was 25 minutes old under a label claiming 15. The total
  // is recomputed from the read every render, so it moves by about ten minutes with the writer's cycle; that oscillation is the truth of it and
  // the title spells it out rather than hiding it. The source's own claim stays in the small print, where a fact about the source belongs.
  const readAge = src === 'TradingView' ? ageMin(at) : null;
  // THE PRICE'S OWN TIME, ALWAYS, IN A SESSION (main, 31 December 2026). The row's ut is when the source last updated this
  // price; the file's fetched_at is when we read it. Dating a live quote by our read understates its age by however long the
  // row has stood still, so the chip dates it by the row - and says WHICH time it is, because a time whose object a reader
  // cannot name is no better than the wrong time. «سعر آخر تحديث» against «قراءة»: two different objects, never the same shape.
  // A HOOK IS NEVER CALLED BELOW AN EARLY RETURN (31 December 2026). The first version of this block called useLivePrices()
  // here to reach the row's ut, which is below the `if (!q) return` at the top of this component: the render that has a
  // quote ran one hook more than the render that had none, and React throws "Rendered more hooks than during the previous
  // render" when the count changes - a blank app, not a wrong sentence. The row's own stamp travels on the quote instead,
  // set by quoteFor where the row is already in hand, so this component calls no hook it did not always call.
  const utIso = Number((q as any).ut) > 0 ? new Date(Number((q as any).ut) * 1000).toISOString() : '';
  const utAge = utIso ? ageMin(utIso) : null;
  const useUt = src === 'TradingView' && utAge !== null; // in a live session the row's own stamp is the age, always
  const shownAt = useUt ? utIso : at;
  const effAge = useUt ? utAge : readAge;
  const delayMin = effAge === null ? null : 15 + Math.round(effAge);
  // BOTH PATHS COMPUTE THE DELAY (main, 28 December 2026). The 23 December rule landed on the live branch only: this tail
  // still printed the source's own «متأخر 15 دقيقة» as a literal, so a snapshot read at 16:28 Cairo under a 14:29 quote
  // claimed 15 minutes when the truth was about 67 - on the line he reads to decide whether a price is current. A rule
  // applied per branch rather than per surface leaves the surface as right as its least-updated branch.
  return <section className="lp" aria-label={'السعر' + (stampLine(utIso, at, q.stu) ? ' · ' + stampLine(utIso, at, q.stu) : '')} style={{ margin: '8px 0', padding: '10px 12px', background: '#111822', border: '1px solid #1e252f', borderRadius: 12 }}>
    <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap' }} dir="ltr">
      {/* THE PRICE WAS MISSING FROM THIS BRANCH (31 December 2026). Every sibling branch draws the number first and the
          change after it; this tail drew the change only, so a detail page's live chip read «– 0.00% 0.00» with no price
          anywhere in it - and on NEDA, whose row is 2.36 against a prev of 2.36, the change is 0.00, so the chip looked
          like a zero price. A reader on any detail page was shown a percentage and a difference with nothing they were a
          percentage OF. Same formatting as the TradingView-close branch above, so one price looks the same on both. */}
      <b style={{ fontSize: 26 }}>{price.toLocaleString('en-US', { minimumFractionDigits: price < 1 ? 3 : 2, maximumFractionDigits: price < 1 ? 3 : 2 })}</b>
      {ch !== null && ab !== null ? <><span style={{ color: Math.abs(ch) < 0.005 ? '#a5aab2' : up ? '#25b896' : '#de575b', fontWeight: 600 }}>{Math.abs(ch) < 0.005 ? '–' : up ? '▲' : '▼'} {Math.abs(ch) < 0.005 ? '0.00' : sg(ch, 2)}%</span><span style={{ color: '#a5aab2' }}>{sg(ab, price < 1 ? 3 : 2)}</span></> : null}
    </div>
    <p className="chp-x" style={{ margin: '4px 0 0', color: '#d5dce5', fontSize: 12.5 }}>{lt ? 'آخر سعر تداول (مش بالضرورة النهارده)' : q.snap && q.preClose ? 'لقطة ' + snapDm(q.at) : src === 'TradingView' && tvFinalDm(q.at) ? 'إقفال ' + tvFinalDm(q.at) + ' · من TradingView' : q.snap ? 'إقفال ' + snapDm(q.at) : src === 'TradingView' ? <span data-delay="1" data-price-time={useUt ? '1' : '0'} title={stampTitle(utIso, at, q.stu)}>{stampLine(utIso, at, q.stu)}</span> : 'لقطة'}{lt || (src === 'TradingView' && tvFinalDm(q.at)) ? null : <>{q.nt ? <> · سعر من جلسة النهاردة، من غير وقت معلن</> : null}</>}{src === 'TradingView' && tvFinalDm(q.at) ? null : <> · {src}{''}</>}{ch === null ? (mp ? ' · السعر ده ممكن يكون إقفال الجلسة السابقة، فمفيش نسبة تغيير' : np ? ' · إقفال آخر جلسة في لقطة المصدر مختلف عن إقفالنا، فمش بنعرض نسبة التغير' : hold ? ' · التغيير هيظهر بعد مراجعة إقفال السهم' : ' · مفيش إقفال سابق نحسب منه التغيير') : <> · {q.tvb ? 'التغيير عن إقفال TradingView' : 'التغيير من إقفال'} <span style={{ whiteSpace: 'nowrap' }}>{q.bd ? q.bd.slice(8, 10) + '/' + q.bd.slice(5, 7) : liveDate}</span></>}</p>
  </section>;
}
