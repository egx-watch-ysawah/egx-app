import fs from'fs';(globalThis as any).window={};(globalThis as any).localStorage={getItem:()=>null};(globalThis as any).fetch=async()=>({ok:false,json:async()=>null});
const G=await import('./valuationGuard');const M=await import('./multiples');const React=(await import('react')).default;const{renderToStaticMarkup}=await import('react-dom/server');const{ClosedValuation,ClosedComparison}=await import('./ui2026/ClosedValuation');
const j=JSON.parse(fs.readFileSync('fairvalue/market_multiple_cards.json','utf8'));let bad=0,n=0;const t=(m:string,c:boolean)=>{n++;console.log((c?'PASS ':'FAIL ')+m);if(!c)bad++};
const codes=[...G.GUARDED_CODES];t('49 guarded codes',codes.length===49);
t('8 chart blocks exactly',[...G.CHART_BLOCKED].sort().join()==='ARAB,CRST,GRCA,HBCO,INEG,KWIN,MOIN,NIPH');
const LEAK=['2.4803','1.5368','0.030','0.00642','8.9','13.7','نطاق تقريبي','مدخلات التقييم محتاجة تأكيد'];
for(const c of codes){const x=G.displayCard(c,j),m=G.displayCard(c,null);
 t(c+' missing DTO: pending, file-unavailable wording, no figure',m.state==='pending'&&/مشكلة مؤقتة/.test(m.sentence)&&m.loading!==true&&!/ملف|file|json/i.test(m.sentence)&&!/\d/.test(m.sentence));
 
 t(c+' no state other than UTOP market_multiple',c==='UTOP'||x.state!=='market_multiple');
 t(c+' never shows legacy leak text',!LEAK.some(l=>x.sentence.includes(l)));
 const r=j.rows[c];if(!r)t(c+' no-row sentence is the grounded one',x.sentence===G.noRowSentence(c)&&x.state==='pending');
 else if(r.state==='hold_only')t(c+' hold sentence = frozen DTO sentence verbatim',x.sentence===r.sentence_ar);
 else if(c!=='UTOP')t(c+' nonpilot market_multiple shows scope reason, not its figure',x.sentence===G.scopeReason);
 const d={code:c,name_ar:'x',price:9,headline_ar:'LEAK',lines_ar:['LEAK'],range:{low:1,high:2}};const s=JSON.stringify(G.safeLegacy(d));
 t(c+' safeLegacy: complete, no range, no old text',!s.includes('LEAK')&&G.safeLegacy(d).range===null&&!!G.safeLegacy(d).headline_ar);
 if(c!=='UTOP'){const raw={code:c,price:20,headline_ar:'LEAK',lines_ar:['LEAK'],range:{low:1,high:2},multiples:{base:.03}};for(const f of ['fillTemplatePb','repricePb','applyTemplatePb','applyMultiplePb'] as const){const fn:any=(M as any)[f];if(!fn)continue;let out:any;try{out=await fn(c==='x'?raw:raw,{templated:true,fields:{}},{status:'normal',close:20,date:'2026-11-30'},{});}catch(e){out={err:1}}t(c+' '+f+' returns no old text/null',out!==null&&!JSON.stringify(out).includes('LEAK'));}}
}

const FL='ARAB CRST DTPP EALR EASB EOSB GRCA GSSC HBCO KWIN MAAL MOIN NARE NIPH OCPH SCFM'.split(' ');
for(const c of FL){const dd=JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/'+c+'.json','utf8'));const h=renderToStaticMarkup(React.createElement(ClosedValuation,{code:c,price:dd.price,date:'2026-11-30',flagged:true}));
 t(c+' flagged: close-specific warning, price marked (قيد التأكيد), no range/bar/peers/old price line',h.includes('محتاج تأكيد')&&h.includes('(قيد التأكيد)')&&!h.includes('dc-rg')&&!h.includes('dc-bar')&&!h.includes('dc-det')&&!LEAK.some(l=>h.includes(l)));
 const n=renderToStaticMarkup(React.createElement(ClosedValuation,{code:c,price:dd.price,date:'2026-11-30',flagged:false}));t(c+' unflagged: no (قيد التأكيد) marker',!n.includes('قيد التأكيد'));}
{const h=renderToStaticMarkup(React.createElement(ClosedValuation,{code:'INFI',price:3.5,date:'2026-11-30'}));t('INFI hold card keeps price line + approved footer, no peer list',h.includes('dc-px')&&h.includes('قراءة تحليلية')&&!h.includes('dc-det'));}
{const m=G.displayCard('UTOP',j).members||[];const u=G.displayCard('UTOP',j).unnamed||0;t('UTOP comparison: all 5 named after verified normalization, no unnamed, no tickers',m.length+u===5&&u===0&&m.every((x:string)=>/[\u0600-\u06FF]/.test(x)&&!/^[A-Z]{3,5}$/.test(x)));}

