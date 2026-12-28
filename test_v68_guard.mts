import fs from'fs';(globalThis as any).window={};(globalThis as any).localStorage={getItem:()=>null};(globalThis as any).fetch=async()=>({ok:false,json:async()=>null});
const G=await import('./valuationGuard');const CN=await import('./canonicalNames');const M=await import('./multiples');const React=(await import('react')).default;const{renderToStaticMarkup}=await import('react-dom/server');const{ClosedValuation,ClosedComparison}=await import('./ui2026/ClosedValuation');
const j=JSON.parse(fs.readFileSync('fairvalue/market_multiple_cards.json','utf8'));let bad=0,n=0;const t=(m:string,c:boolean)=>{n++;console.log((c?'PASS ':'FAIL ')+m);if(!c)bad++};
const codes=[...G.GUARDED_CODES];t('47 guarded codes',codes.length===47);
t('8 chart blocks exactly',[...G.CHART_BLOCKED].sort().join()==='ARAB,CRST,GRCA,HBCO,INEG,KWIN,MOIN,NIPH');
const LEAK=['2.4803','1.5368','0.030','0.00642','8.9','13.7','نطاق تقريبي','مدخلات التقييم محتاجة تأكيد'];
for(const c of codes){const x=G.displayCard(c,j),m=G.displayCard(c,null);
 t(c+' missing DTO: pending, file-unavailable wording, no figure',m.state==='pending'&&/مشكلة مؤقتة/.test(m.sentence)&&m.loading!==true&&!/ملف|file|json/i.test(m.sentence)&&!/\d/.test(m.sentence));
 
 t(c+' no state other than UTOP market_multiple',c==='UTOP'||x.state!=='market_multiple');
 t(c+' never shows legacy leak text',!LEAK.some(l=>new RegExp('(?<![\\d.])'+l.replace(/\./g,'\\.')+'(?![\\d])').test(x.sentence)));
 const r=j.rows[c];if(!r)t(c+' no-row sentence is the grounded one',x.sentence===G.noRowSentence(c)&&x.state==='pending');
 else if(r.state==='hold_only')t(c+' hold sentence = frozen DTO sentence verbatim',x.sentence===r.sentence_ar);
 else if(c!=='UTOP'){const held=(CN as any).STATUS_LABELS[c];t(c+' nonpilot market_multiple shows its recorded reason or the scope reason, not its figure',x.sentence===(held||(r.sentence_ar||'').trim()||G.scopeReason));}
 const d={code:c,name_ar:'x',price:9,headline_ar:'LEAK',lines_ar:['LEAK'],range:{low:1,high:2}};const s=JSON.stringify(G.safeLegacy(d));
 t(c+' safeLegacy: complete, no range, no old text',!s.includes('LEAK')&&G.safeLegacy(d).range===null&&!!G.safeLegacy(d).headline_ar);
 if(c!=='UTOP'){const raw={code:c,price:20,headline_ar:'LEAK',lines_ar:['LEAK'],range:{low:1,high:2},multiples:{base:.03}};for(const f of ['fillTemplatePb','repricePb','applyTemplatePb','applyMultiplePb'] as const){const fn:any=(M as any)[f];if(!fn)continue;let out:any;try{out=await fn(c==='x'?raw:raw,{templated:true,fields:{}},{status:'normal',close:20,date:'2026-11-30'},{});}catch(e){out={err:1}}t(c+' '+f+' returns no old text/null',out!==null&&!JSON.stringify(out).includes('LEAK'));}}
}

