import { useEffect, useState } from 'react';
import { applyMultipleFor } from './multiples';
const wd = (x: any): any => typeof x === 'string' ? x.replace(/[\u0660-\u0669]/g, (c: string) => String(c.charCodeAt(0) - 0x660)).replace(/(\s*،)?\s*آخر تحديث \d{1,2}:\d{2} (?:صباحًا|مساءً)(،)?\s*/g, ' ').replace(/\( +/g, '(').replace(/ +\)/g, ')') : Array.isArray(x) ? x.map(wd) : x && typeof x === 'object' ? Object.fromEntries(Object.entries(x).map(([k, y]) => [k, wd(y)])) : x;
const pages: Record<string, any> = {};
const asked: Record<string, boolean> = {};
const done: Record<string, boolean> = {};
let ready: string[] = [];
let readyNames: Record<string, string> = {};
let idxDone = false;
const subs = new Set<() => void>();
const bump = () => subs.forEach(f => f());
const bust = () => Math.floor(Date.now() / 300000);
// Any case in the URL opens the capital-code page: #/s/comi and #/s/COMI are the same stock.
export const routeCode = (c: any): string => String(c == null ? '' : c).trim().toUpperCase();
// The named routes are not stock codes. #/home parsed as code "HOME", and boot asked for store/HOME.json,
// a file nothing has ever written: a 404 on every visit to the home screen. A named route now reads as no code.
const ROUTE_NAMES = new Set(['home', 'portfolio', 'more', 'gold', 'others', 'all', 'signals', 'spark', 'fair', 'egx30', 'egx70', 'stocks']);
export const hashCode = (): string => { const m = /^#\/(?:s\/)?([A-Za-z0-9]+)/.exec(location.hash); if (!m) return ''; const c = m[1].toUpperCase(); return ROUTE_NAMES.has(c.toLowerCase()) ? '' : c; };
export const preview = () => /[?&]new(=|&|$)/.test(location.hash);
export const READY = () => ready;
export const PVN = () => preview() || ready.includes(hashCode());
export const loadIndex = () => {
  if (asked['#idx']) return; asked['#idx'] = true;
  fetch('studies_rest/studies_rest/pages/index.json?t=' + bust(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).then(x => { if (x && Array.isArray(x.ready)) ready = x.ready.map((c: string) => String(c).toUpperCase()); }).catch(() => {})
    .then(() => fetch('studies_rest/studies_rest/ready_names.json?t=' + bust(), { cache: 'no-store' })).then(r => (r && r.ok ? r.json() : null)).then(nm => { if (nm && typeof nm === 'object') { const m: Record<string, string> = {}; Object.keys(nm).forEach(k => { const v = (nm as any)[k]; if (typeof v === 'string' && v.trim()) m[String(k).toUpperCase()] = v; }); readyNames = m; } }).catch(() => {})
    .then(() => { idxDone = true; bump(); });
};
export const loadPage = (code: string): Promise<any> => {
  if (!code) return Promise.resolve(null);
  if (asked[code]) return Promise.resolve(pages[code] || null); asked[code] = true;
  return fetch('studies_rest/studies_rest/pages/' + code + '.json?t=' + bust(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null))  .then(p => { if (p && p.stocks && p.stocks[code]) { const pg = wd({ ...p.stocks[code], footer: p.footer_ar, footer_ar: p.footer_ar, top_warning_ar: p.stocks[code].top_warning_ar || p.top_warning_ar }); return applyMultipleFor(code, pg).then(x => { const rn = readyNames[code]; if (rn && typeof x.title_ar_short === 'string' && x.title_ar_short && rn !== x.title_ar_short && rn.indexOf(x.title_ar_short) === 0) x = { ...x, title_ar_short: rn }; pages[code] = x; }); } }).catch(() => {}).then(() => { done[code] = true; bump(); return pages[code] || null; });
};
export const pageOf = (code: string) => pages[code] || null;
// A NAME THAT SAYS WHAT IT DECIDES (main, 28 December 2026). This function was called NEW and returned "this code has a
// loaded page and is in the ready list" - so every ready code was NEW, every caller that asked "is this new?" got "is
// this published?", and useFairNew turned that into the flag that suppresses the study card on every stock page. The
// predicate keeps its behaviour under the name that describes it, and NEW becomes the small question its name asks.
export const PAGED = (code: string): boolean => !!pages[code] && (preview() || ready.includes(code));
export const NEW = (code: string): boolean => preview() && PAGED(code);
// A PAGE THAT WILL ARRIVE IS NOT A PAGE THAT DOES NOT EXIST (main, 2 January 2027). While a ready code's page JSON was
// still loading, PAGED was false and the stock page rendered the fallback surface - «← باقي الأسهم», a name and a price,
// no tabs - which looks exactly like a finished page with nothing in it. A reader who opens the app in the seconds after a
// build sees that and concludes the stock is broken. This says the page is on its way, so the surface cannot be mistaken
// for the answer.
export const PAGE_PENDING = (code: string): boolean => {
  const c = String(code || '').toUpperCase();
  return !!c && (preview() || ready.includes(c)) && !pages[c] && !done[c];
};
export const loadPilotM = (code: string): Promise<any> => loadPage(code);
const want = (code: string) => idxDone && !!code && (preview() || ready.includes(code)) && !asked[code];
export function usePage(code: string) {
  const [, f] = useState(0);
  useEffect(() => { const s = () => { if (want(code)) loadPage(code); f(x => x + 1); }; subs.add(s); loadIndex(); s(); return () => { subs.delete(s); }; }, [code]);
  return pages[code] || null;
}
export function usePageGate(code: string): boolean {
  const [, f] = useState(0);
  const [late, setLate] = useState(false);
  useEffect(() => { const s = () => { if (want(code)) loadPage(code); f(x => x + 1); }; subs.add(s); loadIndex(); s(); const t = setTimeout(() => setLate(true), 3000); return () => { subs.delete(s); clearTimeout(t); }; }, [code]);
  if (late || !code) return true;
  if (!idxDone) return false;
  return !(preview() || ready.includes(code)) || !!done[code];
}
