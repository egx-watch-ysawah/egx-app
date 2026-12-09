// Every stock in the app's universe must have a currency row in stock_currency.json: the app prints the unit from that file and never defaults to جنيه.
// A new listing with no row shows up here, in the build log, instead of on a card that looks fine. The second line keeps the uncertain part visible:
// how many rows rest on the scan note rather than on a per-code record, and which codes are flagged uncertain.
import fs from 'fs';
const u = JSON.parse(fs.readFileSync('universe.json', 'utf8'));
const c = JSON.parse(fs.readFileSync('stock_currency.json', 'utf8'));
const codes = [...new Set([...(u.egx30 || []), ...(u.egx70 || []), ...(u.others || [])])];
const rows = (c.stocks || []).filter(x => x && typeof x.code === 'string');
const have = new Map(rows.map(x => [x.code, x]));
const missing = codes.filter(k => !have.has(k));
const noteOnly = codes.filter(k => (have.get(k) || {}).evidence === 'scan_note');
const uncertain = codes.filter(k => (have.get(k) || {}).uncertain === true);
console.log('currency ' + (codes.length - missing.length) + ' of ' + codes.length + ' mapped' + (missing.length ? ' · MISSING: ' + missing.join(', ') : ''));
console.log('currency evidence: ' + (codes.length - noteOnly.length) + ' per-code · ' + noteOnly.length + ' on the scan note' + (uncertain.length ? ' · uncertain: ' + uncertain.join(', ') : ''));
