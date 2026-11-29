// egx30_level.json (repo root, raw URL like live_prices.json): {source, note, fetched_at_utc, session_date, indices:{EGX30|EGX70EWI|EGX100EWI:{level, chg, open, high, low, ut, date, mode, src}}}. chg is percent. TradingView, delayed 15 min.
// Adapter: returns the same {quote:{value, changePercent, change, timestamp}, delaySeconds} shape the index cards already read, so they need no other change.
// The file has no point change, so `change` is left out (the cards show the percent only). A stamp older than 20 minutes is not live and is rejected.
export const EGX30_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/egx30_level.json';
export const EGX30_STALE_MIN = 20;
let c: { at: number; p: Promise<any> } | null = null;
export const fetchEgx30Q = (): Promise<any> => {
  if (c && Date.now() - c.at < 20000) return c.p;
  const p = fetch(EGX30_URL + '?t=' + Math.floor(Date.now() / 20000), { cache: 'no-store' }).then(r => (r.ok ? r.json() : Promise.reject())).then((j: any) => {
    const k = j && j.indices && j.indices.EGX30;
    if (!k || !(k.level > 0) || !Number.isFinite(k.chg)) return Promise.reject();
    const ut = Number(k.ut); const ms = Number.isFinite(ut) && ut > 1e9 ? (ut > 1e12 ? ut : ut * 1000) : Date.parse(String(j.fetched_at_utc || ''));
    if (!Number.isFinite(ms) || (Date.now() - ms) / 60000 > EGX30_STALE_MIN) return Promise.reject();
    return { quote: { value: k.level, changePercent: k.chg, timestamp: new Date(ms).toISOString() }, delaySeconds: 900 };
  });
  c = { at: Date.now(), p }; p.catch(() => { if (c && c.p === p) c = null; });
  return p;
};
