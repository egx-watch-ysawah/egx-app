// Step 2b part 3: the lists, the home panel, the signals tab and the ticker read one index. It is idx/index.json (names, list membership, flags) with every row's price, day change,
// volume, value, date, votes, 5-day change and ATR taken from store/index.json (built from the same store files and the same engine as the stock page). idx/index.json stays the fallback.
// Rows only the store has (the others list) are not added: that list keeps reading live_prices. live_prices, prelim and the live overlay are not touched.
import { STORE_FIRST } from './storestock';
import { fetchT } from './net';
const fin = (v: any) => typeof v === 'number' && Number.isFinite(v);
const ymd = (v: any) => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v);
export function overlayStoreIndex(old: any, si: any): any {
  if (!old || !Array.isArray(old.rows) || !si || typeof si !== 'object' || !si.rows || typeof si.rows !== 'object' || Array.isArray(si.rows)) return old;
  let n = 0;
  const rows = old.rows.map((r: any) => {
    const s = si.rows[r.code]; if (!s || !['normal', 'short', 'flagged'].includes(s.status) || !fin(s.close) || !ymd(s.date) || !fin(s.chg)) return r;
    const ind = s.indicators && typeof s.indicators === 'object' ? s.indicators : null; n++;
    return { ...r, price: s.close, close: s.close, chg: s.chg, vol: fin(s.vol) ? s.vol : r.vol, val: fin(s.val) ? s.val : r.val, date: s.date, votes: ind && ind.votes ? ind.votes : undefined, chg5: ind && fin(ind.chg5) ? ind.chg5 : (ind ? r.chg5 : undefined), atr_pct: ind && fin(ind.atr_pct) ? ind.atr_pct : (ind ? r.atr_pct : undefined), late: ymd(r.date) && r.date !== s.date, fromStore: true };
  });
  return n ? { ...old, rows, storeIndexAsOf: si.as_of_max, storeRows: n } : old;
}
let siP: Promise<any | null> | null = null; // callers that overlap in time share one fetch
// ONE MINUTE, ONE FETCH (main, 26 December 2026). The in-flight share above only helped callers that overlapped in time;
// once the promise settled it was dropped, so a second component mounting a moment later - or a route change within the
// same minute - downloaded store/index.json again, and 11 files call this. The URL already carries a minute bucket, so the
// file cannot change inside a minute: keep the settled promise for that bucket and drop it at the next one. Live data
// stays no-store; what is cached is the minute's answer, not the data.
let siMinute = -1;
export function loadStoreIndex(): Promise<any | null> {
  if (!STORE_FIRST) return Promise.resolve(null);
  const m = Math.floor(Date.now() / 60000);
  if (siP && siMinute === m) return siP;
  const p = loadStoreIndex0(); siP = p; siMinute = m; return p;
}
async function loadStoreIndex0(): Promise<any | null> {
  try { const r = await fetchT('store/index.json?t=' + Math.floor(Date.now() / 60000)); if (!r.ok) return null; const j = await r.json(); return j && (j.schema === 1 || j.schema === 2 || j.schema === 3) && j.rows && typeof j.rows === 'object' ? j : null; } catch (e) { return null; }
}

// The spark of every list row: idx/spark.json with each code's line replaced by the store index spark (the last 30 closes of the same store bars as the price), so the line ends on the row's price.
export function overlaySpark(old: any, si: any): any {
  const o = old && typeof old === 'object' ? old : {}; if (!si || !si.rows || typeof si.rows !== 'object') return o;
  const out: any = { ...o };
  Object.keys(si.rows).forEach(k => { const s = si.rows[k] && si.rows[k].spark; if (s && ymd(s.d) && Array.isArray(s.c) && s.c.length >= 2 && s.c.every(fin)) out[k] = { d: s.d, c: s.c }; });
  return out;
}

// Day-change reference for the live snapshot, one per store code. When the store's last bar is today (or later) the reference is the bar before it (prev_close, prev_date from the index);
// otherwise it is the last bar itself. A row without a valid pair gives nothing (no change shown), never a guess.
export function refFromStoreIndex(si: any, today: string): Record<string, [number, string]> {
  const out: Record<string, [number, string]> = {};
  if (!si || !si.rows || typeof si.rows !== 'object') return out;
  Object.keys(si.rows).forEach(k => {
    const s = si.rows[k]; if (!s || !['normal', 'short', 'flagged'].includes(s.status) || !fin(s.close) || !(s.close > 0) || !ymd(s.date)) return;
    if (s.date >= today) { if (fin(s.prev_close) && s.prev_close > 0 && ymd(s.prev_date) && s.prev_date < s.date) out[k] = [s.prev_close, s.prev_date]; } else out[k] = [s.close, s.date];
  });
  return out;
}
