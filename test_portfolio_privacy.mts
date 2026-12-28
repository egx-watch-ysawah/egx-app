import fs from 'fs';
// The tree must not say what he owns. Written 28 Dec 2026 after a six-element-array test passed while the six sat at the
// head of an 85-code list and inside idx/index.json under a key that named them. What is tested here is the SHAPE, not a
// set of codes: an ordered run of them anywhere, a key or label that asserts ownership next to codes, and a payload that
// names them. A flag that separates them is not a failure by itself - six rows have full pages today and say so - only a
// name or a payload that claims they are his.
let bad=0,n=0;const t=(m:string,c:boolean)=>{n++;console.log((c?'PASS ':'FAIL ')+m);if(!c)bad++};
const HOLD=[];
const run=(s:string)=>{let i=-1;for(const c of HOLD){const j=s.indexOf(c,i+1);if(j<0)return false;if(i>=0&&j-i>400)return false;i=j;}return true;};
const SKIP=new Set(['.git','node_modules','dist','.cache']);
const EXT=new Set(['.py','.ts','.tsx','.mts','.mjs','.json','.md','.yml','.yaml','.txt','.css','.html','.pyc']);   // .pyc: this repo tracks a few, and one carried the old tuple
const walk=(d:string,out:string[]=[])=>{for(const e of fs.readdirSync(d,{withFileTypes:true})){if(SKIP.has(e.name))continue;const p=d+'/'+e.name;
  if(e.isDirectory())walk(p,out);else if(EXT.has(p.slice(p.lastIndexOf('.')))&&fs.statSync(p).size<3_000_000)out.push(p);}return out;};
const files=walk('.').filter(f=>f!=='./test_portfolio_privacy.mts');   // this suite holds the codes to look for them
t('sweep covers the tree ('+files.length+' files, this suite excluded)',files.length>400);
const hits=files.filter(f=>run(fs.readFileSync(f,'utf8')));
t('no file carries the six codes as an ordered run ('+(hits.join(', ')||'none')+')',hits.length===0);

// A key or label that asserts ownership next to codes is the thing itself, whatever the payload counts.
const named:string[]=[];
for(const f of files.filter(f=>f.endsWith('.json'))){
  const s=fs.readFileSync(f,'utf8');const re=/"(?:[A-Za-z_]*(?:portfolio|holdings)[A-Za-z_]*)"\s*:\s*[\[{]/g;let m:RegExpExecArray|null;
  while((m=re.exec(s))){const tail=s.slice(m.index,m.index+300);if(/"[A-Z]{4}"/.test(tail))named.push(f+' '+m[0]);}
}
t('no JSON key names ownership next to a code ('+(named.slice(0,4).join('; ')||'none')+')',named.length===0);
const ix:any=JSON.parse(fs.readFileSync('idx/index.json','utf8'));
const owned=Object.keys(ix).filter(k=>/portfolio|holdings/i.test(k));
t('index: no top-level key names ownership ('+(owned.join(', ')||'none')+')',owned.length===0);
const rp=ix.refresh_patch||{};
t('index: no key or value calls anything a portfolio',!/portfolio/i.test(JSON.stringify(ix)));
t('index: the refresh marker publishes a count, never the codes',typeof rp.count==='number'&&rp.codes===undefined&&!/"codes"/.test(JSON.stringify(rp)));
const flagged=(ix.rows||[]).filter((r:any)=>r.full===true).map((r:any)=>r.code).sort();
const fp:any=JSON.parse(fs.readFileSync('full_pages.json','utf8'));
const fpcodes=(Array.isArray(fp)?fp:fp.codes).slice().sort();
t('full rows are exactly the codes full_pages.json names ('+flagged.join(',')+')',flagged.join()===fpcodes.join());
t('full_pages.json is alphabetical, so it cannot read as a portfolio',fpcodes.join()===fpcodes.slice().sort().join()&&fpcodes.length>0);
t('full_pages.json says it is a fact about the site, not about holdings',/fact about the site/i.test(String(fp.meaning||''))&&/not a statement about anyone/i.test(String(fp.meaning||'')));

const mk=fs.readFileSync('mkindex.py','utf8');
t('mkindex: one list drives both the flag and the refresh',/PAGES=full_pages\.codes\(\)/.test(mk)&&/FULL_PAGES=set\(PAGES\)/.test(mk)&&/full=k in FULL_PAGES/.test(mk));
t('mkindex: the codes are not a literal list in the file',!/PAGES\s*=\s*\[/.test(mk)&&!/PORT\s*=\s*\[/.test(mk));
t('mkindex: an empty list is loud and costs no request',/if not PAGES:print\(/.test(mk)&&/elif _gate:en=\{\};ar=\{\}/.test(mk));
t('mkindex: the refresh marker writes a count',/refresh_patch.*count=len\(got\)/.test(mk)&&!/refresh_patch.*codes=/.test(mk));
t('mkindex: nothing in it calls this a portfolio',!/portfolio/i.test(mk));
const loader=fs.readFileSync('full_pages.py','utf8');
t('one loader, and it names no codes itself',/def codes\(\)/.test(loader)&&!/"[A-Z]{4}"/.test(loader));
const egx=fs.readFileSync('egx.py','utf8'),mdata=fs.readFileSync('mkdata.py','utf8'),tv=fs.readFileSync('scripts/tv_gap6.py','utf8');
t('egx: no symbol map literal, symbols come from the same list',!/SYM=\{/.test(egx)&&/page_symbols\(\)/.test(egx)&&/full_pages\.codes\(\)/.test(egx));
t('mkdata: refreshes the full-page rows and names them from the canonical file',/for k in full_pages\.codes\(\)/.test(mdata)&&/company_names\.json/.test(mdata)&&!/NAMES=\{'MASR'/.test(mdata));
t('tv_gap6: its codes come from full_pages.json',/CODES = tuple\(_codes\)/.test(tv)&&!/CODES = \([^)]*"[A-Z]{4}"/.test(tv)&&/full_pages\.codes\(\)/.test(tv));
const fu=fs.readFileSync('scripts/fundamentals.py','utf8');
const rev=(/REVIEWED = \{([^}]*)\}/.exec(fu)||[])[1]||'';
t('fundamentals: the reviewed set keeps all 45 codes and is alphabetical',rev.split(',').length===45&&(rev.match(/"[A-Z0-9]+"/g)||[]).join()===(rev.match(/"[A-Z0-9]+"/g)||[]).slice().sort().join());
const dc=fs.readFileSync('ui2026/DecisionCard.tsx','utf8');
const b5=(/const B5 = \[(.*?)\];/.exec(dc)||[])[1]||'';const b5c=(b5.match(/"[A-Z0-9]+"/g)||[]).map(s=>s.slice(1,-1));
t('DecisionCard: B5 keeps every code it had (85) and all six still render a card',b5c.length===85&&HOLD.every(c=>b5c.includes(c)));
t('DecisionCard: B5 is alphabetical, so the six are not a run',b5c.join()===b5c.slice().sort().join());
const v68=fs.readFileSync('test_v68_guard.mts','utf8');
t('the strip fixture is picked at run time, not typed as the holdings',!/const SY=\['MASR'/.test(v68)&&/_syD/.test(v68));
console.log(`${n-bad} PASS / ${bad} FAIL`);process.exit(bad?1:0);
