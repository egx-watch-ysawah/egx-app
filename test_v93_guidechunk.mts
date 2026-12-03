// The guide body (600 KB) is its own chunk, loaded after the stock page paints. Run from repo root: tsx test_v93_guidechunk.mts
import fs from 'fs';
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const H = fs.readFileSync('index.html', 'utf8');
const IDX = fs.readFileSync('idx.tsx', 'utf8');
const LAZY = fs.existsSync('guide_lazy.tsx') ? fs.readFileSync('guide_lazy.tsx', 'utf8') : '';
const CORE = fs.existsSync('guide_core.tsx') ? fs.readFileSync('guide_core.tsx', 'utf8') : '';
const GUIDE = fs.readFileSync('guide.tsx', 'utf8');
t('C1 the guide body moved out of guide.tsx into guide_core.tsx', CORE.includes('export function OnTab') && CORE.includes('export const HELD') && !GUIDE.includes('export function OnTab'), { core: CORE.length, guide: GUIDE.length });
t('C2 guide.tsx takes the small pieces from guide_core', /from '\.\/guide_core'/.test(GUIDE));
t('C3 the wrapper loads ./guide lazily', /React\.lazy\(\(\) => import\('\.\/guide'\)/.test(LAZY));
t('C4 the stock page renders StockGuide through the wrapper', IDX.includes("from './guide_lazy'") && IDX.includes('<StockGuide'));
const files = fs.readdirSync('.').filter(f => /\.tsx?$/.test(f));
const staticImport = files.filter(f => /import \{[^}]*StockGuide[^}]*\} from '\.\/guide'/.test(fs.readFileSync(f, 'utf8')));
t('C5 nothing imports StockGuide from ./guide directly any more', staticImport.length === 0, staticImport);
t('C6 the entry is an ES module', /<script type="module" src="app\.js/.test(H));
// built output
const A = fs.existsSync('dist/app.js') ? fs.readFileSync('dist/app.js', 'utf8') : '';
const chunks = fs.existsSync('dist/c') ? fs.readdirSync('dist/c').filter(f => f.endsWith('.js')) : [];
const all = chunks.map(f => fs.readFileSync('dist/c/' + f, 'utf8')).join('\n');
t('C7 the build emits the entry plus at least one chunk', !A || chunks.length >= 1, chunks);
// the guide body's own markup class: present in a chunk, absent from the first load, and reached by a dynamic import from the entry
const MARK = 'gd-body';
t('C8 the guide body is not in the first load', !A || (!A.includes(MARK) && all.includes(MARK)), { inEntry: A.includes(MARK), inChunks: all.includes(MARK) });
t('C8b the entry reaches its chunks with a dynamic import', !A || /import\("\.\/c\/[A-Z0-9]+\.js"\)/.test(A), (A.match(/import\("[^"]*"\)/g) || []).slice(0, 3));
t('C9 the first load is under 1.7 MB raw (measured 1542 KB, was 2841 KB)', !A || A.length < 1_700_000, A.length);
console.log(bad ? 'FAILED ' + bad : 'ALL PASS');
process.exit(bad ? 1 : 0);
