// A setup link or a portfolio file must restore every code the app lists, not only the six stocks data.json carries.
// v99: the allowlist is universe.json, bundled so it exists before the first request on a brand-new device.
import fs from 'fs';
let pass = 0, fail = 0;
const ok = (c: boolean, m: string) => { if (c) { pass++; console.log('  ok   ' + m); } else { fail++; console.log('  FAIL ' + m); } };
const store = new Map<string, string>();
(globalThis as any).window = { location: { hash: '', pathname: '/', search: '' }, addEventListener() {}, removeEventListener() {}, dispatchEvent() { return true; }, history: { replaceState(_s: any, _t: any, u: string) { (globalThis as any).window.location.hash = u.includes('#') ? '#' + u.split('#')[1] : ''; }, pushState() {} }, matchMedia: () => ({ matches: false, addEventListener() {} }) };
(globalThis as any).localStorage = { getItem: (k: string) => (store.has(k) ? store.get(k)! : null), setItem: (k: string, v: string) => { store.set(k, String(v)); }, removeItem: (k: string) => { store.delete(k); } };
(globalThis as any).document = { body: { classList: { add() {}, remove() {}, toggle() {} } }, documentElement: { classList: { add() {}, remove() {}, toggle() {} }, style: {} }, addEventListener() {}, querySelector: () => null, createElement: () => ({ style: {}, classList: { add() {} } }) };
(globalThis as any).fetch = async () => ({ ok: false, json: async () => ({}) });
(globalThis as any).atob = (s: string) => Buffer.from(s, 'base64').toString('binary');
(globalThis as any).btoa = (s: string) => Buffer.from(s, 'binary').toString('base64');
const U = JSON.parse(fs.readFileSync('universe.json', 'utf8'));
const uni = new Set<string>([...U.egx30, ...U.egx70, ...U.others, ...Object.keys(U.aliases || {})]);
const legacy = Object.keys(JSON.parse(fs.readFileSync('data.json', 'utf8')).stocks);
const idx = new Set<string>(JSON.parse(fs.readFileSync('idx/index.json', 'utf8')).rows);

const pu: any = await import('./portfoliouni.ts');
const sp: any = await import('./screen_portfolio.tsx');
const { PORTFOLIO_KEY } = await import('./shared.tsx');

// A4: the allowlist is the whole declared universe, not a convenient subset.
ok(pu.PORTFOLIO_UNIVERSE.size === uni.size, 'A4 allowlist covers the declared universe (' + pu.PORTFOLIO_UNIVERSE.size + ' of ' + uni.size + ')');
ok(U.total === new Set([...U.egx30, ...U.egx70, ...U.others]).size, 'A4b universe.json total matches its own lists (' + U.total + ')');
ok(legacy.every((c: string) => pu.PORTFOLIO_UNIVERSE.has(c)), 'A4c every legacy code is inside the allowlist');

// A2: a code outside the legacy six AND outside the 99-code idx subset round-trips through the real setup fragment.
const probe = 'UEGC';
ok(!legacy.includes(probe) && !idx.has(probe) && uni.has(probe), 'A2 probe ' + probe + ' is outside the legacy six and outside idx/index.json');
const body = { version: 1, holdings: [{ symbol: probe, weight: 60, averageCost: 10.5, quantity: 100 }, { symbol: legacy[0], weight: 40, averageCost: 2.5, quantity: null }] };
const code = Buffer.from(JSON.stringify(body), 'utf8').toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
(globalThis as any).window.location.hash = '#/portfolio?setup=' + code;
const msg = sp.consumeSetupFragment();
ok(typeof msg === 'string' && msg.startsWith('\u062a\u0645 '), 'A2b setup fragment with ' + probe + ' is accepted (success message, not the save-failure one)');
let stored: any = null; try { stored = JSON.parse(store.get(PORTFOLIO_KEY) || 'null'); } catch {}
ok(!!stored && Array.isArray(stored.holdings) && stored.holdings.length === 2 && stored.holdings[0].symbol === probe, 'A2c the portfolio is restored to the browser with ' + probe + ' in it');
ok(!!stored && sp.parsePortfolio(stored).length === 2, 'A2d what was stored parses back');

// A1: the legacy six still work.
ok(legacy.every((c: string) => { const r = sp.parsePortfolio({ version: 1, holdings: [{ symbol: c, weight: 100, averageCost: 1, quantity: null }] }); return !!r && r.length === 1; }), 'A1 the six legacy codes still parse');

// A3: a code the app does not list is still rejected, and nothing is written.
const before = store.get(PORTFOLIO_KEY);
(globalThis as any).window.location.hash = '#/portfolio?setup=' + Buffer.from(JSON.stringify({ version: 1, holdings: [{ symbol: 'ZZZZ', weight: 100, averageCost: 1, quantity: null }] }), 'utf8').toString('base64');
const bad = sp.consumeSetupFragment();
ok(bad !== '', 'A3 an unlisted code is rejected with a message');
ok(store.get(PORTFOLIO_KEY) === before, 'A3b a rejected link leaves the stored portfolio untouched');
let threw = false; try { sp.parsePortfolio({ version: 1, holdings: [{ symbol: 'ZZZZ', weight: 100, averageCost: 1, quantity: null }] }); } catch { threw = true; }
ok(threw, 'A3c parsePortfolio throws on an unlisted code');

// A5: the guard cannot silently revert to the data.json lookup.
const src = fs.readFileSync('screen_portfolio.tsx', 'utf8');
ok(!/\(DATA as any\)\.stocks\[h\.symbol\]/.test(src) && /inPortfolioUniverse\(h\.symbol\)/.test(src), 'A5 parsePortfolio validates against the universe, not DATA.stocks');

console.log('v99 setupcode: ' + pass + ' pass, ' + fail + ' fail');
if (fail) process.exit(1);
