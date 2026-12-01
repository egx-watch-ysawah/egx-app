// fairvalue/ranges_slim.json: range + confidence for all listed codes in one small file (one cached fetch, default HTTP caching, no per-code request).
// Copied field by field from pb/CODE.json by the data engineer; the page never computes from it. A slow or failed fetch is retried quickly and never cached as "no file".
export type SlimRow = { code: string; status?: string; range?: { low: number; base: number; high: number } | null; confidence_ar?: string; confidence_level?: string; tier?: number; as_of?: string; price_date?: string; price?: number | null };
let P: Promise<Record<string, SlimRow> | null> | null = null;
const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));
export const SLIM_ABORT_MS = 8000;
export const loadSlim = (): Promise<Record<string, SlimRow> | null> => P || (P = (async () => {
  for (let i = 0; i < 3; i++) {
    try {
      const ac = new AbortController(); const t = setTimeout(() => ac.abort(), SLIM_ABORT_MS);
      const r = await fetch('fairvalue/ranges_slim.json', { signal: ac.signal }); clearTimeout(t);
      if (r.ok) { const j = await r.json(); if (j && j.rows && typeof j.rows === 'object') return j.rows as Record<string, SlimRow>; }
      if (r.status === 404) return null;
    } catch { /* quick retry */ }
    await sleep(300 * (i + 1));
  }
  P = null; return null;
})());
export const slimOf = (rows: Record<string, SlimRow> | null | undefined, code: string): SlimRow | null => (rows && rows[String(code || '').toUpperCase()]) || null;
