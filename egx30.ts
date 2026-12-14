// egx30_level.json (repo root, raw URL like live_prices.json): {source, note, fetched_at_utc, session_date, indices:{EGX30|EGX70EWI|EGX100EWI:{level, chg, open, high, low, ut, date, mode, src}}}. chg is percent. TradingView, delayed 15 min.
// Adapter: returns the same {quote:{value, changePercent, change, timestamp}, delaySeconds} shape the index cards already read, so they need no other change.
// The file has no point change, so `change` is left out (the cards show the percent only). A stamp older than 20 minutes is not live and is rejected.
export const EGX30_URL = 'https://raw.githubusercontent.com/egx-watch-ysawah/egx-app/main/egx30_level.json';
export const EGX30_STALE_MIN = 20;
// One 20 s file read shared by every index key (same pattern as the old single-key cache), so the EGX 30 card, the EGX 70 card and any fallback never fetch the file twice in a window.
let fileC: { at: number; p: Promise<any> } | null = null;
const fetchLevelFile = (): Promise<any> => {
  if (fileC && Date.now() - fileC.at < 20000) return fileC.p;
  // Three attempts, same rule as live_prices.json in feed.ts: the first is cache-busted, the retries drop the parameter so a
  // copy the CDN already holds can answer. On 14 Dec 2026 the index card sat on a spinner after one failed read.
  const urls = [EGX30_URL + '?t=' + Math.floor(Date.now() / 20000), EGX30_URL, EGX30_URL];
  const p = (async () => {
    let lastErr: any = null;
    for (let i = 0; i < urls.length; i++) {
      try {
        const r = await fetch(urls[i], { cache: 'no-store' });
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return await r.json();
      } catch (e) {
        lastErr = e;
        if (i < urls.length - 1) await new Promise(ok => setTimeout(ok, 400 * (i + 1)));
      }
    }
    throw lastErr || new Error('egx30_level.json unreadable');
  })();
  fileC = { at: Date.now(), p }; p.catch(() => { if (fileC && fileC.p === p) fileC = null; });
  return p;
};
export const fetchLevelQ = (key: 'EGX30' | 'EGX70EWI'): Promise<any> => fetchLevelFile().then((j: any) => {
  const k = j && j.indices && j.indices[key];
  if (!k || !(k.level > 0) || !Number.isFinite(k.chg)) return Promise.reject();
  // Freshness follows the scanner's own tick when it is present: a level that has not moved since the close is still today's
  // tick if the scanner says so, and a level whose tick is yesterday is stale whatever the level-change time says (QA 7 Dec 2026).
  const tick = Number(k.scanner_update_time); const ut = Number(k.ut);
  const ms = Number.isFinite(tick) && tick > 1e9 ? tick * 1000 : (Number.isFinite(ut) && ut > 1e9 ? (ut > 1e12 ? ut : ut * 1000) : Date.parse(String(j.fetched_at_utc || '')));
  if (!Number.isFinite(ms) || (Date.now() - ms) / 60000 > EGX30_STALE_MIN) return Promise.reject();
  // file_at: the level file's own read stamp, so a card showing the scanner's tick can also print when we last read the file.
  return { quote: { value: k.level, changePercent: k.chg, timestamp: new Date(ms).toISOString() }, delaySeconds: 900, file_at: typeof j.fetched_at_utc === 'string' ? j.fetched_at_utc : '' };
});
export const fetchEgx30Q = (): Promise<any> => fetchLevelQ('EGX30');
