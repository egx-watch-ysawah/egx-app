#!/usr/bin/env node
// prop_gate_scan.mjs [ROOT]
// Finds a render gate that is a PROP, and then asks whether any mount passes it.
// Class the dead-branch scanner cannot see: `{fair ? <...>}` where `fair` is a prop no caller ever passes.
// WHAT IT CANNOT TELL APART, and this is printed with every run:
//   - a ternary whose TWO ARMS BOTH RENDER is not a gate (`className={bony ? 'bf-value' : 'fin-value'}`, a styling switch)
//   - an INITIAL-STATE READ is not a gate (`useState(!!initialOpen)`: the component renders either way)
//   - a spread prop ({...x}) on a call site makes that call site UNKNOWN, not clean
//   - a prop passed through an intermediate variable is invisible
// A hit is a CANDIDATE. A render diff decides, exactly as for the hand prop sweep: on 31 December 2026 that sweep called
// a slot dead that renders a full written explanation on every card.
// CEILING: regex, not a parser.
import fs from 'fs'; import path from 'path';
const ROOT = process.argv[2] || '.';
const SKIP = new Set(['node_modules','dist','.git','vendor']);
const files = [];
(function walk(d){ for (const e of fs.readdirSync(d,{withFileTypes:true})) { if (SKIP.has(e.name)) continue; const p=path.join(d,e.name); if (e.isDirectory()) walk(p); else if (/\.tsx$/.test(e.name)) files.push(p); } })(ROOT);
const src = new Map(files.map(f=>[f, fs.readFileSync(f,'utf8')]));
// 1. components and their props
const comps = []; // {name, file, props:Set, line}
for (const [f,t] of src) {
  const re = /export function ([A-Z][A-Za-z0-9_]*)\s*\(\s*\{([^}]*)\}\s*:\s*\{([^}]*)\}/g;
  for (const m of t.matchAll(re)) {
    const props = new Set();
    for (const piece of m[2].split(',')) { const n = piece.split(/[:=]/)[0].trim(); if (/^[a-zA-Z_$][\w$]*$/.test(n)) props.add(n); }
    comps.push({ name: m[1], file: f, props, line: t.slice(0,m.index).split('\n').length });
  }
}
// 2. which props are used as render gates inside their own component body
const gates = [];
for (const c of comps) {
  const t = src.get(c.file);
  const start = t.indexOf('export function ' + c.name);
  if (start < 0) continue;
  const body = t.slice(start);
  for (const p of c.props) {
    const pats = [ new RegExp('\\{\\s*'+p+'\\s*\\?'), new RegExp('\\{\\s*'+p+'\\s*&&'), new RegExp('if\\s*\\(\\s*'+p+'\\s*\\)'), new RegExp('\\{\\s*!'+p+'\\s*\\?') ];
    const hit = pats.map(r=>r.exec(body)).find(Boolean);
    if (hit) gates.push({ comp: c.name, prop: p, file: c.file, line: t.slice(0,start+hit.index).split('\n').length });
  }
}
// 3. call sites for each gated component
function tagAt(t, i) { // t[i] === '<'
  let depth = 0, j = i, q = null;
  for (; j < t.length; j++) {
    const ch = t[j];
    if (q) { if (ch === q) q = null; continue; }
    if (ch === '"' || ch === "'" || ch === '`') { q = ch; continue; }
    if (ch === '{') depth++;
    else if (ch === '}') depth--;
    else if (ch === '>' && depth === 0) return t.slice(i, j+1);
  }
  return t.slice(i, i+400);
}
const out = [];
for (const g of gates) {
  const sites = [];
  for (const [f,t] of src) {
    const re = new RegExp('<'+g.comp+'(?![A-Za-z0-9_])','g');
    for (const m of t.matchAll(re)) {
      const tag = tagAt(t, m.index);
      sites.push({ file: f, line: t.slice(0,m.index).split('\n').length, passes: new RegExp('\\b'+g.prop+'\\s*=').test(tag), spread: /\{\.\.\./.test(tag) });
    }
  }
  const passing = sites.filter(s=>s.passes);
  const spread = sites.filter(s=>s.spread && !s.passes);
  out.push({ ...g, sites: sites.length, passing: passing.length, spread: spread.length, where: sites.map(s=>path.relative(ROOT,s.file)+':'+s.line+(s.passes?' (passes)':s.spread?' (spread)':'')).slice(0,6) });
}
const dead = out.filter(o=>o.passing===0);
console.log('prop gates: ' + out.length + ' gated props over ' + comps.length + ' components in ' + files.length + ' files');
console.log('NO MOUNT PASSES THE PROP: ' + dead.length);
for (const d of dead) console.log('  ' + d.comp + '.' + d.prop + '  gate ' + path.relative(ROOT,d.file) + ':' + d.line + '  call sites ' + d.sites + '  spread ' + d.spread + '  [' + d.where.join(', ') + ']');
const live = out.filter(o=>o.passing>0);
console.log('passed by at least one mount: ' + live.length);
for (const d of live) console.log('  ' + d.comp + '.' + d.prop + '  gate ' + path.relative(ROOT,d.file) + ':' + d.line + '  passing mounts ' + d.passing + '/' + d.sites);
console.log('CEILING: regex, not a parser. A spread prop marks that call site UNKNOWN, not clean; a prop passed through a variable is invisible; a prop gate with no mount is a candidate, and a render diff decides.');