{const D=await import('./ui2026/DecisionCard');const R=await import('./ui2026/RangeCard');const P=await import('./ui2026/Peers');const F=await import('./ui2026/FairSix');
 for(const c of codes){const d={code:c,price:20,headline_ar:'LEAK-X',lines_ar:['LEAK-X'],method_ar:'LEAK-X',confidence_ar:'LEAK-X',range:{low:1,high:2,base:1.5},peers:['LEAK-X'],hold_flagged:false};
  for(const [n,el] of [['Final6',React.createElement(D.Final6,{d,close:20,date:'2026-11-30'})],['DecisionCard',React.createElement(D.DecisionCard,{code:c,close:20,date:'2026-11-30'})],['RangeLine',React.createElement(R.RangeLine,{code:c,d})],['Peers',React.createElement(P.Peers,{code:c})],['FairInline',React.createElement(F.FairInline,{code:c})]] as any){let h='';try{h=renderToStaticMarkup(el)}catch(e){h='THROW'}
   t(c+' raw consumer '+n+': no leak, no range/bar, no throw',h!=='THROW'&&!h.includes('LEAK-X')&&!h.includes('dc-rg')&&!h.includes('dc-bar'));}}}
{const fs2=await import('fs');const b=fs2.readFileSync('build.mjs','utf8');t('build.mjs asserts the DTO source and dist artifact',/Required fairvalue\/market_multiple_cards.json is missing/.test(b)&&/Build artifact missing/.test(b)&&b.includes('gen_names.mjs'));
 const cm=renderToStaticMarkup(React.createElement(ClosedComparison,{code:'UTOP'}));t('comparison tab carries the shared theme style (light-theme safe)',cm.includes('[data-theme=light]')&&cm.includes('closed-card'));
 t('names come from generated canonical file, not an inline dict',!/const NAMES:Record/.test(fs2.readFileSync('valuationGuard.ts','utf8')));}
t('countAr grammar 1/2/3/10/11',G.countAr(1)==='شركة'&&G.countAr(2)==='شركتين'&&G.countAr(3)==='3 شركات'&&G.countAr(10)==='10 شركات'&&G.countAr(11)==='11 شركة');t('loading state is not the failure/empty text',G.displayCard('UTOP',undefined as any).loading===true&&G.displayCard('UTOP',null).loading!==true);
t('resolver: AMPI checked mapping (Novida), former name never shown',G.resolveName('AMPI','المؤشر للبرمجة')==='نوفيدا للاستثمار والتكنولوجيا'&&G.resolveName('AMPI','المعاشر باي سابقا')==='نوفيدا للاستثمار والتكنولوجيا'&&G.resolveName('IDRE','الإسماعيلية الجديدة (EGX70)')==='الإسماعيلية الجديدة للتطوير والتنمية العمرانية'&&G.resolveName('TYCN','تايكون انفستمنتس هولدنج')==='تايكون إنفستمنتس هولدنج'&&G.resolveName('ZZZZ')==='ZZZZ');
for(const c of codes){const x=G.displayCard(c,j,'X سابقا');t(c+' title never carries DTO suffix or former-name text',!/سابق|EGX\s*\d+/.test(x.name));}
const none=Object.keys(j.rows);t('null-valued DTO closed card renders',renderToStaticMarkup(React.createElement(ClosedValuation,{code:'UTOP'})).includes('closed-card'));
const h=renderToStaticMarkup(React.createElement(ClosedValuation,{code:'AFMC',price:140.37,date:'30/11'}));t('footer is the approved line',h.includes('دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك.'));t('no experimental label',!h.includes('تجريبي'));t('missing DTO keeps page price+date',h.includes('140.37')&&h.includes('30/11'));
const cmp=renderToStaticMarkup(React.createElement(ClosedComparison,{code:'AFMC'}));t('comparison card has no multiples',!/\d+\.\d{2}/.test(cmp));
const poison=JSON.parse(JSON.stringify(j));Object.defineProperty(poison.rows.UTOP,'research',{get(){throw Error('research read')}});t('research never read',G.displayCard('UTOP',poison).state==='market_multiple');
poison.rows.UTOP.display.figure.display=false;t('display:false blocks UTOP valuation',G.displayCard('UTOP',poison).state==='pending');

