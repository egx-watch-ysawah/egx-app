// The held-back sentence is written from HELD_AR in livepx.ts. If the writer starts emitting a reason key the wording does not know,
// that bucket cannot be phrased, and a sentence that quietly drops or absorbs it tells the reader a cause nobody measured.
// The page already falls back to the two numbers alone when a bucket has no phrase; this prints the difference in every build.
import fs from 'fs';
const f = JSON.parse(fs.readFileSync('live_prices.json', 'utf8'));
const keys = Object.keys(f.held_by_reason || {}).filter(k => Number(f.held_by_reason[k]) > 0);
const src = fs.readFileSync('livepx.ts', 'utf8');
const block = /const HELD_AR: Record<string, string> = \{([\s\S]*?)\n\};/.exec(src);
const known = block ? [...block[1].matchAll(/^\s{2}'?([A-Za-z0-9_.]+)'?:\s*'/gm)].map(m => m[1]) : [];
const unknown = keys.filter(k => !known.includes(k));
const stale = known.filter(k => !keys.includes(k));
console.log('held reasons: ' + keys.length + ' in the file · wording knows ' + known.length + (unknown.length ? ' · NO PHRASE: ' + unknown.join(', ') : '') + (stale ? ' · unused phrases: ' + stale.join(', ') : ''));
