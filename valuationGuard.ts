import {useEffect,useState} from 'react';
// Closed local pilot contract. Routing is independent of optional fairvalue fetches.
// TWENTY-TWO RELEASED 30 DECEMBER 2026, by his word (23:38). These codes carry a numeric band in their own card and
// were held only by this list, which was named for a pilot that closed. Each one's card price equals the store's
// 2026-12-30 close, so none of them prints a band computed at an older close. The other 25 entries stay: they carry no
// band, and unguarding them would show an empty card. Removed: AALR ADRI AMII ARAB CPME CRST DOMT DTPP EOSB GRCA GSSC
// HBCO ICID INEG KWIN MMAT MOED MOIN NARE NIPH SCFM UTOP.
export const GUARDED_CODES=new Set('ACAMD AFMC AIFI AMER AMES AMPI BIOC CAED DGTZ EALR GPIM IDRE INFI LUTS MENA NHPS SDTI SNFC SUGR TYCN VERT EASB MAAL OCPH PHGC'.split(' '));
export const CHART_BLOCKED=new Set('ARAB CRST GRCA HBCO INEG KWIN MOIN NIPH'.split(' '));
export const guarded=(c:any)=>GUARDED_CODES.has(String(c||'').toUpperCase());
import {NAMES,NAME_UNRESOLVED,STATUS_LABELS,STATUS_SHORT} from './canonicalNames';
// Single name resolver. 1) checked table (agreed sources or explicit verified normalization). 2) page header name ONLY if the code is not unresolved and the text has no former-name/index-tag/Latin text. 3) the ticker, honestly. DTO name_ar is never used as a name.
const BAD_TXT=/سابق|\(\s*EGX\s*\d+\s*\)|[A-Za-z]{3}/;
export function resolveName(code:string,hdr?:string):string{if(NAMES[code])return NAMES[code];const h=typeof hdr==='string'?hdr.trim():'';if(h&&h!==code&&!NAME_UNRESOLVED.has(code)&&!BAD_TXT.test(h))return h;return code;}
// SCFM was removed here on 10 Dec 2026: its card carries a band, so it has no no-range reason to print, and a second copy of a fixed string is how that string comes back. The retired text is kept in status_projection.json under SCFM retracted_legacy_reason, display:false.
export const NOROW_REASON:Record<string,string>={"PHGC": "مفيش قوائم مالية بعد قوائم 2024، وآخر فحص لـ300 إفصاح في 29 نوفمبر 2026."}; // studies_rest/unavailable.json reason_ar, verbatim
export const noRowSentence=(c:string)=>STATUS_LABELS[c]?STATUS_LABELS[c]:NOROW_REASON[c]?'مفيش تقييم معروض للسهم ده: '+NOROW_REASON[c]:'مفيش تقييم معروض للسهم ده دلوقتي.';
export const unShort=(c:string):{short:string;full:string}|null=>guarded(c)&&STATUS_LABELS[c]&&STATUS_SHORT[c]?{short:STATUS_SHORT[c],full:STATUS_LABELS[c]}:null;
export const unReason=(c:string,raw:string)=>guarded(c)&&STATUS_LABELS[c]?(STATUS_SHORT[c]||STATUS_LABELS[c]):raw;
export const scopeReason='تقييم السهم ده لسه تحت المراجعة، ومش بنعرضه لحد ما يتأكد.';
// The period label is a caption for the sentence, not a second sentence. It prints only when the sentence does not
// already carry it, and the card prints it as its own block so it cannot run into the footer that follows. UTOP's
// sentence already says «لفترة 9 شهور 2026 معدل سنوي», and the card printed the same words again as a bare inline
// <small>: the served text read «معدل سنوي» then «دي قراءة تحليلية...» with nothing between them (24 December 2026).
export const periodLine=(sentence:any,period:any)=>{const s=typeof sentence==='string'?sentence:'';const p=typeof period==='string'?period.trim():'';return p&&!s.includes(p)?p:'';};
export function safeLegacy(d:any){return {code:d?.code,name_ar:resolveName(d?.code),price:null,price_date:'',headline_ar:scopeReason,lines_ar:[],method_ar:'',confidence_ar:'',hold_valuation:true,range:null};}
const n=(v:any)=>typeof v==='number'&&Number.isFinite(v)&&v>0;const str=(v:any)=>typeof v==='string'?v:'';
export const nameOf=(c:string,h?:string)=>resolveName(c,h);
export type ClosedCard={code:string;state:'hold_only'|'market_multiple'|'pending';name:string;close:number|null;date:string;sentence:string;period:string;summaryOnly:boolean;members?:string[];unnamed?:number;loading?:boolean};
export const countAr=(n:number)=>n===1?'شركة':n===2?'شركتين':n>=3&&n<=10?n+' شركات':n+' شركة';
export function displayCard(code:string,j:any,hdr?:string):ClosedCard{
 if(j===undefined)return {code,state:'pending',name:resolveName(code,hdr),close:null,date:'',sentence:'بنحمّل التقييم دلوقتي.',period:'',summaryOnly:false,loading:true};
 const pending:ClosedCard={code,state:'pending',name:resolveName(code,hdr),close:null,date:'',sentence:'بنواجه مشكلة مؤقتة في عرض التقييم دلوقتي. جرّب تاني بعد شوية.',period:'',summaryOnly:false};
 if(!j||j.schema!==3)return pending;const r=j.rows?.[code],d=r?.display;
 if(!r)return {...pending,sentence:noRowSentence(code)};
 if(!d||d.display===false||!['hold_only','market_multiple'].includes(r.state)||typeof r.sentence_ar!=='string')return pending;
 const o={...pending,members:Array.isArray(d.peer_statistics?.members)&&d.peer_statistics?.display!==false?d.peer_statistics.members.filter((x:any)=>typeof x==='string').map((x:string)=>resolveName(x)===x?'':resolveName(x)).filter(Boolean):[],unnamed:Array.isArray(d.peer_statistics?.members)&&d.peer_statistics?.display!==false?d.peer_statistics.members.filter((x:any)=>typeof x==='string'&&resolveName(x)===x).length:0,name:resolveName(code,hdr),close:n(d.close)?d.close:null,date:str(d.price_date),state:r.state as ClosedCard['state']};
 if(r.state==='hold_only')return{...o,sentence:r.sentence_ar};
 if(code!=='UTOP'){const held=STATUS_LABELS[code];const own=typeof r.sentence_ar==='string'?r.sentence_ar.trim():'';return {...o,state:'pending',sentence:held||own||scopeReason};} // no valuation allowlist expansion; the row's own recorded sentence replaces the generic line, and state stays pending so no figure and no band can print
 const f=d.figure;if(!f||f.display===false||!n(f.value)||!n(d.market_multiple))return {...o,state:'pending'};
 if(!n(d.close)||Math.abs(d.close/f.value-d.market_multiple)>0.015)return {...o,state:'pending'};
 const period=str(f.period_display_ar)||str(j.lexicon?.period_unrecorded_ar);if(!period)return {...o,state:'pending'};
 return{...o,sentence:r.sentence_ar,period,summaryOnly:d.peer_statistics?.has_values===false};
}
let P:Promise<any>|null=null;const load=()=>P||(P=fetch('fairvalue/market_multiple_cards.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null));
export function useClosedCard(code:string,hdr?:string){const [j,setJ]=useState<any>(undefined);useEffect(()=>{let on=true;load().then(x=>on&&setJ(x));return()=>{on=false}},[code]);return displayCard(code,j,hdr);}

// Trailing automatic P/E and P/B must not sit beside a hold card. Driven by the DTO's own row state (hold_only), no code list. While the DTO is loading or failed, guarded codes hide it (safe side). market_multiple codes and unguarded codes are never touched.
export const hidePE=(code:string,j:any)=>{if(j===undefined)return guarded(code);if(!j||j.schema!==3)return guarded(code);return j.rows?.[String(code||'').toUpperCase()]?.state==='hold_only';};
export const useHidePE=(code:string)=>{const [j,setJ]=useState<any>(undefined);useEffect(()=>{let on=true;load().then(x=>on&&setJ(x));return()=>{on=false}},[code]);return hidePE(code,j);};
// Data period labels like 2027-Q1 are fiscal-year names. Only codes whose 30 June year-end is verified (stockanalysis.com fiscal-year pages and filed year-end statements, checked 1 Dec 2026) are rewritten to the Jul-Sep wording; every other code keeps the raw label.
export const JUNE_YE=new Set(['NIPH','MOED','CSAG','PRCL','MPCI','EGCH']);
export const periodAr=(p:any,code?:string)=>{const m=/^(\d{4})-Q1$/.exec(String(p||''));if(!m||!JUNE_YE.has(String(code||'').toUpperCase()))return p;const y=+m[1];return y>=2027?'الربع الأول من السنة المالية '+(y-1)+'/'+y+' (يوليو–سبتمبر '+(y-1)+')':p;};
