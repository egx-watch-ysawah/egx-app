import fs from 'fs';

// Byte-exact split of fairvalue/card_templates.json: the shared grammar, slots and conditions go to
// index.json, and each code's own row goes to rows/<CODE>.json. Values are copied as raw text and never
// re-serialized, because JSON.parse + stringify rewrites a slot written 24.0 as 24 and the sentence moves.
function members(inner) {
  const out = []; let i = 0, depth = 0;
  while (i < inner.length) {
    const c = inner[i];
    if (c === '"') {
      if (depth !== 0) { // a string value inside a nested object: skip it whole
        i++; while (i < inner.length) { if (inner[i] === '\\') { i += 2; continue; } if (inner[i] === '"') { i++; break; } i++; }
        continue;
      }
      let j = i + 1, k = '';
      while (j < inner.length) { if (inner[j] === '\\') { k += inner[j] + inner[j + 1]; j += 2; continue; } if (inner[j] === '"') break; k += inner[j]; j++; }
      let m = j + 1; while (m < inner.length && inner[m] !== ':') m++;
      m++; while (m < inner.length && /\s/.test(inner[m])) m++;
      let v = m, d2 = 0, s2 = false;
      while (v < inner.length) {
        const ch = inner[v];
        if (s2) { if (ch === '\\') { v += 2; continue; } if (ch === '"') { s2 = false; v++; if (d2 === 0) break; } else v++; continue; }
        if (ch === '"') { s2 = true; v++; continue; }
        if (ch === '{' || ch === '[') d2++;
        else if (ch === '}' || ch === ']') { if (d2 === 0) break; d2--; }
        else if (ch === ',' && d2 === 0) break;
        v++;
      }
      out.push({ key: JSON.parse('"' + k + '"'), text: inner.slice(m, v) });
      i = v; continue;
    }
    if (c === '{' || c === '[') depth++;
    else if (c === '}' || c === ']') depth--;
    i++;
  }
  return out;
}

export function emitSplit(src, outDir) {
  const raw = fs.readFileSync(src, 'utf8');
  const open = raw.indexOf('{'), close = raw.lastIndexOf('}');
  const top = members(raw.slice(open + 1, close));
  const rowsM = top.find(m => m.key === 'rows');
  if (!rowsM) throw new Error('no rows member');
  const rowsRaw = rowsM.text.trim();
  const rowList = members(rowsRaw.slice(1, -1));
  const mon = JSON.parse(raw);
  // reworded_sentences and dropped_clauses are the engineer's review record, not something a sentence is drawn from.
  const keep = top.filter(m => m.key !== 'rows' && m.key !== 'dropped_clauses' && m.key !== 'reworded_sentences');
  const indexText = '{' + keep.map(m => JSON.stringify(m.key) + ':' + m.text).join(',') + '}';
  const ix = JSON.parse(indexText);
  for (const m of keep) if (JSON.stringify(ix[m.key]) !== JSON.stringify(mon[m.key])) throw new Error('index member mismatch: ' + m.key);
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(outDir + '/rows', { recursive: true });
  fs.writeFileSync(outDir + '/index.json', indexText);
  let rowBytes = 0;
  for (const m of rowList) {
    if (JSON.stringify(JSON.parse(m.text)) !== JSON.stringify(mon.rows[m.key])) throw new Error('row mismatch: ' + m.key);
    fs.writeFileSync(outDir + '/rows/' + m.key.replace(/[^A-Za-z0-9_.-]/g, '_') + '.json', m.text);
    rowBytes += Buffer.byteLength(m.text);
  }
  if (rowList.length !== Object.keys(mon.rows).length) throw new Error('row count mismatch');
  return { codes: rowList.length, indexBytes: Buffer.byteLength(indexText), rowBytes };
}
