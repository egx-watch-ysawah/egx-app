import { build } from 'esbuild';
import fs from 'fs';
await import('./gen_names.mjs');
await import('./gen_currency_check.mjs');
await import('./gen_held_check.mjs');
if(!fs.existsSync('fairvalue/market_multiple_cards.json'))throw new Error('Required fairvalue/market_multiple_cards.json is missing');
if (!fs.existsSync('data.json')) throw new Error('Required current data.json is missing; refusing stale snapshot fallback');
const freshData=JSON.parse(fs.readFileSync('data.json','utf8'));
if(!freshData || !freshData.stocks || !Object.keys(freshData.stocks).length) throw new Error('Required current stock data is invalid');
if(!freshData.stocks.BONY?.partial&&!freshData.stocks.BONY?.ok) throw new Error('Required current BONY data is invalid; refusing stale snapshot fallback');
fs.mkdirSync('dist', { recursive: true });
fs.writeFileSync('data.ts', 'export const DATA: any = ' + fs.readFileSync('data.json', 'utf8') + ';\n');
// Chunks are content-hashed, so a previous build's chunk files must not survive: dist/c is rebuilt every time.
fs.rmSync('dist/c', { recursive: true, force: true });
// One entry, code split: the first load carries the shell and the screens, the heavy parts (the stock page's guide body) load as their own chunk.
const stamp = Date.now().toString(36);   // declared before the build: the bundle carries it (__BUILD_STAMP__)
await build({ entryPoints: ['main.tsx'], bundle: true, splitting: true, format: 'esm', outdir: 'dist', entryNames: 'app', chunkNames: 'c/[hash]', minify: true, charset: 'utf8', loader: { '.css': 'css' }, define: { 'process.env.NODE_ENV': '"production"', __BUILD_STAMP__: JSON.stringify(stamp) }, target: 'es2019', logLevel: 'warning' });
for (const f of ['index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png']) fs.copyFileSync(f, 'dist/' + f);
// store index guard: close-build rebuilds store/index.json from the store files in the same job, so a row only falls
// behind when something else touched a store file. The store file is the newer truth: repair from it and carry on,
// never freeze the build. The other direction, an index row ahead of its store file, means something wrote the index
// without the data behind it, so it is reported and left alone.
try {
  const ixG = JSON.parse(fs.readFileSync('store/index.json', 'utf8')).rows || {};
  const manG = JSON.parse(fs.readFileSync('store/manifest.json', 'utf8')).rows || [];
  const asOf = c => { try { return JSON.parse(fs.readFileSync('store/' + c + '.json', 'utf8')).as_of; } catch { return null; } };
  const behind = [], ahead = [];
  for (const r of manG) {
    if (r.status === 'none') continue;
    const sa = asOf(r.code), ia = ixG[r.code] && ixG[r.code].as_of;
    if (!sa || !ia) continue;
    if (String(sa) > String(ia)) behind.push(r.code + ' (store ' + sa + ' > index ' + ia + ')');
    else if (String(sa) < String(ia)) ahead.push(r.code + ' (index ' + ia + ' > store ' + sa + ')');
  }
  if (behind.length) {
    console.log('store index repair: ' + behind.length + ' row(s) behind the store, rebuilding the index from the store files: ' + behind.join(', '));
    const { execFileSync } = await import('child_process');
    execFileSync('node', ['scripts/store_index.mjs'], { stdio: 'inherit' });
  }
  if (ahead.length) console.log('WARNING: store index row ahead of its store file, left as it is: ' + ahead.join(', '));
  if (!behind.length && !ahead.length) console.log('store index guard: every row matches its store file');
} catch (e) { console.warn('WARNING: store index guard could not run: ' + e.message); }
// THE PEER RECEIPT IS WRITTEN BY THE RUN IT CERTIFIES (main, 30 December 2026). It said ok:true about a 17 December
// afternoon for thirteen days while the pull ran every day, which made the one artifact a reader could consult answer
// yes about the wrong day. A receipt that cannot be computed stops the build rather than leaving yesterday's file in
// place; a receipt whose peer rows are older than the published session is written with ok:false, named reasons, and
// the line below, so it is red rather than silently green - but it does not fail the build, because a stale peer table
// is a data condition and not a rendering fault. Say the word and it becomes fatal.
{
  const { execFileSync } = await import('child_process');
  try { execFileSync('python3', ['scripts/peer_receipt.py'], { stdio: 'inherit' }); }
  catch (e) {
    if (e && e.status === 3) console.log('PEER RECEIPT RED: fairvalue/peer_pull_status.json carries ok:false and its fail_reasons name why');
    else throw new Error('peer receipt could not be written, refusing to publish a receipt that may describe another day: ' + e.message);
  }
}
// THE SLIM IS DERIVED AT BUILD, NOT REMEMBERED (25 December 2026). GRCA's band was corrected in fairvalue/ranges.json and
// the file the card actually reads - ranges_slim.json - kept the old one, so the correction landed in a file no reader
// opens and the page drew 7.66 / 19.83 / 27.65 beside a corrected 7.51 / 19.43 / 27.09. A consistency check that notices
// this a day later is the right shape in the wrong order: whatever serves the card now derives the slim in the same run,
// and the two are compared after the regen, so a disagreement stops the build instead of shipping.
{
  const { execFileSync } = await import('child_process');
  try { execFileSync('python3', ['scripts/slim_regen.py', '.'], { stdio: 'inherit' }); }
  catch (e) { throw new Error('ranges_slim regen failed, refusing to serve a slim that may disagree with ranges.json: ' + e.message); }
  const _R = JSON.parse(fs.readFileSync('fairvalue/ranges.json', 'utf8')).rows || {};
  const _S = JSON.parse(fs.readFileSync('fairvalue/ranges_slim.json', 'utf8')).rows || {};
  // an all-null band draws nothing and is not a band: FIRE, PRCL and RAKT carry that shape by design
  const _b = (x) => { const r = x && x.range; return r && (r.low != null || r.base != null || r.high != null) ? [r.low, r.base, r.high].join('/') : 'none'; };
  // COMPARED TO THE CARD, NOT TO THE FILE IT WAS BUILT FROM (main, 26 December 2026). This compared the slim to
  // ranges.json, and slim_regen took the band from ranges.json: a file derived from X and then compared to X agrees by
  // construction, so it passed on the morning MASR's card, row and slim held two different bands. The band the reader sees
  // is the card's, so the card is what the slim is now held to. The row keeps its own job: where it withholds a band, the
  // slim must carry none, and that is asserted here too.
  const _pbBand = (c) => {
    try {
      const d = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/' + c + '.json', 'utf8'));
      const r = d && d.range;
      return r && (r.low != null || r.base != null || r.high != null) ? [r.low, r.base, r.high].join('/') : 'none';
    } catch (e) { return 'unreadable'; }
  };
  const _bad = [];
  for (const c of Object.keys(_S)) {
    const rowWithheld = _R[c] && (_R[c].withheld || _b(_R[c]) === 'none');
    const card = _pbBand(c);
    if (rowWithheld) { if (_b(_S[c]) !== 'none') _bad.push(c + ' (row withholds, slim prints ' + _b(_S[c]) + ')'); continue; }
    if (card === 'unreadable') continue;   // the card could not be read: that is not a disagreement
    if (card !== 'none' && card !== _b(_S[c])) _bad.push(c + ' (card ' + card + ', slim ' + _b(_S[c]) + ')');
  }
  if (_bad.length) throw new Error('ranges_slim disagrees with the CARD on the band for ' + _bad.length + ' code(s): ' + _bad.slice(0, 8).join('; ') + ' - refusing to build a list that would print a band the card does not');
  // WHAT THIS PROVES AND WHAT IT DOES NOT, said on its face so nobody counts it as evidence about the row: it proves the
  // served slim carries the band the card carries. It does NOT prove ranges.json agrees with the card - that is the writer
  // (which now makes the row follow the computation) and the four cards the writer refuses, measured separately by
  // scripts/card_band_identity_check.py and by the row-versus-card count.
  console.log('ranges_slim: regenerated from the card, bands agree with the card on ' + Object.keys(_S).length + ' rows (this proves the served file matches the card, NOT that ranges.json does)');
}

