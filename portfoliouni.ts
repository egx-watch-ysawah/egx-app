// The covered universe for a portfolio file or a setup link: every code universe.json lists, which ui2026/Universe.tsx calls the one source of truth
// for who is listed. It is bundled, not fetched, because a setup link is consumed at module load on a brand-new device before any request finishes,
// and a universe that arrives late would reject a good link.
import U from './universe.json';
const L: any = U as any;
const list = (v: any): string[] => (Array.isArray(v) ? v.filter((x: any) => typeof x === 'string') : []);
export const PORTFOLIO_UNIVERSE: Set<string> = new Set([...list(L.egx30), ...list(L.egx70), ...list(L.others), ...Object.keys(L.aliases || {})]);
export const inPortfolioUniverse = (sym: any): boolean => typeof sym === 'string' && PORTFOLIO_UNIVERSE.has(sym);
