import fs from 'fs';
// NAVIGATOR IS PART OF THE BROWSER THIS SUITE PRETENDS TO BE (1 January 2027). Node 21 and later define a global
// `navigator`; Node 20, which card-tests pins, does not, and lightweight-charts reads it at module scope. The suite
// passed here on Node 22 and crashed in CI on Node 20 with "ReferenceError: navigator is not defined", which the
// gate reported as a suite that executed no assertion - a green suite on one node version is not a suite.
if(!(globalThis as any).navigator)(globalThis as any).navigator={userAgent:'node'};  // Node 22 defines it already, and its getter refuses an assignment
(globalThis as any).window={};(globalThis as any).localStorage={getItem:()=>null,setItem(){}};(globalThis as any).fetch=async()=>({ok:false,json:async()=>null});
// chartPolicy moved from Chart.tsx to ChartFull.tsx; the property this suite asserts has not changed.
const {chartPolicy}=await import('./ChartFull');let bad=0;const t=(n:string,c:boolean)=>{console.log((c?'PASS ':'FAIL ')+n);if(!c)bad++};
for(let bits=0;bits<64;bits++){const keys=['sma','vol','rsi','macd','plan','bb'];const raw:any=Object.fromEntries(keys.map((k,i)=>[k,!!(bits&(1<<i))]));const p={entry:10,stop:9,target:12,trail:11};const snap=JSON.stringify(raw);const r=chartPolicy(raw,p,true);t('flagged all remembered/toggled selection states '+bits,!r.t.sma&&!r.t.rsi&&!r.t.macd&&!r.t.plan&&!r.t.bb&&r.t.vol===raw.vol&&Object.values(r.plan).every(x=>x===0));t('normal control state '+bits,chartPolicy(raw,p,false).t===raw&&chartPolicy(raw,p,false).plan===p);t('input state not mutated '+bits,JSON.stringify(raw)===snap);}
// THE TARGET MOVED, THE PROPERTY DID NOT (1 January 2027). chartPolicy lives in ChartFull.tsx now, and this read
// Chart.tsx, so the assertion was about a file the code had left. The property is unchanged: the policy is applied
// before the live and legacy chart render.
const g=fs.readFileSync('guide.tsx','utf8'),i=fs.readFileSync('idx.tsx','utf8'),c=fs.readFileSync('ChartFull.tsx','utf8');t('chart policy applied before live and legacy render',c.indexOf('chartPolicy(rawT, rawPlan, noIndicators)')<c.indexOf('if(failed)return')&&c.includes('<LegacyStockChart rows={rows} n={n} t={t} plan={plan}/>'));t('store noind passed into chart',i.includes('noIndicators={!!s.noind}'));t('hidden plan toggle',i.includes("!s.noind && s.plan && s.plan.entry > 0 && s.plan.tv >= 1 ? tg('plan'"));// THE PROPERTY, NOT THE SENTENCE THAT IMPLEMENTED IT (1 January 2027). This asserted two exact JSX strings; the code now
// withholds the same two sections and prints a sentence saying why instead of returning null, so the strings moved while
// the rule held. The rule is: neither derived component renders unless the same expression carries the noind guard.
{ // Per occurrence, not per line: two components can share one line, and a line-level check let the guard on one of
  // them cover the other. For each element, the guard must be in the same JSX expression that renders it.
  const unguarded = (name: string) => { const out: number[] = []; let i = -1;
    while ((i = g.indexOf('<' + name, i + 1)) !== -1) { const back = g.slice(Math.max(0, i - 200), i);
      const cut = Math.max(back.lastIndexOf('{'), back.lastIndexOf('>'));
      if (!back.slice(cut).includes('!s.noind')) out.push(i); }
    return out; };
  t('derived summary and tech section withheld', unguarded('TrendVerdict').length === 0 && unguarded('DecSum').length === 0, unguarded('TrendVerdict').concat(unguarded('DecSum')).slice(0, 3)); }
t('320px tabs two-column layout',g.includes('@media(max-width:360px)')&&g.includes('grid-template-columns:repeat(2,minmax(0,1fr))'));process.exit(bad?1:0);
