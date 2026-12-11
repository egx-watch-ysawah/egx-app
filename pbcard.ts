// One read of a stock's pb card file, shared by every reader on the page. The fair blocks in idx.tsx and the decision card
// in ui2026/DecisionCard.tsx each opened their own request for the same file, so a stock page asked for it twice: once
// without a timestamp and once with ?t=Date.now(). One request now serves both, with the retry and abort behaviour the
// decision card already had: three tries, 8 s each covering the whole read including the body, and only a real 404 means
// the stock has no card. cache:'no-store' stays, so the read is as fresh as it was on both paths: the pb file is rebuilt
// after every close and a stale range is worse than a slow one.
export const PB_FAILED = 'fail';
const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));
const M: Record<string, Promise<any>> = {};
export function loadPbCard(code: string): Promise<any> {
  const c = String(code || '').toUpperCase();
  if (!c) return Promise.resolve(null);
  if (M[c]) return M[c];
  M[c] = (async () => {
    for (let i = 0; i < 3; i++) {
      const ac = new AbortController(); const t = setTimeout(() => ac.abort(), 8000);
      try {
        const r = await fetch('studies_rest/studies_rest/pb/' + c + '.json', { signal: ac.signal, cache: 'no-store', priority: 'high' } as any);
        if (r.ok) return await r.json();
        if (r.status === 404) return null;
      } catch { /* retry */ } finally { clearTimeout(t); }
      await sleep(300 * (i + 1));
    }
    delete M[c]; return PB_FAILED;
  })();
  return M[c];
}
