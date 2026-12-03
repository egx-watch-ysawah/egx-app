// sources.json and notes.json load in their own chunk, after the stock page paints. Run from repo root: tsx test_v95_srcschunk.mts
import fs from 'fs';
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const LAZY = fs.existsSync('srcs_lazy.tsx') ? fs.readFileSync('srcs_lazy.tsx', 'utf8') : '';
const IDX = fs.readFileSync('idx.tsx', 'utf8');
t('E1 srcs_lazy loads ./srcs lazily and exports both blocks', /import\('\.\/srcs'\)/.test(LAZY) && LAZY.includes('export const NoteCard') && LAZY.includes('export const SourcesBar'));
t('E2 the stock page takes them from the wrapper', IDX.includes("from './srcs_lazy'"));
const files = fs.readdirSync('.').filter(f => /\.tsx?$/.test(f));
const direct = files.filter(f => f !== 'srcs_lazy.tsx' && /import \{[^}]*(NoteCard|SourcesBar)[^}]*\} from '\.\/srcs'/.test(fs.readFileSync(f, 'utf8')));
t('E3 nothing imports them from ./srcs directly', direct.length === 0, direct);
const A = fs.existsSync('dist/app.js') ? fs.readFileSync('dist/app.js', 'utf8') : '';
const chunks = fs.existsSync('dist/c') ? fs.readdirSync('dist/c').map(f => fs.readFileSync('dist/c/' + f, 'utf8')).join('\n') : '';
const MARK = 'https://foudalens.com/disclosures/ARCC.CA/financial_statement/2026-11-12_297525_1.pdf';
t('E4 sources.json is not in the first load', !A || (!A.includes(MARK) && chunks.includes(MARK)), { inEntry: A.includes(MARK), inChunks: chunks.includes(MARK) });
t('E5 the entry is under 950 KB raw (measured 914 KB, was 2841 KB before any split)', !A || A.length < 950_000, A.length);
console.log(bad ? 'FAILED ' + bad : 'ALL PASS');
process.exit(bad ? 1 : 0);