for(const c of ['ACAMD','AALR','AMPI','LUTS','AFMC']){const x=G.displayCard(c,j);const leg=await M.applyMultiplePb(c,{code:c,price:12.3,headline_ar:'السعر العادل 99',lines_ar:['نطاق تقريبي 1-2'],fair_low:1,fair_high:2});
 t('null-m fallback '+c+': served row is display-only (no study/provenance/_full payload)',!/study_value|value_full|provenance|derivation|caveats|research/.test(JSON.stringify(j.rows[c])));
 t('null-m fallback '+c+': never state market_multiple',x.state!=='market_multiple');
 t('null-m fallback '+c+': legacy path returns safeLegacy, no price/range/headline',leg.price===null&&leg.lines_ar.length===0&&!/99|نطاق/.test(JSON.stringify(leg)));
 t('null-m fallback '+c+': card sentence has no legacy leak',!LEAK.some(l=>x.sentence.includes(l)));}
t('served DTO has no study_value/study_value_note anywhere',!/study_value|value_full|"provenance"|"derivation"|"caveats"|"filing"/.test(JSON.stringify(j)));
t('served UTOP figure has only value+period_display_ar',Object.keys(j.rows.UTOP.display.figure).sort().join()==='period_display_ar,value');
t('PHGC no-row: sourced date-bound label, label only, no figure',/25 نوفمبر 2026/.test(G.noRowSentence('PHGC'))&&!/legacy|مفيش قوائم 9 شهور/.test(G.noRowSentence('PHGC'))&&G.displayCard('PHGC',j).sentence===G.noRowSentence('PHGC')&&G.displayCard('PHGC',j).state==='pending'&&!G.displayCard('PHGC',j).close);

t('rejected name patterns never resolve',['EGX70','سابقا','المعاشر باي','المؤشر للبرمجة'].every(p=>!Object.values(G.NAMES_FOR_TEST||{}).some((v:any)=>v.includes(p)))&&G.resolveName('ZZZZ','x (EGX70)')==='ZZZZ'&&G.resolveName('ZZZZ','x سابقا')==='ZZZZ');
t('ARAB/ZEOT/SDTI checked names',G.resolveName('ARAB')==='المطورون العرب القابضة'&&G.resolveName('ZEOT')==='الزيوت المستخلصة ومنتجاتها'&&G.resolveName('SDTI')==='شارم دريمز للاستثمار السياحى');
t('PHGC short: dated (25 and 24 Nov), 40k, no 15-day claim; full detail keeps 15-day with its basis',(()=>{const u=G.unShort('PHGC');return !!u&&/25 نوفمبر 2026/.test(u.short)&&/24 نوفمبر 2026/.test(u.short)&&/40 ألف/.test(u.short)&&!/15/.test(u.short)&&/15 يوم من تاريخ انتهاء المهلة الممنوحة/.test(u.full)&&u.full===G.noRowSentence('PHGC')})());
t('unShort only for PHGC and SCFM',['UTOP','AFMC','ARAB'].every(c=>G.unShort(c)===null)&&!!G.unShort('SCFM'));
t('SCFM v18v: short + full with archive read date, legacy reason never shown',(()=>{const u=G.unShort('SCFM');return !!u&&/30 سبتمبر 2026/.test(u.short)&&/1 ديسمبر 2026/.test(u.full)&&/15 نوفمبر 2026/.test(u.full)&&!/مفيش قوائم 9 شهور/.test(u.short+u.full)&&u.full===G.noRowSentence('SCFM')})());