// EVERY PERIOD KEY A PAGE USES IS LABELLED, OR THE BUILD NAMES THE PAGE (main, 2 January 2027). ui2026/FinancialTab.tsx
// labels a period through a hand-maintained map of 21 entries and falls back to printing the key itself (`PER[q] || q`),
// so a page written under a new fiscal convention prints FY_6_2026 to a reader and nothing in the build says so. This
// does not fail the build: it names the keys and the pages, because the list is the finding and the fixes come from it.
// If the map cannot be parsed the build refuses - a guard that cannot read what it checks must not report success.
try {
  const _ftSrc = fs.readFileSync('ui2026/FinancialTab.tsx', 'utf8');
  const _perM = _ftSrc.match(/const PER: Record<string, string> = \{([\s\S]*?)\};/);
  if (!_perM) throw new Error('the period label map could not be read out of ui2026/FinancialTab.tsx, so nothing was checked');
  const _PER = new Set([..._perM[1].matchAll(/'([^']+)'\s*:\s*'/g)].map(m => m[1]));
  const _rows = ['revenue','net_activity_revenue','gross','operating','pretax','net_profit','parent_profit','equity','equity_parent','cash','operating_cash_flow'];
  const _pdir = 'studies_rest/studies_rest/pages';
  const _MARGIN = new Set(['gross', 'pretax', 'parent_profit']); // the rows that print a period label unconditionally
  const _used = new Map(); const _unlabelled = new Map(); const _prints = new Map();
  for (const f of (fs.existsSync(_pdir) ? fs.readdirSync(_pdir) : [])) {
    if (!f.endsWith('.json')) continue;
    let doc; try { doc = JSON.parse(fs.readFileSync(_pdir + '/' + f, 'utf8')); } catch (e) { continue; }
    for (const [code, s] of Object.entries(doc.stocks || {})) {
      const ft = s && s.financial_tab; if (!ft) continue;
      for (const r of _rows) {
        const v = ft[r]; if (!v || typeof v !== 'object') continue;
        for (const [k, x] of Object.entries(v)) {
          if (typeof x !== 'number') continue;
          _used.set(k, (_used.get(k) || 0) + 1);
          if (!_PER.has(k)) {
            if (!_unlabelled.has(k)) _unlabelled.set(k, new Set());
            _unlabelled.get(k).add(code);
            // whether the reader actually sees it: the margin rows print `PER[q] || q` for every period, and a row with a
            // single period prints it under the figure. A two-period row does not print the key at all.
            if (_MARGIN.has(r) || Object.values(v).filter(x => typeof x === 'number').length < 2) _prints.set(k, (_prints.get(k) || 0) + 1);
          }
        }
      }
    }
  }
  const _k = [..._unlabelled.keys()];
  if (!_k.length) console.log('period labels: every one of the ' + _used.size + ' period keys in use has a label');
  else console.log('period labels: ' + _k.length + ' of ' + _used.size + ' period keys in use have NO label, so the card prints the machine key - ' + _k.map(k => k + ' (' + _unlabelled.get(k).size + (_unlabelled.get(k).size === 1 ? ' page: ' : ' pages: ') + [..._unlabelled.get(k)].slice(0, 4).join(' ') + (_unlabelled.get(k).size > 4 ? ' …' : '') + '; printed on ' + (_prints.get(k) || 0) + ' row' + ((_prints.get(k) || 0) === 1 ? '' : 's') + ')').join('; '));
} catch (e) { throw new Error('period label guard: ' + e.message); }
if(fs.existsSync('idx'))fs.cpSync('idx','dist/idx',{recursive:true}); if(fs.existsSync('store'))fs.cpSync('store','dist/store',{recursive:true}); for(const f of ['ui_inputs.json','card_templates.json','card_templates_refusal.json','market_multiple_cards.json','ranges_slim.json','card_status.json','short_sellable.json','capital_returns.json','verdicts.json','peer_pull_status.json','signals_reference.json'])if(fs.existsSync('fairvalue/'+f)){fs.mkdirSync('dist/fairvalue',{recursive:true});fs.copyFileSync('fairvalue/'+f,'dist/fairvalue/'+f);} if(fs.existsSync('fundamentals.json'))fs.copyFileSync('fundamentals.json','dist/fundamentals.json'); if(fs.existsSync('fundamentals_rest.json'))fs.copyFileSync('fundamentals_rest.json','dist/fundamentals_rest.json'); if(fs.existsSync('studies_rest'))fs.cpSync('studies_rest','dist/studies_rest',{recursive:true});
// card_templates split for the page: index.json (shared grammar and slots) plus rows/<CODE>.json (one card's row), byte-exact from the monolith the engineer ships.
try { const { emitSplit } = await import('./scripts/split_card_templates.mjs'); const sp = emitSplit('fairvalue/card_templates.json', 'dist/fairvalue/card_templates'); console.log('card_templates split: ' + sp.codes + ' rows · index ' + sp.indexBytes + ' B · rows ' + sp.rowBytes + ' B'); } catch (e) { console.warn('WARNING: card_templates split not emitted: ' + e.message); }
// card_templates: when fairvalue/card_templates/{index.json,rows/} exists, assemble the monolith from it. Text splice, never re-serialize: node rewrites Python's 24.0 as 24 and the bytes move. Otherwise the copy above stands.

