// A reason that only repeats its own category is not a reason. The badge already prints the category,
// so the record tells the reader nothing about this stock. This is the placeholder signature that let
// fifteen identical strings stand: nothing in the tree was checking.
import fs from 'fs'; (globalThis as any).window = {}; (globalThis as any).localStorage = { getItem: () => null };
const { KIND_LABEL } = await import('./unavail');
// THE FILE CARRIES A SESSION WRAPPER NOW (page-files patch, 23 December 2026): {"session": "YYYY-MM-DD", "rows": [...]}
// instead of a bare list. The two app readers were updated with it and accept both shapes; this suite was not, so it
// crashed with "rows.filter is not a function" and took analysis-only #2 down with it. The suite's subject is the
// reasons, not the wrapper, so it unwraps rather than asserting a shape it was never about.
const _raw: any = JSON.parse(fs.readFileSync('studies_rest/studies_rest/unavailable.json', 'utf8'));
const rows: any[] = Array.isArray(_raw) ? _raw : (_raw && Array.isArray(_raw.rows) ? _raw.rows : []);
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

// The list may not deny a study the page shows. Measured on the live site 10 Dec 2026: every code with a pb card renders
// that card on its page, with its own price and date, even when it has no store row and that price is old.
const SRC = fs.readFileSync('unavail.tsx', 'utf8');
t('the list never says a study is unpublished', !SRC.includes('والصفحة لسه مش منشورة'));
t('a missing store row is not a reason to deny a card that exists', !SRC.includes('!st.stored.has(code)'));
// The other half of that statement: a card with no price series says so, and the row carries it from the card's own
// sentence through the slim. Eleven codes had no series on 11 Dec 2026; the list said «دراسة متوافرة» and nothing else.
const slimAll: Record<string, any> = JSON.parse(fs.readFileSync('fairvalue/ranges_slim.json', 'utf8')).rows;
const NO_SERIES = ['AFDI', 'AJWA', 'AREH', 'BQDC', 'CFGH', 'EGBE', 'EGSA', 'FAITA', 'HALN', 'MOIL', 'NAHO'];
t('every card with no price series carries its feed sentence into the slim (' + NO_SERIES.length + ')', NO_SERIES.every(c => typeof (slimAll[c] || {}).feed_status_ar === 'string' && String(slimAll[c].feed_status_ar).trim().length > 0), NO_SERIES.filter(c => !(slimAll[c] || {}).feed_status_ar));
t('the list prints the feed sentence beside the badge', SRC.includes('feed_status_ar'));
console.log(bad ? 'FAILED ' + bad + ' of ' + n : 'ALL PASS (' + n + ')');
if (bad) process.exitCode = 1;
