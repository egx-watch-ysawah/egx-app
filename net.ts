// One request, one hard timeout, one automatic retry. A hung fetch must not leave a page on its loading line forever.
// A file that is simply not there (miss) is never retried: that is a real answer, not a slow one.
export const TMO_MS = 15000;
export const fetchT = (p: string, ms: number = TMO_MS): Promise<any> => {
  const ac = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const t: any = ac ? setTimeout(() => ac.abort(), ms) : 0;
  const r = ac ? fetch(p, { cache: 'no-store', signal: ac.signal }) : fetch(p, { cache: 'no-store' });
  return r.then((x: any) => { if (t) clearTimeout(t); return x; }, (e: any) => { if (t) clearTimeout(t); throw e; });
};
export const miss = (p: string) => { const e: any = new Error(p); e.miss = true; return e; };
export const retryOnce = (f: () => Promise<any>): Promise<any> => f().catch((e: any) => { if (e && e.miss) throw e; return f(); });