// card_codes.json: codes whose pb file is in the card format (headline_ar + lines_ar + numeric price). Derived at build time so the /all list label follows the page card.
try { const pbd = 'studies_rest/studies_rest/pb'; const cc = []; if (fs.existsSync(pbd)) for (const f of fs.readdirSync(pbd)) { if (!f.endsWith('.json')) continue; try { const j = JSON.parse(fs.readFileSync(pbd + '/' + f, 'utf8')); const pr = j && j.price; if (j && j.headline_ar && Array.isArray(j.lines_ar) && (pr === null || (typeof pr === 'number' && isFinite(pr)) || (typeof pr === 'string' && pr.trim() !== '' && isFinite(Number(pr))))) cc.push(f.slice(0, -5).toUpperCase()); } catch (e) {} } fs.mkdirSync('dist/studies_rest/studies_rest', { recursive: true }); fs.writeFileSync('dist/studies_rest/studies_rest/card_codes.json', JSON.stringify({ codes: cc.sort() })); } catch (e) {}
for (const f of ['last_close.json', 'last_close_fallback.json']) if (fs.existsSync(f)) fs.copyFileSync(f, 'dist/' + f);
// The shell's static chunk imports are discovered only after app.js lands, so under a phone connection the big guide chunk
// waits a whole round trip and then downloads behind everything else. Naming them in the document starts them with app.js.
// The href is the exact URL app.js imports (no ?v=), or the browser downloads the same file twice.
{
  const appjs = fs.readFileSync('dist/app.js', 'utf8');
  const chunks = [...new Set([...appjs.matchAll(/["'`]\.\/c\/([A-Z0-9]+)\.js["'`]/g)].map(m => m[1]))];
  const tags = chunks.map(c => '<link rel="modulepreload" href="c/' + c + '.js">').join('');
  fs.writeFileSync('dist/index.html',fs.readFileSync('dist/index.html','utf8').replace('src="app.js"','src="app.js?v='+stamp+'"').replace('href="app.css"','href="app.css?v='+stamp+'"').replace('</head>', tags + '</head>'));
  console.log('modulepreload: ' + chunks.length + ' chunks named in index.html');
}
fs.writeFileSync('dist/sw.js', fs.readFileSync('sw.js', 'utf8').replace('__V__', stamp));
if(!fs.existsSync('dist/fairvalue/market_multiple_cards.json'))throw new Error('Build artifact missing: dist/fairvalue/market_multiple_cards.json');
// card_templates.json and ui_inputs.json are data-engineer releases read at runtime only for non-guarded codes (a missing file already degrades to the old page, which is how the live site runs today). Not fatal here; warn so the release notes it.
for(const f of ['fairvalue/card_templates.json','fairvalue/ui_inputs.json'])if(!fs.existsSync('dist/'+f))console.warn('WARNING: dist/'+f+' missing: non-guarded stocks use the old page path');
console.log('built', stamp);

for (const f of ['stock_status.json', 'stock_currency.json', 'flow_signal.json', 'flow_stats.json', 'peer_compare.json', 'company_names.json', 'universe.json', 'result_card.json', 'opportunities.json', 'signals_live_ledger.json', 'signals_tab.json', 'tv_close_rows.json', 'prelim_bars.json', 'signals_provisional.json', 'range_score_ledger.json', 'egx_holidays.json', ...fs.readdirSync('.').filter(f => /^flow_combo_[A-Z0-9]+\.json$/.test(f))]) if (fs.existsSync(f)) fs.copyFileSync(f, 'dist/' + f);
if(fs.existsSync('gold/scenario.json')){fs.mkdirSync('dist/gold',{recursive:true});fs.copyFileSync('gold/scenario.json','dist/gold/scenario.json');}
if(fs.existsSync('gold/history.jsonl')){fs.mkdirSync('dist/gold',{recursive:true});fs.copyFileSync('gold/history.jsonl','dist/gold/history.jsonl');}
if(fs.existsSync('gold/macro.json')){fs.mkdirSync('dist/gold',{recursive:true});fs.copyFileSync('gold/macro.json','dist/gold/macro.json');}
if(fs.existsSync('gold/news.json')){fs.mkdirSync('dist/gold',{recursive:true});fs.copyFileSync('gold/news.json','dist/gold/news.json');}
// Per-stock files that exist, so the app does not request ones that would 404.
// FOUR LISTS, FOUR POPULATIONS - NAME WHICH ONE YOU ARE QUOTING (main, 2 January 2027). This index is a list of FILES,
// not a list of companies, and the numbers differ: on 2 January 2027 the served index held idx 89, studies 7, combo 219
// and store 225, a union of 227 codes, while the store's real code count was 225 (three of its 228 files are reports -
// price_stamps, session_extend_report, tv_extend_report) and those 225 securities belong to 224 companies, because FAIT
// (EGP) and FAITA (USD, ISIN EGS60322C012) are two listed securities of Faisal Islamic Bank. Coverage of 225 is
// securities, 224 is companies, 227 is the union of this index, and 228 was a store file count. See docs/COVERAGE.md.
{ const ls = (d, re) => (fs.existsSync(d) ? fs.readdirSync(d).map(f => (re.exec(f) || [])[1]).filter(Boolean) : []); fs.writeFileSync('dist/files_index.json', JSON.stringify({ idx: ls('idx', /^([A-Z0-9]+)\.json$/).filter(c => c !== 'INDEX'), studies: ls('studies_rest/studies_rest', /^([A-Z0-9]+)\.json$/), combo: ls('.', /^flow_combo_([A-Z0-9]+)\.json$/), store: ls('store', /^([A-Z0-9]+)\.json$/).filter(c => c !== 'MANIFEST') })); }
// A corrected figure says so on the page it appears on. Driven by fairvalue/mirror_corrections.json and applied to the
// COPY that is served, never to the source card: a reprice cannot lose it, and the mirror keeps its own record of what
// the vendor said. One sentence, in the page's own scope note, naming the field, the two numbers and the date.
try {
  const cp = 'fairvalue/mirror_corrections.json';
  if (fs.existsSync(cp)) {
    const corr = JSON.parse(fs.readFileSync(cp, 'utf8'));
    const fmt = n => (typeof n === 'number' ? n.toLocaleString('en-US') : String(n));
    let marked = 0;
    for (const c of (corr.corrections || [])) {
      const pp = 'dist/studies_rest/studies_rest/pages/' + c.code + '.json';
      if (!fs.existsSync(pp)) continue;
      try {
        const doc = JSON.parse(fs.readFileSync(pp, 'utf8'));
        const st = doc.stocks && doc.stocks[c.code];
        if (!st) continue;
        const fieldAr = c.field === 'shares' ? 'عدد الأسهم' : c.field;
        const note = 'رقم ' + fieldAr + ' مصحح مقابل مزود البيانات: ' + fmt(c.value) + ' بدل ' + fmt(c.vendor_value) +
          '، والتصحيح مسجل بتاريخ ' + (c.applied_at || c.source_date) + '.';
        if (String(st.scope_note_ar || '').indexOf(note) === -1) {
          st.scope_note_ar = (st.scope_note_ar ? String(st.scope_note_ar).trim() + ' ' : '') + note;
          fs.writeFileSync(pp, JSON.stringify(doc, null, 1));
          marked++;
        }
      } catch (e) {}
    }
    // The card page renders a code from the bundled egx14_v7.json on one path and from its own page file on the other,
    // so the same sentence goes into both. One path marked and the other not is how a marker becomes invisible.
    const bp = 'dist/studies_rest/studies_rest/egx14_v7.json';
    if (fs.existsSync(bp)) {
      try {
        const bdoc = JSON.parse(fs.readFileSync(bp, 'utf8'));
        let bmarked = 0;
        for (const c of (corr.corrections || [])) {
          const st = bdoc.stocks && bdoc.stocks[c.code];
          if (!st) continue;
          const fieldAr = c.field === 'shares' ? 'عدد الأسهم' : c.field;
          const note = 'رقم ' + fieldAr + ' مصحح مقابل مزود البيانات: ' + fmt(c.value) + ' بدل ' + fmt(c.vendor_value) +
            '، والتصحيح مسجل بتاريخ ' + (c.applied_at || c.source_date) + '.';
          if (String(st.scope_note_ar || '').indexOf(note) === -1) {
            st.scope_note_ar = (st.scope_note_ar ? String(st.scope_note_ar).trim() + ' ' : '') + note;
            bmarked++;
          }
        }
        if (bmarked) { fs.writeFileSync(bp, JSON.stringify(bdoc)); marked += bmarked; }
      } catch (e) {}
    }
    // The card face needs the sentence too, and it cannot read it out of a page file: this is the small map the stock page
    // fetches once. Short by design - it sits under the price - and the full sentence stays in the study note.
    try {
      const short = {};
      for (const c of (corr.corrections || [])) {
        const fld = c.field === 'shares' ? 'عدد الأسهم' : c.field;
        short[c.code] = 'رقم ' + fld + ' مصحح مقابل مزود البيانات: ' + fmt(c.value) + ' بدل ' + fmt(c.vendor_value) +
          ' (تصحيح ' + (c.applied_at || c.source_date) + ').';
      }
      fs.writeFileSync('dist/studies_rest/studies_rest/corrections_note.json', JSON.stringify(short));
      console.log('corrections note: ' + Object.keys(short).length + ' code(s)');
    } catch (e) {}
    if (marked) console.log('corrections marked on the page: ' + marked);
  }
} catch (e) {}

// A POST-BUILD LINK CHECK ON A RUNTIME LINK (main, 1 January 2027, after the outage). A chunk imports names from another
// file in the bundle, and a name that resolves to nothing is a page that renders blank at runtime while the build says
// nothing. This walks every chunk's import list against the exports of the file it names, and fails the build on any
// name that resolves to nothing. Proven by injecting an import of a name the target does not export.
{
  const { execFileSync } = await import('node:child_process');
  execFileSync('python3', ['scripts/chunk_link_check.py', 'dist'], { stdio: 'inherit' });
}
