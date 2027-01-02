// A NOTE AGAINST THE FIGURE IT EXPLAINS (main, 1 January 2027).
// Take every number in a record's notes and ask whether it sits within a few percent of one of that
// record's own numeric fields without being equal to it. A one-digit misread lands inside a percent of
// the right value; a note about a prior period, a peer or a different measure does not.
//
// THE WINDOW IS ONE PERCENT BECAUSE A TRANSPOSITION LANDS THERE - not because a difference of one percent is
// suspicious. A genuinely different measure can sit inside the window by coincidence: CCRS's note quotes net cash
// from operating activities 31,071,602 while its ROCE numerator is operating result 31,168,061, two lines of the
// same filing 0.31 percent apart. Do not widen the window to catch more; widen it and it fills with different
// measures that happen to be close.
//
// A HIT IS A QUESTION, NOT A VERDICT. Answered questions live in fairvalue/note_drift_baseline.json with the
// reason in a sentence, and an entry that stops matching fails this check - a baseline nobody revisits is a
// permanent exemption.
//
// WHAT THIS CANNOT DO, and it is written here so the check never looks complete: it cannot catch a note
// that is wrong about a number the record does not carry. AMPI's going-concern warning said 5,773,117
// where the auditor and the balance sheet both say 5,239,118, and there was no field to compare it to -
// only the document settled it. For those the only guard is that the note cites the page it came from.
import { readFileSync } from 'node:fs';
const cr = JSON.parse(readFileSync(new URL('./fairvalue/capital_returns.json', import.meta.url), 'utf8'));
const base = JSON.parse(readFileSync(new URL('./fairvalue/note_drift_baseline.json', import.meta.url), 'utf8'));
let fails = 0;
const t = (n: string, ok: any, d?: any) => { if (ok) console.log('PASS ' + n); else { fails++; console.log('FAIL ' + n + (d !== undefined ? ' :: ' + JSON.stringify(d).slice(0, 400) : '')); } };
const NUM = /\(?-?\d[\d,.]{2,}\)?/g;
const asNum = (s: string) => { const neg = /^\(.*\)$/.test(s); const v = Number(s.replace(/[(),]/g, '')); return isFinite(v) ? (neg ? -v : v) : null; };

type Hit = { code: string; note: number; field: string; noteValue: number; fieldValue: number; pct: number };
const hits: Hit[] = [];
let notesScanned = 0;

function fields(rec: any, path = '', out: [string, number][] = []): [string, number][] {
  if (rec && typeof rec === 'object') for (const [k, v] of Object.entries(rec)) {
    if (typeof v === 'number' && isFinite(v)) out.push([path + k, v]);
    else if (v && typeof v === 'object') fields(v, path + k + '.', out);
  }
  return out;
}
function strings(rec: any, path = '', out: [string, string][] = []): [string, string][] {
  if (rec && typeof rec === 'object') for (const [k, v] of Object.entries(rec)) {
    if (typeof v === 'string') out.push([path + k, v]);
    else if (v && typeof v === 'object') strings(v, path + k + '.', out);
  }
  return out;
}

const skips: any[] = [];   // A CHECK THAT SKIPS MUST SAY WHAT IT SKIPPED (main, 2 January 2027), or the skip becomes the next false green
for (const [code, rec] of Object.entries(cr)) {
  if (!rec || typeof rec !== 'object') continue;
  const fs_ = fields(rec).filter(([p]) => !/\.(value|prior|value_previous)$/.test(p));
  for (const [path, text] of strings(rec)) {
    if (!/note|why|reason|basis_ar/i.test(path)) continue;
    notesScanned++;
    for (const m of text.match(NUM) || []) {
      const v = asNum(m);
      if (v === null || Math.abs(v) < 100) continue;
      // A NUMBER THAT IS ONE OF THE RECORD'S OWN FIELDS IS NOT A NEW QUESTION (2 January 2027). Fifteen records now carry the two
      // ends their base is the mean of, and a note that prints those ends was being reported as drift against the mean itself -
      // the ends sit within one percent of the mean by construction. Equality with ANY field is the record quoting itself, which is
      // the opposite of drift; only a number that matches no field of the record is a new question.
      const quoted = fs_.find(([, any_]) => any_ !== 0 && Math.abs(any_) >= 100 && Math.abs(v - any_) <= Math.abs(any_) * 1e-9);
      if (quoted) { skips.push({ code, noteValue: v, field: quoted[0], fieldValue: quoted[1] }); continue; }
      for (const [fp, fv] of fs_) {
        if (fv === 0 || Math.abs(fv) < 100) continue;
        if (Math.abs(v - fv) <= Math.abs(fv) * 1e-9) continue;           // equal is agreement, not drift
        const pct = Math.abs(v - fv) / Math.abs(fv) * 100;
        if (pct <= 1) hits.push({ code, note: 0, field: fp, noteValue: v, fieldValue: fv, pct: +pct.toFixed(4) });
      }
    }
  }
}

console.log('notes scanned: ' + notesScanned + ', drift candidates: ' + hits.length + ', numbers skipped as the record quoting its own field: ' + skips.length);
for (const s of skips) console.log('  SKIP ' + s.code + ' note ' + s.noteValue + ' equals field ' + s.field + ' (' + s.fieldValue + ')');

const known = new Map<string, any>();
for (const e of base.entries || []) known.set(e.code + '|' + e.field + '|' + e.note_value, e);
const seen = new Set<string>();
const fresh: Hit[] = [];
for (const h of hits) {
  const k = h.code + '|' + h.field + '|' + h.noteValue;
  if (known.has(k)) { seen.add(k); continue; }
  fresh.push(h);
}
for (const h of fresh.slice(0, 25)) console.log('  NEW ' + h.code + ' ' + h.field + ' field ' + h.fieldValue + ' vs note ' + h.noteValue + ' (' + h.pct + '%)');

t('a note number is never a new question without the document being read', fresh.length === 0, fresh.slice(0, 10));
const stale = [...known.keys()].filter(k => !seen.has(k));
t('every answered question in the baseline still matches a live candidate', stale.length === 0, stale);
t('every baseline entry carries a reason in a sentence', (base.entries || []).every((e: any) => typeof e.reason === 'string' && e.reason.length > 40));
console.log(fails ? 'FAILURES: ' + fails : 'ALL PASS');
process.exit(fails ? 1 : 0);
