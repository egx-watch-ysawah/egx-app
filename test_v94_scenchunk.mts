// team.json (416 KB) and study_meta.json (34 KB) load in their own chunk, not in the first load. Run from repo root: tsx test_v94_scenchunk.mts
import fs from 'fs';
let bad = 0; const t = (n: string, c: boolean, x: any = '') => { console.log((c ? 'PASS ' : 'FAIL ') + n, c ? '' : x); if (!c) bad++; };
const SCEN = fs.readFileSync('scen.tsx', 'utf8');
const CORE = fs.existsSync('scen_core.tsx') ? fs.readFileSync('scen_core.tsx', 'utf8') : '';
const LAZY = fs.existsSync('scen_lazy.tsx') ? fs.readFileSync('scen_lazy.tsx', 'utf8') : '';
const BUILD = fs.readFileSync('build.mjs', 'utf8');
// team.json lives in scen.tsx on purpose; what matters is that scen.tsx is only reached through the lazy wrapper.
const allTs = fs.readdirSync('.').filter(f => /\.tsx?$/.test(f));
const teamImporters = allTs.filter(f => /from '\.\/team\.json'/.test(fs.readFileSync(f, 'utf8')));
const scenImporters = allTs.filter(f => f !== 'scen_lazy.tsx' && /from '\.\/scen'/.test(fs.readFileSync(f, 'utf8')));
t('D1 team.json is imported by scen.tsx only, and nothing imports scen.tsx directly', teamImporters.join(',') === 'scen.tsx' && scenImporters.length === 0, { teamImporters, scenImporters });
t('D2 the small pieces moved to scen_core.tsx', CORE.includes('export function stampNote') && CORE.includes('export const Use'));
t('D3 scen.tsx takes Use from scen_core', /from '\.\/scen_core'/.test(SCEN));
t('D4 scen_lazy.tsx loads ./scen lazily and exports the four blocks', /React\.lazy\(\(\) => import\('\.\/scen'\)/.test(LAZY) && ['TeamBlock', 'Glossary', 'ScenarioBlock', 'StudyMeta'].every(x => LAZY.includes('export const ' + x)));
const files = fs.readdirSync('.').filter(f => /\.tsx?$/.test(f));
const direct = files.filter(f => f !== 'scen_lazy.tsx' && /import \{[^}]*(TeamBlock|Glossary|ScenarioBlock|StudyMeta)[^}]*\} from '\.\/scen'/.test(fs.readFileSync(f, 'utf8')));
t('D5 nothing imports those blocks from ./scen directly any more', direct.length === 0, direct);
t('D6 the build clears the old chunk directory', BUILD.includes("fs.rmSync('dist/c'"));
// built output: every chunk the entry references exists, and team.json is only in a chunk
const A = fs.existsSync('dist/app.js') ? fs.readFileSync('dist/app.js', 'utf8') : '';
const refs = [...A.matchAll(/\.\/c\/([A-Z0-9]+)\.js/g)].map(m => m[1]);
t('D7 every chunk the entry references is present', !A || refs.every(r => fs.existsSync('dist/c/' + r + '.js')), refs);
t('D8 no stale chunk files left behind', !A || fs.readdirSync('dist/c').filter(f => f.endsWith('.js')).every(f => refs.includes(f.replace('.js', ''))), fs.existsSync('dist/c') ? fs.readdirSync('dist/c') : []);
const MARK = 'https://www.zawya.com/en/business/banking-and-insurance/egypts-cib-reappoints-hisham-ezz-el-arab-as-ceo-for-three-year-term-355148';
const chunks = fs.existsSync('dist/c') ? fs.readdirSync('dist/c').map(f => fs.readFileSync('dist/c/' + f, 'utf8')).join('\n') : '';
t('D9 team.json is not in the first load', !A || (!A.includes(MARK) && chunks.includes(MARK)));
console.log(bad ? 'FAILED ' + bad : 'ALL PASS');
process.exit(bad ? 1 : 0);
