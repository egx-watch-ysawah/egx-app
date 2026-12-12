import React, { useEffect, useState } from 'react';
import { useNotTraded, arD } from './StockStatus';
import { useLivePrices } from '../livepx';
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
  // The price's own time: the oldest quote in the file, not the writer's stamp. The stamp says when the file was read, which is a build fact.
  const ownIso = (() => { const pr = (lf && lf.prices) || {}; const a = Object.keys(pr).map(k => Number((pr as any)[k] && (pr as any)[k].ut)).filter(u => Number.isFinite(u) && u > 0); return a.length ? new Date(Math.min.apply(null, a) * 1000).toISOString() : ''; })();
  const asOfD = (() => { const iso = ownIso || (lf && lf.fetched_at_utc ? lf.fetched_at_utc : ''); if (!iso) return ''; try { const t = new Date(iso); if (!Number.isFinite(t.getTime())) return ''; return t.toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }) + ' ' + t.toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }); } catch { return ''; } })();
  return <p className="eg-note" style={{ margin: '4px 0 8px' }}>{n > 0 ? <>من الـ{nf(u.total)}، {n === 1 ? 'سهم واحد' : n === 2 ? 'سهمين' : <>{nf(n)} سهم</>} من غير أي تداول مسجل. </> : null}{asOfD ? <>آخر تحديث للأسعار: <bdi dir="ltr">{asOfD}</bdi>.</> : null}</p>;
}