// A sentence that lives in two places drifts: the status_projection label is what a reader sees while the pb card loads or if its read fails, and the card's own no_range_reason_ar is what they see once it arrives. Two different sentences for one card is how a page says one thing and then another, so the build fails when they part. Added 11 Dec 2026 with the MAAL change (displayCard reads the card's own sentence when there is no DTO row).
{const SP=(JSON.parse(fs.readFileSync('status_projection.json','utf8')) as any).status_projection||{};let drift=0,pairs=0;
 for(const c of Object.keys(SP)){let p:any=null;try{p=JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/'+c+'.json','utf8'))}catch(e){continue}
  const own=p&&typeof p.no_range_reason_ar==='string'?p.no_range_reason_ar.trim():'';const lab=typeof SP[c].label_ar==='string'?SP[c].label_ar.trim():'';
  if(!own||!lab)continue;pairs++;if(own!==lab){drift++;console.log('FAIL '+c+': the status_projection label and the card sentence say different things');}}
 t('every label that also sits on a card says the same words ('+pairs+' pairs)',drift===0&&pairs>=2);}
const FL='ARAB CRST DTPP EALR EASB EOSB GRCA GSSC HBCO KWIN MAAL MOIN NARE NIPH OCPH SCFM'.split(' ');
for(const c of FL){const dd=JSON.parse(fs.readFileSync('studies_rest/studies_rest/pb/'+c+'.json','utf8'));const h=renderToStaticMarkup(React.createElement(ClosedValuation,{code:c,price:dd.price,date:'2026-11-30',flagged:true}));
 const lab=(CN as any).STATUS_LABELS[c];t(c+' flagged: close-specific warning or recorded reason, price marked (قيد التأكيد), no range/bar/peers/old price line',(lab?h.includes(lab.slice(0,40)):h.includes('محتاج تأكيد'))&&h.includes('(قيد التأكيد)')&&!h.includes('dc-rg')&&!h.includes('dc-bar')&&!h.includes('dc-det')&&!LEAK.some(l=>h.includes(l)));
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

// This assertion used to pin safeLegacy for the legacy path. The pilot showed that path is what ClosedValuation
// renders published cards through, so a guarded non-pilot code now keeps the served card it was handed - blanking it
// there withdrew nine released valuations on the live site for about twenty minutes on 24 December 2026. The guard
// still stops the draw-time computation on the template surface, and that half is asserted too: a rewrite that dropped
// it would be a loosening, not a fix.
for(const c of ['ACAMD','AALR','AMPI','LUTS','AFMC']){const x=G.displayCard(c,j);
 const inp={code:c,price:12.3,headline_ar:'السعر العادل 99',lines_ar:['نطاق تقريبي 1-2'],fair_low:1,fair_high:2};
 const leg=await M.applyMultiplePb(c,inp);
 const tpl=await M.applyTemplatePb(c,{code:c,price:12.3,headline_ar:'السعر العادل 99',lines_ar:['نطاق تقريبي 1-2'],fair_low:1,fair_high:2});
 t('null-m fallback '+c+': served row is display-only (no study/provenance/_full payload)',!/study_value|value_full|provenance|derivation|caveats|research/.test(JSON.stringify(j.rows[c])));
 t('null-m fallback '+c+': never state market_multiple',x.state!=='market_multiple');
 t('null-m fallback '+c+': the card path returns the served object unchanged, nothing added',leg===inp||JSON.stringify(leg)===JSON.stringify(inp));
 t('null-m fallback '+c+': the template surface still returns safeLegacy, no price/range/headline',!!tpl&&tpl.price===null&&(tpl.lines_ar||[]).length===0&&tpl.hold_valuation===true&&!/99|نطاق/.test(JSON.stringify(tpl)));
 t('null-m fallback '+c+': card sentence has no legacy leak',!LEAK.some(l=>new RegExp('(?<![\\d.])'+l.replace(/\./g,'\\.')+'(?![\\d])').test(x.sentence)));}
t('served DTO has no study_value/study_value_note anywhere',!/study_value|value_full|"provenance"|"derivation"|"caveats"|"filing"/.test(JSON.stringify(j)));
t('UTOP period label is not printed twice: its sentence already carries it',G.periodLine(G.displayCard('UTOP',j).sentence,G.displayCard('UTOP',j).period)===''&&G.displayCard('UTOP',j).sentence.includes(G.displayCard('UTOP',j).period));
t('the period label still prints for a card whose sentence does not carry it',G.periodLine('السعر 3.86 جنيه، والقيمة الدفترية 16.67.','لفترة 9 شهور 2026 معدل سنوي')==='لفترة 9 شهور 2026 معدل سنوي'&&G.periodLine('x','  ')=== ''&&G.periodLine(undefined,'لفترة 9 شهور 2026 معدل سنوي')==='لفترة 9 شهور 2026 معدل سنوي');
t('the period label renders as its own block, never as a bare inline <small> that can run into the footer',(function(){const src=fs.readFileSync('ui2026/ClosedValuation.tsx','utf8');return src.includes('<p><small>{_pl}</small></p>')&&!src.includes('<small>{d.period}</small>')})());
t('served UTOP figure has only value+period_display_ar',Object.keys(j.rows.UTOP.display.figure).sort().join()==='period_display_ar,value');
t('PHGC no-row: sourced date-bound label, label only, no figure',/25 نوفمبر 2026/.test(G.noRowSentence('PHGC'))&&!/legacy|مفيش قوائم 9 شهور/.test(G.noRowSentence('PHGC'))&&G.displayCard('PHGC',j).sentence===G.noRowSentence('PHGC')&&G.displayCard('PHGC',j).state==='pending'&&!G.displayCard('PHGC',j).close);

t('rejected name patterns never resolve',['EGX70','سابقا','المعاشر باي','المؤشر للبرمجة'].every(p=>!Object.values(G.NAMES_FOR_TEST||{}).some((v:any)=>v.includes(p)))&&G.resolveName('ZZZZ','x (EGX70)')==='ZZZZ'&&G.resolveName('ZZZZ','x سابقا')==='ZZZZ');
t('ARAB/ZEOT/SDTI checked names',G.resolveName('ARAB')==='المطورون العرب القابضة'&&G.resolveName('ZEOT')==='الزيوت المستخلصة ومنتجاتها'&&G.resolveName('SDTI')==='شارم دريمز للاستثمار السياحى');
t('PHGC short: dated (25 and 24 Nov), 40k, no 15-day claim; full detail keeps 15-day with its basis',(()=>{const u=G.unShort('PHGC');return !!u&&/25 نوفمبر 2026/.test(u.short)&&/24 نوفمبر 2026/.test(u.short)&&/40 ألف/.test(u.short)&&!/15/.test(u.short)&&/15 يوم من تاريخ انتهاء المهلة الممنوحة/.test(u.full)&&u.full===G.noRowSentence('PHGC')})());
t('short form only where one is recorded: none for UTOP and AFMC; one for PHGC, SCFM, MOIN and the seven labels added 11 Dec',['UTOP','AFMC'].every(c=>G.unShort(c)===null)&&!!G.unShort('SCFM')&&['ARAB','GRCA','GSSC','DTPP','HBCO','INEG','MAAL','MOIN'].every(c=>{const u=G.unShort(c);return !!u&&typeof u.short==='string'&&u.short.length>20&&u.full===G.noRowSentence(c)}));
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
t('renderer control DENIED: AFMC (DTO state market_multiple) is pending with its own recorded sentence',j.rows.AFMC.state==='market_multiple'&&acard.state==='pending'&&acard.sentence===j.rows.AFMC.sentence_ar);
t('denied for every non-UTOP code that the DTO labels market_multiple',Object.keys(j.rows).filter((c:string)=>c!=='UTOP'&&j.rows[c].state==='market_multiple').every((c:string)=>G.displayCard(c,j).state==='pending'));
{const s=ucard.sentence,ix=['السعر','ربحية السهم','المصدر:','الحساب:','الربع الثالث','الشركات المقارنة'].map((k:string)=>s.indexOf(k));
t('UTOP sentence order: price, EPS, source, calculation, Q3 loss, peers',ix.every((v:number)=>v>=0)&&ix.every((v:number,i:number)=>i===0||v>ix[i-1]));
t('UTOP sentence: Q3 loss disclosed, no legacy pound range / bar wording',/709,717/.test(s)&&!/نطاق|بين .* و.* جنيه|شريط|مدى/.test(s));}
t('guide.tsx has no hard-coded stale close date',!/إقفال 26 نوفمبر/.test(fs.readFileSync('guide.tsx','utf8')));

{const TK=await import('./ticker');const idxj=JSON.parse(fs.readFileSync('idx/index.json','utf8'));const ir=Array.isArray(idxj)?idxj:idxj.rows;// The strip fixture is picked from the index at run time: a typed six-code literal here is a holdings list in a public file,
// and this suite only needs six rows that share one session date that is not the index's modal date.
const _cnt=(d:string)=>ir.filter((r:any)=>r.date===d).length;const _dates:string[]=[...new Set<string>(ir.map((r:any)=>r.date).filter(Boolean))];
const _syD=_dates.filter((d:string)=>_cnt(d)>=6).sort((a:string,b:string)=>_cnt(a)-_cnt(b))[0];const SY:string[]=ir.filter((r:any)=>r.date===_syD).map((r:any)=>r.code).slice(0,6);
const cs=TK.closedStrip(ir,SY)!;const iso=(l:string)=>l;
t('strip: label date equals the date of every strip row (not the modal date of the whole index)',!!cs&&cs.items.length>0&&cs.items.every((i:any)=>ir.find((r:any)=>r.code===i.k).date===cs.date)&&cs.label==='إقفال '+cs.date.slice(8,10)+'/'+cs.date.slice(5,7));
const syD=SY.map(k=>{const r=ir.find((r:any)=>r.code===k);return r&&r.date;});const syC=syD.every(d=>d&&d===syD[0])?syD[0]:null;
const ns=ir.filter((r:any)=>SY.indexOf(r.code)<0);const ncnt=(d:string)=>ns.filter((r:any)=>r.date===d).length;
const modal=ns.reduce((a:any,b:any)=>ncnt(b.date)>ncnt(a.date)?b:a,ns[0]);
t('strip: real data, strip symbols share one session date != the modal index date -> strip label follows the strip symbols (agrees with page header close)',!!syC&&cs.label==='إقفال '+syC.slice(8,10)+'/'+syC.slice(5,7)&&!!modal&&modal.date!==syC&&ncnt(modal.date)>ir.filter((r:any)=>r.date===syC).length);
const offD=syC==='2026-11-26'?'2026-11-25':'2026-11-26';
const mix=ir.map((r:any)=>r.code===SY[0]?{...r,date:offD}:r);const cm=TK.closedStrip(mix,SY)!;
t('strip: a symbol with another date is dropped, never shown under the wrong label',!!syC&&cm.label==='إقفال '+syC.slice(8,10)+'/'+syC.slice(5,7)&&!cm.items.some((i:any)=>i.k===SY[0]));
t('strip: no usable dates -> no strip',TK.closedStrip([{code:SY[0],price:1}],SY)===null);
const tsrc=fs.readFileSync('ticker.tsx','utf8');
t('strip: aria-label, title and visible text all come from the same closeLbl',/aria-label=\{'شريط الأسهم، ' \+ \(closeLbl/.test(tsrc)&&/title=\{closeLbl \? closeLbl/.test(tsrc)&&/\{closeLbl \|\| dm/.test(tsrc));}
// v68h hotfix: no trailing automatic P/E beside a hold card; fiscal-year period label.
{const G:any=await import('./valuationGuard.ts');const fs3=await import('fs');
const rows:any=j.rows;const holdCodes=Object.keys(rows).filter(c=>rows[c].state==='hold_only');
t('hotfix: DTO has hold_only codes incl. ACAMD and NIPH',holdCodes.includes('ACAMD')&&holdCodes.includes('NIPH')&&holdCodes.length>=2);
t('hotfix: P/E hidden for EVERY hold_only code (guard state, no list)',holdCodes.every(c=>G.hidePE(c,j)===true));
t('hotfix: P/E shown for UTOP (market_multiple, allowed)',G.hidePE('UTOP',j)===false);
const mm=Object.keys(rows).filter(c=>rows[c].state==='market_multiple'&&c!=='UTOP');
t('hotfix: market_multiple guarded codes are NOT hidden (MOED etc., '+mm.length+' codes)',mm.length>0&&mm.every(c=>G.hidePE(c,j)===false));
t('hotfix: unguarded codes are never touched (HRHO COMI TMGH ABUK)',['HRHO','COMI','TMGH','ABUK'].every(c=>!G.guarded(c)&&G.hidePE(c,j)===false));
t('hotfix: loading state hides only for guarded codes',G.hidePE('ACAMD',undefined)===true&&G.hidePE('HRHO',undefined)===false&&G.hidePE('ACAMD',null)===true&&G.hidePE('HRHO',null)===false);
const ix=fs3.readFileSync('idx.tsx','utf8');
t('hotfix: idx AutoFin gets the code, filters the pe card and the pe sentence by noPE',/useHidePE\(code \|\| ''\)/.test(ix)&&/k => !\(noPE && \(k === 'pe' \|\| k === 'pb'\)\)/.test(ix)&&/dv\.pb != null && !noPE/.test(ix)&&(ix.match(/code=\{code\} \/>/g)||[]).length>=4&&/dv\.pe != null && !noPE/.test(ix)&&(ix.match(/<AutoFin f=\{f\} code=\{code\} \/>/g)||[]).length===2);
const W='الربع الأول من السنة المالية 2026/2027 (يوليو–سبتمبر 2026)';
t('hotfix: 2027-Q1 reads the reviewer wording for verified June-year-end codes',['NIPH','MOED','CSAG','PRCL','niph'].every(c=>G.periodAr('2027-Q1',c)===W));
t('hotfix: unverified or missing code keeps the raw label',G.periodAr('2027-Q1','HRHO')==='2027-Q1'&&G.periodAr('2027-Q1')==='2027-Q1'&&G.periodAr('2027-Q1','')==='2027-Q1');
t('hotfix: other period labels pass through unchanged',['2026-Q1','2026-Q2','2026-Q3','2026-Q4','','x'].every(p=>['NIPH','HRHO'].every(c=>G.periodAr(p,c)===p)));
t('hotfix: idx routes all three period labels through periodAr, no raw f.period left',(ix.match(/periodAr\(f\.period, code\)/g)||[]).length===3&&!/\{f\.period\}/.test(ix));
const fd=JSON.parse(fs3.readFileSync('dist/fundamentals.json','utf8')).stocks;const fy=Object.keys(fd).filter(c=>fd[c].period==='2027-Q1').sort();
t('hotfix: every code showing 2027-Q1 is in the verified June-year-end set (found: '+fy.join(',')+')',fy.length>=1&&fy.every(c=>G.JUNE_YE.has(c)));}
// Served DTO: no multiple may sit in a publicly readable sentence the guard never renders.
{const rows:any[]=Array.isArray(j.rows)?j.rows:Object.values(j.rows);
const leak=rows.filter((r:any)=>r.code!=='UTOP'&&r.state==='market_multiple'&&String(r.sentence_ar||'').trim()===''&&!(CN as any).STATUS_LABELS[r.code]&&!['ZEOT'].includes(r.code)).map((r:any)=>r.code);
t('served DTO: every non-UTOP market_multiple row carries its own sentence or a label ('+leak.join(',')+')',leak.length===0);
const mult=rows.filter((r:any)=>/[0-9\u0660-\u0669][0-9.,\u066b\u066c]*\s*مرة/.test(String(r.sentence_ar||''))&&r.code!=='UTOP').map((r:any)=>r.code);
t('served DTO: no sentence outside UTOP contains a number followed by مرة ('+mult.join(',')+')',mult.length===0);
const all=rows.filter((r:any)=>/[0-9\u0660-\u0669][0-9.,\u066b\u066c]*\s*مرة/.test(String(r.sentence_ar||'')));
t('served DTO: the only record with a multiple pattern is UTOP',all.length===1&&all[0].code==='UTOP');}
// Removal of 30 non-trading codes (Youssef, 1 Dec 2026): 277 to 247 by REMOVED_CODES, 232 after the data-side deletions in the final universe.json. The last five are the USD no-trade rule: SEIGA SAIB NDRL GPPL SPHT.
{const R:any=await import('./removedCodes.ts');const fs4=await import('fs');
const LIST='ALXD ANCC CID DCCC EEP EFAC EGS65101C015 EGS65621C012 EGS65861C014 EGS72L31C011 EGS73M81C012 EGWA ELAB ENPI GEOS HDST KNGC PMSC SINA TOUR YAYT EPPK GROV OCAP SEIGA SAIB NDRL GPPL SPHT'.split(' ');
t('removal: removed set is exactly the 29 codes of the list (MLIC re-added 3 Dec 2026, first trading day)',R.REMOVED_CODES.size===29&&LIST.length===29&&!R.REMOVED_CODES.has('MLIC')&&LIST.every((c:string)=>R.REMOVED_CODES.has(c)));
t('removal: isRemoved true for every listed code, any case, plus the old aliases SIDC and EEPM',LIST.every((c:string)=>R.isRemoved(c)&&R.isRemoved(c.toLowerCase()))&&R.isRemoved('SIDC')&&R.isRemoved('EEPM'));
const uni=JSON.parse(fs4.readFileSync('universe.json','utf8'));const allU=[...uni.egx30,...uni.egx70,...uni.others].map((x:string)=>String(x).toUpperCase());
const keep=allU.filter((c:string)=>!R.isRemoved(c));
t('removal: universe minus removed is 228 codes ('+keep.length+', MLIC back in, NAPR MEGM FERC FCMD TRTO out)',keep.length===228);
t('removal: no live code is caught (all 228 pass isRemoved=false; ORHD UTOP NBCC HRHO)',keep.every((c:string)=>!R.isRemoved(c))&&['ORHD','UTOP','NBCC','HRHO','MCKX'].every(c=>!R.isRemoved(c)));
const dc=fs4.readFileSync('ui2026/DecisionCard.tsx','utf8'),fsx=fs4.readFileSync('ui2026/FairSix.tsx','utf8'),ot=fs4.readFileSync('others.tsx','utf8');
const has=(src:string,c:string)=>new RegExp('(?<![A-Za-z0-9])'+c+'(?![A-Za-z0-9])').test(src);
t('removal: DecisionCard.tsx lists contain none of the 25 ('+LIST.filter((c:string)=>has(dc,c)).join(',')+')',LIST.every((c:string)=>!has(dc,c)));
t('removal: FairSix.tsx lists contain none of the 25 ('+LIST.filter((c:string)=>has(fsx,c)).join(',')+')',LIST.every((c:string)=>!has(fsx,c)));
t('removal: others.tsx NMO has none of the 25 and keeps 8 live names (ORHD NMIN NBCC ...)',LIST.every((c:string)=>!has(ot,c))&&(()=>{const m=/const NMO: Record<string, string> = (\{.*\});/.exec(ot);return !!m&&Object.keys(JSON.parse(m[1])).length===8&&'ORHD' in JSON.parse(m[1])})());
const ixs=fs4.readFileSync('idx.tsx','utf8');
t('removal: IdxStock shows the reviewer not-found wording for a removed code before loading anything',/if \(isRemoved\(kc\)\) return <div[^>]*data-not-found="1">.*الصفحة دي مش موجودة.*اللينك ده قديم أو الصفحة اتشالت./.test(ixs)&&ixs.indexOf('isRemoved(kc)')<ixs.indexOf('return <IdxStockInner key={kc} />'));}
console.log(`${n-bad} PASS / ${bad} FAIL`);process.exit(bad?1:0);
