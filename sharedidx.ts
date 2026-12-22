// One shared read of idx/index.json for every screen (same file, same 60 s window). A failed read is not cached.
import { overlayStoreIndex, loadStoreIndex } from './storeindex';
import { fetchT, retryOnce } from './net';
let c: { at: number; p: Promise<any | null> } | null = null;
// force: a reader's own retry press asks for a fresh read instead of the cached promise (the cache is a 60 s window
// for ordinary navigation, not a wall in front of a button that says it is trying again).
export const getIndex = (force = false): Promise<any | null> => {
  if (!force && c && Date.now() - c.at < 60000) return c.p;
  const p = Promise.all([retryOnce(() => fetchT('idx/index.json')).then(r => (r.ok ? r.json() : null)).catch(() => null), loadStoreIndex()]).then(([o, si]) => overlayStoreIndex(o, si)).then(j => { if (!j && c && c.p === p) c = null; return j; });
  c = { at: Date.now(), p }; return p;
};
