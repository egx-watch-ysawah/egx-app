// Every stock in the app's universe must have a currency row in stock_currency.json: the app prints the unit from that file and never defaults to جنيه.
// A new listing with no row shows up here, in the build log, instead of on a card that looks fine.
import fs from 'fs';
const u = JSON.parse(fs.readFileSync('universe.json', 'utf8'));
const c = JSON.parse(fs.readFileSync('stock_currency.json', 'utf8'));
const codes = [...new Set([...(u.egx30 || []), ...(u.egx70 || []), ...(u.others || [])])];
const have = new Set((c.stocks || []).filter(x => x && typeof x.code === 'string').map(x => x.code));
const missing = codes.filter(k => !have.has(k));
console.log('currency ' + (codes.length - missing.length) + ' of ' + codes.length + ' mapped' + (missing.length ? ' · MISSING: ' + missing.join(', ') : ''));