// ---- v57 replacement coverage (documented in V57_REPLACEMENT_MAP.md) ----
const realFetch=(globalThis as any).fetch;let SI:any={schema:2,rows:{AFMC:{status:'flagged'}}};
(globalThis as any).fetch=async(u:string)=>String(u).startsWith('store/index.json')?{ok:true,json:async()=>SI}:{ok:false,json:async()=>null};
const pg={code:'AFMC',price:12.3,headline_ar:'السعر العادل 99',lines_ar:['نطاق تقريبي 1-2']};
const r1=await M.applyTemplatePb('AFMC',pg);SI={schema:2,rows:{AFMC:{status:'normal'}}};const r2=await M.applyTemplatePb('AFMC',pg);SI={schema:2,rows:{AFMC:{status:'flagged'}}};const r3=await M.applyTemplatePb('AFMC',pg);
t('store flag recomputed each call: flagged -> hold_flagged',r1.hold_flagged===true);
t('store flag clears when the row normalizes (no sticky/cache)',r2.hold_flagged===undefined);
t('store flag returns when the row flags again',r3.hold_flagged===true);
t('flag does not unlock anything: normal row is still safeLegacy (no price/range)',r2.price===null&&r2.lines_ar.length===0);
(globalThis as any).fetch=realFetch;
const ucard=G.displayCard('UTOP',j),acard=G.displayCard('AFMC',j);
t('renderer control ALLOWED: UTOP shows market_multiple with the approved sentence',ucard.state==='market_multiple'&&ucard.sentence===j.rows.UTOP.sentence_ar);
t('renderer control DENIED: AFMC (DTO state market_multiple) is pending with the scope reason',j.rows.AFMC.state==='market_multiple'&&acard.state==='pending'&&acard.sentence===G.scopeReason);
t('denied for every non-UTOP code that the DTO labels market_multiple',Object.keys(j.rows).filter((c:string)=>c!=='UTOP'&&j.rows[c].state==='market_multiple').every((c:string)=>G.displayCard(c,j).state==='pending'));
{const s=ucard.sentence,ix=['السعر','ربحية السهم','المصدر:','الحساب:','الربع الثالث','الشركات المقارنة'].map((k:string)=>s.indexOf(k));
t('UTOP sentence order: price, EPS, source, calculation, Q3 loss, peers',ix.every((v:number)=>v>=0)&&ix.every((v:number,i:number)=>i===0||v>ix[i-1]));
t('UTOP sentence: Q3 loss disclosed, no legacy pound range / bar wording',/709,717/.test(s)&&!/نطاق|بين .* و.* جنيه|شريط|مدى/.test(s));}
t('guide.tsx has no hard-coded stale close date',!/إقفال 26 نوفمبر/.test(fs.readFileSync('guide.tsx','utf8')));

{const TK=await import('./ticker');const idxj=JSON.parse(fs.readFileSync('idx/index.json','utf8'));const ir=Array.isArray(idxj)?idxj:idxj.rows;const SY=['MASR','BONY','HRHO','UNIP','PHAR','ORHD'];
const cs=TK.closedStrip(ir,SY)!;const iso=(l:string)=>l;
t('strip: label date equals the date of every strip row (not the modal date of the whole index)',!!cs&&cs.items.length>0&&cs.items.every((i:any)=>ir.find((r:any)=>r.code===i.k).date===cs.date)&&cs.label==='إقفال '+cs.date.slice(8,10)+'/'+cs.date.slice(5,7));
t('strip: real data, whole index mostly 26-Nov but strip symbols 30-Nov -> strip label is 30/11 (agrees with page header close)',cs.label==='إقفال 30/11'&&ir.filter((r:any)=>r.date==='2026-11-26').length>ir.filter((r:any)=>r.date==='2026-11-30').length);
const mix=ir.map((r:any)=>r.code==='BONY'?{...r,date:'2026-11-26'}:r);const cm=TK.closedStrip(mix,SY)!;
t('strip: a symbol with another date is dropped, never shown under the wrong label',cm.label==='إقفال 30/11'&&!cm.items.some((i:any)=>i.k==='BONY'));
t('strip: no usable dates -> no strip',TK.closedStrip([{code:'MASR',price:1}],SY)===null);
const tsrc=fs.readFileSync('ticker.tsx','utf8');
t('strip: aria-label, title and visible text all come from the same closeLbl',/aria-label=\{'شريط الأسهم، ' \+ \(closeLbl/.test(tsrc)&&/title=\{closeLbl \? closeLbl/.test(tsrc)&&/\{closeLbl \|\| dm/.test(tsrc));}
console.log(`${n-bad} PASS / ${bad} FAIL`);process.exit(bad?1:0);
