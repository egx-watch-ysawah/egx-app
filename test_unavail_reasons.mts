// A reason that only repeats its own category is not a reason. The badge already prints the category,
// so the record tells the reader nothing about this stock. This is the placeholder signature that let
// fifteen identical strings stand: nothing in the tree was checking.
import fs from 'fs'; (globalThis as any).window = {}; (globalThis as any).localStorage = { getItem: () => null };
const { KIND_LABEL } = await import('./unavail');
const rows: any[] = JSON.parse(fs.readFileSync('studies_rest/studies_rest/unavailable.json', 'utf8'));
const norm = (s: any) => String(s || '').replace(/[\u064B-\u0652]/g, '').replace(/خسران/g, 'خسارة').replace(/\s+/g, ' ').trim();
let bad = 0, n = 0; const t = (m: string, c: boolean) => { n++; console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) bad++; };
// Category phrases that only ever appear in the reason field. A phrase that exists nowhere else is exactly what a test can enumerate,
// so the vocabulary is listed here and grows when a new one is found, rather than waiting for a duplicate check to notice it.
const CAT_PHRASES = ['قطاع مالي أو بنوك', 'مفيش قوائم 9 شهور منشورة'];
const CATS = [...Object.values(KIND_LABEL), ...CAT_PHRASES].map(norm);
const same = rows.filter(r => r && norm(r.reason_ar) && CATS.includes(norm(r.reason_ar))).map(r => r.code);
t('no record states a category or a placeholder as its reason (' + same.length + ': ' + same.join(',') + ')', same.length === 0);
const byKind = rows.filter(r => r && r.kind && KIND_LABEL[r.kind] && norm(r.reason_ar) === norm(KIND_LABEL[r.kind])).map(r => r.code);
t('none of them is its own kind label (' + byKind.length + ': ' + byKind.join(',') + ')', byKind.length === 0);
const groups: Record<string, string[]> = {};
rows.forEach(r => { const k = norm(r.reason_ar); (groups[k] = groups[k] || []).push(r.code); });
const dup = Object.keys(groups).filter(k => groups[k].length > 1).map(k => groups[k].length + 'x ' + groups[k].slice(0, 4).join('/'));
console.log('note: repeated reason strings, not asserted here: ' + (dup.join(' · ') || 'none'));

// The list may not call a study published when the stock's page cannot show it. A card with no store row renders on a
// price-only page, so the not-yet-published state has to win over both the band and the page-file ready list.
const SRC = fs.readFileSync('unavail.tsx', 'utf8');
t('a code with no store row is routed to the not-yet-published state before the band is looked at',
  SRC.indexOf('!st.stored.has(code)') > -1 && SRC.indexOf('!st.stored.has(code)') < SRC.indexOf("sl0.status === 'range'"));
t('the published-study label is printed only for a code with a store row', /x\.ok && st\.stored\.has\(x\.code\)/.test(SRC));
// Every card with no store row prints a date, so the state never goes out blank.
const slimRows: Record<string, any> = JSON.parse(fs.readFileSync('fairvalue/ranges_slim.json', 'utf8')).rows;
const store = new Set<string>(fs.existsSync('store') ? fs.readdirSync('store').map(f => f.replace(/\.json$/, '')) : []);
const ready: string[] = JSON.parse(fs.readFileSync('studies_rest/studies_rest/pages/index.json', 'utf8')).ready;
const carded = [...new Set([...ready, ...Object.keys(slimRows)])].filter(c => slimRows[c] && !store.has(c));
const undated = carded.filter(c => !/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(String(slimRows[c].as_of || '')));
t('every card with no store row carries the date the badge prints (' + carded.length + ' codes, undated: ' + (undated.join(',') || 'none') + ')', undated.length === 0);
console.log(bad ? 'FAILED ' + bad + ' of ' + n : 'ALL PASS (' + n + ')');
if (bad) process.exitCode = 1;
