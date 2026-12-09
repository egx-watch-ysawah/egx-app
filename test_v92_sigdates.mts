// The home signals tab states its baseline. When the signals come from a TradingView close that is newer than the
// close they are measured against, the tab says so on its own line, with the signals date. On 8 Dec 2026 the 16:50
// refresh made the two dates agree, so the line correctly did not render, and nothing showed it still could.
// This forces both states against the real BuildLine and reads the markup it prints.
// Run from repo root: npx tsx test_v92_sigdates.mts
import fs from 'fs';
import path from 'path';
import * as esbuild from 'esbuild';

let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };

const SRC = 'ui2026/HomeSignals.tsx';
const src = fs.readFileSync(SRC, 'utf8');
t('T0 the component still owns BuildLine', /function BuildLine\(/.test(src));

const STUB_PROV = 'export let __pv = null;\nexport const __setProv = (v) => { __pv = v; };\nexport function useProv() { return __pv; }\n';
const STUB_OTHER = 'export const heldEqualLine = (x) => x;\nexport const PrelimLink = () => null;\n';
const stubPlugin = {
  name: 'stub',
  setup(b: any) {
    b.onResolve({ filter: /^(\.\/sigprov|\.\.\/sigwords|\.\/PrelimSparks)$/ }, (a: any) => ({ path: a.path, namespace: 'stub' }));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (a: any) => ({ contents: /sigprov/.test(a.path) ? STUB_PROV : STUB_OTHER, loader: 'js' }));
  },
};
const out = await esbuild.build({
  stdin: { contents: src + "\nexport { BuildLine };\nexport { __setProv } from './sigprov';\n", resolveDir: path.resolve('ui2026'), loader: 'tsx' },
  bundle: true, format: 'esm', write: false, jsx: 'automatic', logLevel: 'silent',
  external: ['react', 'react-dom', 'react-dom/server', 'react/jsx-runtime', 'react-router-dom'],
  plugins: [stubPlugin],
});
const bundlePath = path.resolve('__hs_sigdates_bundle.mjs');
fs.writeFileSync(bundlePath, out.outputFiles[0].text);
const mod: any = await import('file://' + bundlePath + '?v=' + Date.now());
const React = (await import('react')).default;
const { renderToStaticMarkup } = await import('react-dom/server');
const render = () => renderToStaticMarkup(React.createElement(mod.BuildLine, { ev: null, f: null }));
const prov = (b: any) => ({ build: b, note_ar: '', entries: [], flowPaused: false, flowLabel: '' });

// 1. forced mismatch: the signals come from a TradingView close one day after the close they are measured against
mod.__setProv(prov({ basis: 'tv_close', signals_date: '2026-12-08', as_of_close: '2026-12-07', built_at_cairo: '2026-12-08T16:50:00' }));
const mm = render();
t('S1 mismatch forced: the TradingView baseline line renders', mm.includes('إشارات بإقفال 08/12/2026 من TradingView'), mm);
t('S2 mismatch forced: the line carries the signals date and the build time', mm.includes('08/12/2026') && mm.includes('16:50'), mm);
t('S3 mismatch forced: the close the signals are measured against prints separately', mm.includes('إشارات مؤكدة بإقفال 07/12/2026'), mm);

// 2. the dates agree: the baseline line must not render
mod.__setProv(prov({ basis: 'tv_close', signals_date: '2026-12-08', as_of_close: '2026-12-08', built_at_cairo: '2026-12-08T16:50:00' }));
const eq = render();
t('S4 dates agree: no TradingView baseline line', !eq.includes('من TradingView'), eq);
t('S5 dates agree: the close line still prints', eq.includes('إشارات مؤكدة بإقفال 08/12/2026'), eq);

// 3. another basis: the line belongs to the TradingView baseline only
mod.__setProv(prov({ basis: 'starta_close', signals_date: '2026-12-08', as_of_close: '2026-12-07', built_at_cairo: '2026-12-08T16:50:00' }));
const nb = render();
t('S6 basis not tv_close: no TradingView baseline line even when the dates differ', !nb.includes('من TradingView'), nb);

// 4. live preliminary entries are a different line, never the baseline one
mod.__setProv({ build: { basis: 'preliminary', signals_date: '2026-12-09', as_of_close: '2026-12-08', built_at_cairo: '2026-12-09T11:00:00' }, note_ar: '', entries: [{ code: 'X' }], flowPaused: false, flowLabel: '' });
const lv = render();
t('S7 live preliminary: the preliminary line, not the baseline one', lv.includes('إشارات أولية من شمعة أولية 09/12/2026') && !lv.includes('من TradingView'), lv);

// 5. this test proves the component, it does not edit it
t('S8 HomeSignals.tsx is unchanged by this test', fs.readFileSync(SRC, 'utf8') === src);

fs.unlinkSync(bundlePath);
console.log(bad ? bad + ' FAILED' : 'all passed');
process.exit(bad ? 1 : 0);
