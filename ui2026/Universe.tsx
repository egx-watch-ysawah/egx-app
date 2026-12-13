import React, { useEffect, useState } from 'react';
import { useNotTraded, arD } from './StockStatus';
import { useLivePrices, FILE_STALE_MIN } from '../livepx';
import { inSessionNow } from '../feed';
import { isRemoved } from '../removedCodes';
import { TMO_MS, fetchT } from '../net';

// One source of truth for who is listed and how many: universe.json. The live feed only adds prices, never membership.
export type Uni = { ok: boolean; total: number; n30: number; n70: number; nO: number; asOf: string; s30: Set<string>; s70: Set<string>; sO: Set<string>; canon: (c: string) => string; hidden: Set<string> } | null;
let P: Promise<Uni> | null = null;
const strs = (a: any): string[] | null => (Array.isArray(a) && a.every(x => typeof x === 'string' && x) ? a.map(x => x.toUpperCase()) : null);
export const buildUni = (j: any): Uni => {
  if (!j || typeof j !== 'object') return null;
  const al: Record<string, string> = {}; if (j.aliases && typeof j.aliases === 'object') for (const k of Object.keys(j.aliases)) al[k.toUpperCase()] = String(j.aliases[k]).toUpperCase();
  const canon = (c: string) => { const u = String(c || '').toUpperCase(); return al[u] || u; };
  const hidden = new Set<string>((strs(j.hidden) || []).map(canon));
  const a = strs(j.egx30), b = strs(j.egx70), o = strs(j.others);
  if (!a || !b || !o) return null;
  // a removed code never renders as a row, even when universe.json still lists it: rows and the count come from the filtered lists
  const f30 = a.map(canon).filter(c => !isRemoved(c)), f70 = b.map(canon).filter(c => !isRemoved(c)), fO = o.map(canon).filter(c => !isRemoved(c));
  const dropped = (a.length - f30.length) + (b.length - f70.length) + (o.length - fO.length);
  const s30 = new Set(f30), s70 = new Set(f70), sO = new Set(fO);
  const all = new Set<string>([...s30, ...s70, ...sO]);
  const sum = s30.size + s70.size + sO.size;
  const clean = s30.size === f30.length && s70.size === f70.length && sO.size === fO.length && all.size === sum && ![...all].some(c => hidden.has(c));
  // the file's total may still count codes this app has removed; that exact difference is accepted, any other mismatch shows no number
  const ok = clean && Number.isInteger(j.total) && (j.total === sum || j.total === sum + dropped);
  return { ok, total: sum, n30: s30.size, n70: s70.size, nO: sO.size, asOf: typeof j.as_of === 'string' ? j.as_of : '', s30, s70, sO, canon, hidden };
};
// A universe that never answers must not hold a stock page on its loading line forever: one request, one hard
// deadline, and a slow flag that lets the page tell the reader it is still waiting instead of saying nothing.
let uniSlow = false; const uniSubs = new Set<() => void>();
const markSlow = (v: boolean) => { if (uniSlow !== v) { uniSlow = v; uniSubs.forEach(f => f()); } };
export function useUniSlow(): boolean {
  const [, t] = useState(0);
  useEffect(() => { const f = () => t(x => x + 1); uniSubs.add(f); return () => { uniSubs.delete(f); }; }, []);
  return uniSlow;
}
export const getUni = (): Promise<Uni> => P || (P = (() => {
  const slow: any = setTimeout(() => markSlow(true), Math.round(TMO_MS / 2));
  return fetchT('universe.json?t=' + Date.now()).then(r => (r.ok ? r.json() : null)).catch(() => null).then(b => { clearTimeout(slow); markSlow(false); return buildUni(b); });
})());
// A code is listed only when universe.json has it (after alias and removal rules). Used by the stock route: anything else shows the one not-found page.
export const notListed = (u: Uni | undefined, code: string): boolean => !!u && (isRemoved(code) || !(u.s30.has(u.canon(code)) || u.s70.has(u.canon(code)) || u.sO.has(u.canon(code))));
// undefined while loading, null when missing or malformed, otherwise the checked universe (u.ok false = counts do not add up, show no number).
export function useUni(): Uni | undefined {
  const [u, setU] = useState<Uni | undefined>(undefined);
  useEffect(() => { let on = true; getUni().then(x => on && setU(x)); return () => { on = false; }; }, []);
  return u;
}
const nf = (n: number) => <bdi dir="ltr">{n}</bdi>;
// Sub-line that adds up to the total.
export function UniSub({ u }: { u: Uni | undefined }) {
  const nt = useNotTraded();
  const lf = useLivePrices();
  if (!u || !u.ok) return null;
  const n = nt ? new Set(nt.map(u.canon).filter(c => u.s30.has(c) || u.s70.has(c) || u.sO.has(c))).size : 0;
  // The age of the copy this page holds, which is two facts and not one: the file's own read stamp (when this copy was taken)
  // and the newest quote inside it (the freshest price a reader can see). The OLDEST quote in the file is not this copy's age:
  // a single stock that has not traded since the open dragged the label back ten minutes while the feed itself was current
  // (13 Dec 2026: the label read 09:24 at 11:32 and 11:47 while the file was read at 11:31 and 11:41). So the label prints the
  // newest quote, and past FILE_STALE_MIN it says in words that the copy is old and offers a reload instead of a quiet date.
  const fmtCairo = (ms: number) => { if (!Number.isFinite(ms) || ms <= 0) return ''; const t = new Date(ms); if (!Number.isFinite(t.getTime())) return ''; try { return t.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) + ' ' + t.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); } catch { return ''; } };
  const newestMs = (() => { const pr = (lf && lf.prices) || {}; const a = Object.keys(pr).map(k => Number((pr as any)[k] && (pr as any)[k].ut)).filter(x => Number.isFinite(x) && x > 0); return a.length ? Math.max.apply(null, a) * 1000 : 0; })();
  const stampMs = (() => { const t = lf && lf.fetched_at_utc ? Date.parse(lf.fetched_at_utc) : NaN; return Number.isFinite(t) ? t : 0; })();
  // Two clocks, two names. «آخر تحديث للأسعار» is when this copy was read (the file's own fetched_at_utc), because that is
  // the age the stale sentence computes; the freshest price inside it is a different fact and gets its own clause. The first
  // version of this fix printed the newest quote under that label beside an age taken from the read stamp, so the two numbers
  // disagreed by twelve minutes on a live page (13 Dec 2026). One label, one clock.
  const stampD = fmtCairo(stampMs);
  const quoteD = fmtCairo(newestMs);
  const asOfD = stampD || quoteD;
  const ageMin = stampMs ? Math.floor((Date.now() - stampMs) / 60000) : 0;
  const oldCopy = stampMs > 0 && ageMin > FILE_STALE_MIN;
  // Inside the data window an old copy means the prices may have moved, and a reload can fix it, so the line says both.
  // Outside it nothing new will arrive until the next session opens, so the line states the age and offers no button it
  // cannot honour: a reload that changes nothing is its own kind of wrong label.
  const btnStyle = { background: 'none', border: 0, padding: 0, font: 'inherit', color: 'inherit', textDecoration: 'underline', cursor: 'pointer' } as React.CSSProperties;
  return <p className="eg-note" style={{ margin: '4px 0 8px' }}>{n > 0 ? <>من الـ{nf(u.total)}، {n === 1 ? 'سهم واحد' : n === 2 ? 'سهمين' : <>{nf(n)} سهم</>} من غير أي تداول مسجل. </> : null}{asOfD ? <>آخر تحديث للأسعار: <bdi dir="ltr">{asOfD}</bdi>{quoteD && stampD && quoteD !== stampD ? <> وأحدث سعر في الملف: <bdi dir="ltr">{quoteD}</bdi></> : null}. </> : null}{oldCopy ? (inSessionNow() ? <>النسخة اللي عندك من الملف قديمة: آخر قراءة ليها كانت قبل {nf(ageMin)} دقيقة، فممكن تكون الأسعار اتغيرت. <button type="button" onClick={() => location.reload()} style={btnStyle}>اضغط لتحديث الصفحة</button>.</> : <>آخر قراءة للملف كانت قبل {nf(ageMin)} دقيقة، ومفيش جلسة شغالة دلوقتي.</>) : null}</p>;
}
