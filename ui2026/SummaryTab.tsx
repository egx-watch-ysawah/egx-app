import React from 'react';
import { PairBars, Gauge, Num, Unavail, nf, pct, Delta, Tip } from './SummaryBits';
import { T, tipFor } from './tips';
import { StaleClose } from './StaleClose';
import { useUnit } from './StockStatus';
import NOTES from '../notes.json';
import './summary.css';

const NUMRE = /([+\-−]?[\d][\d,]*(?:\.\d+)?%?)/g;
// Wrap each number in an LTR bold span; text itself is unchanged.
const Hi = ({ t }: { t: string }) => <>{String(t).split(NUMRE).map((x, i) => i % 2 ? <bdi key={i} dir="ltr" className="sm-hi">{x}</bdi> : x)}</>;
const UNAV = /غير متوفر|لسه مش موجود/;
// EPS bars always show at least 2 decimals (1.00, not 1) and up to 4 for tiny values.
// One decimal count per card: the most any value in the card needs (min 2, max 4), so 0.0061 and 0.006 both show 4 decimals.
const epsDec = (vs: number[]) => Math.max(2, ...vs.map(v => { for (let d = 2; d < 4; d++) if (Math.abs(+v.toFixed(d) - v) < 1e-9) return d; return 4; }));
const epsFmt = (v: number, d = 2) => v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
// Two EPS labels said "full year" for a figure that is not (BONY: the source does not state the period of 219, the bar assumes 9 months x 4/3 = 292; UNIP: 15.6 is 9 months). Fixed here until the page data is corrected.
const FIXLBL: [string, string][] = [
  ['الربح المتكرر حسب تعريف الشركة 219 مليون لسنة كاملة على', 'الربح المتكرر حسب تعريف الشركة 219 مليون (المصدر مش بيذكر الفترة، فافترضنا 9 شهور وحوّلناها لسنة كاملة بضرب 4 على 3 = 292 مليون) على'],
  ['ربح 9 شهور من غير مكسب بيع الأصول لسنة كاملة 15.6 مليون', 'ربح 9 شهور من غير مكسب بيع الأصول (9 شهور بس، مش محوّل لسنة كاملة) 15.6 مليون'],
];
const fixLbl = (t: string) => FIXLBL.reduce((a, [x, y]) => a.split(x).join(y), String(t));
// A percent written in the text next to a pair label must equal the badge computed from the same two numbers.
const PCTLBL: Record<string, string[]> = { revenue: ['الإيراد'], pretax: ['الربح قبل الضريبة'], parent_profit: ['ربح مساهمي الأم', 'ربح الأم'], net_profit: ['صافي الربح'] };
const reconcile = (t: string, earn: any[]) => earn.reduce((a: string, e: any) => { const c = pct(e.pa ?? e.a, e.pb ?? e.b); if (c == null) return a; return (PCTLBL[e.key] || []).reduce((z: string, l: string) => z.replace(new RegExp('(' + l + '\\s*)([+\\-−]?\\d+(?:\\.\\d+)?)%', 'g'), (m: string, pre: string, num: string) => Math.abs(parseFloat(num.replace('−', '-')) - c) <= 0.15 ? pre + (c > 0 ? '+' : '') + c.toFixed(1) + '%' : m), a); }, String(t));

// Prose that is doing a chip's job (28 Dec 2026). A bullet becomes chips only when every figure in it ends up in
// a chip; the leftover prose carries no figure at all and goes one tap down under «النص», never onto the surface.
// A piece names its figure when a naming word appears in that piece, before or after the figure: «و153.4 لو ثابتة
// 27.8%» names its own figure, and so does «مقابل 53.6 مليون في نفس الفترة من السنة اللي فاتت». A piece with no
// naming word at all keeps its whole bullet as prose, because a chip whose caption was invented is a wrong number
// and a reader cannot tell it from a right one.
const FIGRE = /[+\-−]?\d[\d,]*(?:\.\d+)?/;
const DATEISH = /\d{1,2}\s*\/\s*\d{1,2}\s*\/\s*\d{2,4}|\d{1,2}\s+(?:يناير|فبراير|مارس|أبريل|ابريل|مايو|يونيو|يوليو|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر|ديسمبر)(?:\s+\d{4})?|(?:19|20)\d{2}/g;
const SUBJRE = /(?:إيراد|ربح|خسار|كاش|هامش|كفاءة|دين|أصول|حقوق|سيولة|تذبذب|سعر|قيمة|مضاعف|فائدة|نمو|عميل|فرع|طن|قرض|تسهيل|رصيد|مصروف|تكلفة|ضريبة|إنتاج|مبيعات|مخصص|احتياطي|نقد|مخزون|ذمم|استثمار|محفظة|ودائع|تمويل|رأس مال|عائد|فرق|تغير|حصة|وحدة|سهم|مساهم|إجمالي|متوسط|نطاق|نسبة|معدل|شهر|سنة|فترة|ربع)/;
// The words the core list missed, each with what it names. Adding a word here puts that figure on the surface as a
// chip, so every line says what the word names and nothing goes in without one. Reviewed 28 Dec 2026 against the
// 84 bullets these words unlock; the plural forms are separate entries because «أرباح» does not contain «ربح».
const SUBJ_EXTRA: [string, string][] = [
  ['أرباح', 'أرباح التشغيل أو أرباح النشاط'],
  ['خسائر', 'بنود الخسارة (خسائر ائتمان، فروق عملة، متراكمة)'],
  ['فوايد', 'الفوايد المدينة أو الدائنة'],
  ['توزيعات', 'التوزيعات المعلنة أو المدفوعة'],
  ['كفالات', 'الكفالات البنكية'],
  ['مكاسب', 'المكاسب غير المتكررة'],
  ['مصروفات', 'المصروفات التشغيلية'],
  ['موجودات', 'الموجودات'],
  ['التزامات', 'الالتزامات'],
  ['مستحق', 'المستحق لطرف ذي علاقة أو لجهة'],
  ['مدينون', 'المدينون وأوراق القبض'],
  ['دائنون', 'الدائنون'],
  ['تكاليف', 'التكاليف'],
  ['أسهم', 'عدد الأسهم'],
  ['قروض', 'القروض'],
  ['عمولات', 'العمولات'],
  ['أتعاب', 'الأتعاب'],
  ['هوامش', 'الهوامش'],
  ['مجلس', 'حصة مجلس الإدارة'],
  ['أوراق', 'أوراق القبض'],
  ['الوسط', 'وسط النطاق'],
  ['مكرر', 'المكرر السعري'],
  ['بنوك', 'عدد البنوك أو بنود البنوك'],
  ['بنك', 'البنك'],
  ['خاسر', 'الخسارة (فعل: الشركة خاسرة)'],
  ['زيادة', 'الزيادة في الربح أو في البند'],
];
const SUBJALL = new RegExp('(?:' + SUBJRE.source + '|' + SUBJ_EXTRA.map(([w]) => w).join('|') + ')');
// The split runs on «،», «؛», a «و» that starts a new clause and «لكن», but never inside a parenthesis or a
// quotation: a piece cut inside «(...)» is a fragment («(53 مليون ريال»), not a caption, and the bracket guard
// below would refuse it anyway - so the split was producing unusable pieces and the guard was hiding them.
function splitPieces(t: string): string[] {
  const s = String(t);
  const out: string[] = [];
  let depth = 0, start = 0;
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (c === '(' || c === '«') { depth++; continue; }
    if (c === ')' || c === '»') { depth = Math.max(0, depth - 1); continue; }
    if (depth > 0) continue;
    // Only «،» and «؛» split a bullet. A «و» was tried and retired on 29 December: it cannot tell a conjunction
    // from the first letter of a word («وقف», «واحدة»), and the failure mode is a word deleted from his sentence
    // inside a chip on the surface. Fewer chips is a cost that can be counted; a vanished word cannot.
    if (c === '،' || c === '؛') { out.push(s.slice(start, i)); start = i + 1; }
  }
  out.push(s.slice(start));
  return out.map(x => x.trim()).filter(Boolean);
}
function chipsOf(t: string): { chips: string[]; rest: string } | null {
  const parts = splitPieces(t);
  if (parts.length < 2) return null;
  const chips: string[] = [];
  const restParts: string[] = [];
  for (const pc of parts) {
    const clean = pc.replace(/\s+/g, ' ').replace(/^[،؛:\s]+/, '').trim();
    const bare = pc.replace(DATEISH, ' ');
    const m = FIGRE.exec(bare);
    // A piece with no figure never becomes a chip: it is the sentence's condition, and it belongs in the drawer.
    // A piece whose figure no word in it names stays out too, and it takes the whole bullet back to prose.
    // Two pieces are never chips either: one cut inside a parenthesis (a chip reading «(53 مليون ريال» is a
    // fragment, not a caption) and one cut mid-word by the «و» split («مرة واحدة» -> «مرة» + «احدة»).
    const balanced = pc.split('(').length === pc.split(')').length && pc.split('«').length === pc.split('»').length;
    // A conditional loses its meaning when the condition is cut off: «لو الدخل التاني وقف، الربح ينزل بحوالي 78%»
    // chipped without «لو الدخل التاني وقف» reads as a fact. In a sentence that carries «لو», only the piece that
    // opens with it can be a chip; every other piece keeps the bullet as prose.
    const condition = /لو/.test(String(t)) && !/^\s*لو/.test(clean);
    if (!m || !SUBJALL.test(bare) || !balanced || /^احدة/.test(clean) || condition) { restParts.push(clean); continue; }
    chips.push(clean);
  }
  if (chips.length < 2) return null;
  const rest = restParts.join('، ');
  // If the leftover prose still carries a figure, the block is a chip lifted out of a paragraph that keeps its own
  // numbers: the reader gets one number separated from its sentence and no gain. Leave the whole bullet as prose.
  if (FIGRE.test(rest.replace(DATEISH, ' '))) return null;
  return { chips, rest };
}
const CHIPST: React.CSSProperties = { display: 'inline-block', background: '#1b2431', border: '1px solid #2b3949', borderRadius: 999, padding: '4px 11px', fontSize: 12.5, lineHeight: 1.7, color: '#dbe3ee' };
const ChipLine = ({ t }: { t: string }) => {
  const ch = chipsOf(t);
  if (!ch) return <p><Hi t={t} /></p>;
  return <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'flex-start' }}>
    {ch.chips.map((c, i) => <span key={i} style={CHIPST}><Hi t={c} /></span>)}
    <details style={{ width: '100%', marginTop: 2 }}><summary style={{ cursor: 'pointer', fontSize: 12, color: '#8ba0bd', minHeight: 20 }}>النص</summary><div style={{ fontSize: 12.5, lineHeight: 1.9, color: '#aebdd0' }}><Hi t={t} /></div></details>
  </div>;
};

function splitSentences(t: string): string[] {
  return String(t).split(/(?<=[.؟])\s+/).map(x => x.trim()).filter(Boolean);
}

type CovRow = { src: string; txt: string; when: string };
// The news/disclosure search line, rewritten so it only says what that search covered and never denies the targets shown above it.
function newsLine(line: string, cov: CovRow[] = []): string {
  const provs = Array.from(new Set(cov.map(r => String(r.src || '').trim()).filter(Boolean)));
  const dm = /لحد (\d{1,2} \S+ \d{4})/.exec(line);
  if (/فيه رأي منشور/.test(line)) {
    const m = /\(([^)]+)\)/.exec(line);
    return 'في الأخبار والإفصاحات بس: فيه رأي منشور من جهة تانية' + (m ? ' (' + m[1] + ')' : '') + '، وأرقامه ما نقلناهاش هنا. ' + (provs.length ? 'الأهداف اللي فوق من ' + provs.join(' و') + '.' : 'الأهداف اللي فوق من المصادر المكتوبة جنب كل سطر.');
  }
  return 'في الأخبار والإفصاحات' + (dm ? ' (لحد ' + dm[1] + ')' : '') + ' ما لقيناش رأي منشور. ده عن الأخبار والإفصاحات بس، مش عن الأهداف اللي فوق.';
}

// The close on this page is older than the last session the market has had: say so once, next to the price.

export function SummaryTab({ s, k, p, legacy, cov, hidePrice }: { s: any; k: string; p: any; legacy?: React.ReactNode; cov?: CovRow[]; hidePrice?: boolean }) {
  const noHist = !!(s && s.nohist);
  // The unit beside the price comes from the currency file, never a default: a dollar price labelled جنيه is a
  // factor of fifty on the first number a reader reads (NAHO, 19 December). The code prints beside the number so
  // a reader can see which currency the app used, and a code with no currency record prints no unit at all.
  const cur = useUnit(k); const pxUnit = cur.ready && cur.txt ? cur.txt : '';
  const d0: any = p && p.dec_ar;
  // A nohist stock still shows its خلاصة when the page carries dec_ar: the nohist card stays on top and every
  // history-dependent block (price card, 52-week range, trading gauges) is skipped. No dec_ar, no change.
  const hasDec = !!(d0 && ((Array.isArray(d0.up) && d0.up.length) || (Array.isArray(d0.down) && d0.down.length) || d0.flip));
  if (noHist && !hasDec) return <div className="sm"><div className="sm-card sm-miss"><Unavail>مفيش تاريخ أسعار كفاية عند المصدر (أقل من 60 جلسة)، فالمؤشرات والتغيرات مش معروضة.</Unavail></div></div>;
  // Where the map cannot confirm the currency, no sentence on the page may assert it (main, 19 Dec 2026): the same
  // rule as the unit, applied to prose. The claim is dropped whole, sentence by sentence, rather than reworded here.
  const CURCLAIM = /دولار|جنيه/;
  const noClaim = (t: string) => !cur.verified ? String(t).split(/(?<=[.؟])\s+/).filter(x => !CURCLAIM.test(x)).join(' ') : String(t);
  const d0c: any = p.dec_ar || { up: [], down: [], flip: '' };
  const d = { up: (d0c.up || []).map(noClaim).filter(Boolean), down: (d0c.down || []).map(noClaim).filter(Boolean), flip: noClaim(d0c.flip || '') };
  const pl = s.plan || {};
  const hi = s.hi52, lo = s.lo52, c = s.close;
  const fromHi = hi ? (c / hi - 1) * 100 : null;
  const pos = hi && lo && hi > lo ? Math.min(100, Math.max(0, (c - lo) / (hi - lo) * 100)) : null;
  const ft = p.financial_tab || {};
  // A label that says ربح above a negative number is the same lie in the other direction, and it is the
  // template's, not the page's: the financial tab already flips the word by the sign, so the summary does too.
  const signLbl = (l: string, a: any) => (typeof a === 'number' && a < 0 ? l.replace(/^ربح /, 'خسارة ') : l);
  const pair = (key: string, label: string) => { const v = ft[key]; if (!v || typeof v !== 'object') return null; const ks = Object.keys(v).filter(x => typeof v[x] === 'number'); const pv = p.financial_precise && p.financial_precise[key]; const pa = pv && typeof pv[ks[0]] === 'number' && typeof pv[ks[1]] === 'number' ? pv[ks[0]] : undefined; const pb = pa !== undefined ? pv[ks[1]] : undefined; return ks.length >= 2 ? { key, label: signLbl(label, v[ks[0]]), a: v[ks[0]], b: v[ks[1]], ka: ks[0], kb: ks[1], pa, pb } : null; };
  const PER: Record<string, string> = { '9MFY26': '9 شهور من السنة المالية 2025/2026', '9MFY25': '9 شهور من السنة المالية 2024/2025', '31_5_26': '31 مايو 2026', '31_8_25': '31 أغسطس 2025', '9M26': '9 شهور 2026', '9M25': '9 شهور 2025', '9M24': '9 شهور 2024', '6M26': '6 شهور 2026', '6M25': '6 شهور 2025', FY26: 'سنة 2026', FY25: 'سنة 2025', '3M26': '3 شهور 2026', '3M25': '3 شهور 2025', Q1FY27: 'ربع 1', Q1FY26: 'ربع 1 سابق', M9_26: '9 شهور 2026', M9_25: '9 شهور 2025', '9MJ26': '9 شهور (يوليو–مارس) 2026', '9MJ25': '9 شهور (يوليو–مارس) 2025' };
  const earn = [pair('revenue', 'الإيراد'), pair('pretax', 'الربح قبل الضريبة'), pair('parent_profit', 'ربح مساهمي الأم'), pair('net_profit', 'صافي الربح')].filter(Boolean) as any[];
  const revG = earn.length && earn[0].key === 'revenue' ? pct(earn[0].pa ?? earn[0].a, earn[0].pb ?? earn[0].b) : null;
  const eps: any[] = Array.isArray(p.eps_table_ar) ? p.eps_table_ar.filter((e: any) => typeof e.value === 'number') : [];
  const epsMax = Math.max(0, ...eps.map(e => e.value));
  const epsD = epsDec(eps.map(e => e.value));
  const ff = /الأسهم حرة التداول\s*([\d.]+)%/.exec(p.liquidity_ar || '');
  const hasCov = !!cov && cov.length > 0;
  const covLine = String(p.external_coverage_line_ar || '');
  const allMiss = splitSentences(p.missing_ar || '');
  const noCardLine = !hasCov ? (allMiss.find(t => /^آراء منشورة/.test(t)) || null) : null;
  const miss = allMiss.filter(t => !((hasCov || noCardLine) && (/^آراء منشورة/.test(t) || (hasCov && /^ما لقيناش رأي تاني/.test(t)))));
  // The notes box at the bottom carries the confidence line; a reader who never reaches it must still know
  // that every figure above it rests on a reading we have not confirmed. Only the unconfirmed ones surface here.
  // It is its own labelled row, not an Unavail block: a confidence note is a caveat about the numbers that are
  // present, and «لسه مش موجود» is a claim that something is missing. ACTF, 11 Dec 2026.
  const noteConf = String((((NOTES as any).notes || {})[k] || {}).confidence_ar || '').trim();
  const unconf = /^غير مؤكد/.test(noteConf) ? noteConf : '';
  const bar = (up: boolean) => up ? 'up' : 'dn';
  return <div className="sm">
    {noHist && <div className="sm-card sm-miss"><Unavail>مفيش تاريخ أسعار كفاية عند المصدر (أقل من 60 جلسة)، فالمؤشرات والتغيرات مش معروضة.</Unavail></div>}
    {!noHist && unconf && <div className="sm-card sm-miss"><b style={{ fontSize: 13, color: '#e6e9ee' }}>درجة التأكد</b><p style={{ margin: 0, fontSize: 12.5, lineHeight: 1.8, color: '#9aa2ad' }}>{unconf}</p></div>}
    {!noHist && <div className="sm-card">
      {!hidePrice && <div className="sm-ph"><b>السعر</b><span className="sm-gv"><Num v={c} /> {pxUnit}</span></div>}
      {!hidePrice && <StaleClose date={s && s.date} code={k} />}
      {pos != null && <div className="sm-range"><span><Num v={lo} /></span><div className="sm-rt"><em style={{ insetInlineStart: pos + '%' }} /></div><span><Num v={hi} /></span></div>}
      <small className="sm-u">مدى 52 أسبوع (أقل إقفال → أعلى إقفال){fromHi != null && <> · عن أعلى إقفال في سنة <Delta p={fromHi} /></>}</small>
    <Tip t={T.range(pos)} /></div>}
    {!noHist && <><div className="sm-sec">مؤشرات التداول</div>
    <div className="sm-card sm-2">
      {pl.tv != null && <Gauge label="السيولة اليومية" value={pl.tv} min={0.5} max={1000} log text={<><Num v={pl.tv} d={1} /> م.ج</>} tick={5} tickLabel="5" tone={pl.tv < 5 ? 'dn' : undefined} tip={T.liquidity(pl.tv)} note={pl.tv < 5 ? 'أقل من 5 مليون في اليوم: ضعيفة' : 'وسيط قيمة التداول في 60 جلسة (مقياس لوغاريتمي)'} />}
      {pl.atrpct != null && <Gauge label="التذبذب اليومي" value={pl.atrpct} min={0} max={10} text={<Num v={pl.atrpct} d={1} suf="%" />} note="متوسط حركة 14 جلسة من السعر، مش خسارة متوقعة" tip={T.vol(pl.atrpct)} />}
      {ff && <Gauge label="أسهم حرة التداول" value={parseFloat(ff[1])} min={0} max={100} text={<Num v={parseFloat(ff[1])} d={1} suf="%" />} tick={15} tickLabel="15" note="العلامة عند 15%" tip={T.float(parseFloat(ff[1]))} />}
    </div></>}
    {(d.up.length > 0 || d.down.length > 0) && <><div className="sm-sec">إيه اللي في الأرقام</div>
      <div className="sm-card">
        {d.up.length > 0 && <div className="sm-grp up"><div className="sm-gh"><span className="sm-b up">▲ إيجابي · <bdi dir="ltr">{d.up.length}</bdi></span></div>{d.up.map((t: string, i: number) => <ChipLine key={i} t={reconcile(t, earn)} />)}<Tip t={T.up} /></div>}
        {d.down.length > 0 && <div className="sm-grp dn"><div className="sm-gh"><span className="sm-b dn">▼ محتاج انتباه · <bdi dir="ltr">{d.down.length}</bdi></span></div>{d.down.map((t: string, i: number) => <ChipLine key={i} t={reconcile(t, earn)} />)}<Tip t={T.down} /></div>}
        {d.flip && <div className="sm-grp gr"><div className="sm-gh"><span className="sm-b gr">⇄ اللي يغير الصورة</span></div><ChipLine t={reconcile(d.flip, earn)} /><Tip t={T.flip} /></div>}
      </div></>}
    {earn.length > 0 && <><div className="sm-sec">مقارنة الفترتين</div>
      <div className="sm-card">{earn.map(e => <PairBars key={e.label} label={e.label} a={e.a} b={e.b} la={PER[e.ka] || e.ka} lb={PER[e.kb] || e.kb} tip={tipFor(e.key, pct(e.pa ?? e.a, e.pb ?? e.b), revG)} pa={e.pa} pb={e.pb} />)}{ft.unit_ar && <small className="sm-u">بال{ft.unit_ar}</small>}</div></>}
    {eps.length > 0 && <><div className="sm-sec">{'ربح السهم (' + cur.word + ')'}</div>
      <div className="sm-card">{eps.map((e, i) => <div key={i} className="sm-eps"><div className="sm-br"><u><i className={i === 0 ? 'up' : 'gr2'} style={{ width: Math.max(2, e.value / (epsMax || 1) * 100) + '%' }} /></u><bdi dir="ltr" className="sm-n">{epsFmt(e.value, epsD)}</bdi></div><small className="sm-u">{fixLbl(e.label)}</small></div>)}
        <small className="sm-u">الأعمدة أرقام القوائم أو حسابنا للمقارنة بس، مش توقع.</small><Tip t={T.eps} /></div></>}
    {(hasCov || noCardLine) && <><div className="sm-sec">آراء جهات تانية</div>
      <div className="sm-card sm-cov">{hasCov ? cov!.map((r, i) => { const short = r.txt.replace(/[.،]?\s*دي آراء الجهات دي مش رأي التطبيق ومش توصية\.?$/, ''); return <div key={i} className="sm-cv"><b>{r.src}</b><p><Hi t={short} /></p><small>{r.when} · مش توصية</small></div>; }) : <div className="sm-un"><span>لسه مش موجود</span><p><Hi t={noCardLine!.replace(/^آراء منشورة:?\s*/, '').replace(/^(?:غير متوفر|لسه مش موجود)[:،]?\s*/, '')} /></p></div>}
        {hasCov && <p className="sm-cvn"><Hi t={covLine ? newsLine(covLine, cov || []) : 'الأهداف دي من المصادر المكتوبة جنب كل سطر، مش من الأخبار والإفصاحات.'} /></p>}
        {hasCov && <small className="sm-u sm-nr">مش رأي التطبيق ومش توصية.</small>}</div></>}
    {miss.length > 0 && <><div className="sm-sec">لسه ناقص</div>
      <div className="sm-card sm-miss">{miss.slice(0, 2).map((t, i) => <div key={i} className="sm-un"><span>{UNAV.test(t) || /^وأسماء الإدارة/.test(t) ? 'لسه مش موجود' : 'ملاحظة'}</span><p><Hi t={t.replace(/^وأسماء الإدارة/, 'أسماء الإدارة').replace(/^(?:غير متوفر|لسه مش موجود)[:،]?\s*/, '') + (/^آراء منشورة:\s*فيه رأي/.test(t) && t.indexOf('مش رأي التطبيق') < 0 ? ' ودي مش رأي التطبيق ومش توصية.' : '')} /></p></div>)}{miss.length > 2 && <details className="sm-tip sm-tipd"><summary>باقي الناقص <bdi dir="ltr">({miss.length - 2})</bdi></summary>{miss.slice(2).map((t, i) => <div key={i} className="sm-un"><span>{UNAV.test(t) || /^وأسماء الإدارة/.test(t) ? 'لسه مش موجود' : 'ملاحظة'}</span><p><Hi t={t.replace(/^وأسماء الإدارة/, 'أسماء الإدارة').replace(/^(?:غير متوفر|لسه مش موجود)[:،]?\s*/, '') + (/^آراء منشورة:\s*فيه رأي/.test(t) && t.indexOf('مش رأي التطبيق') < 0 ? ' ودي مش رأي التطبيق ومش توصية.' : '')} /></p></div>)}</details>}<Tip t={T.miss} /></div></>}
    <details className="sm-q"><summary>اسأل نفسك قبل أي قرار<small>ثلاث أسئلة: المدة، التذبذب، القطاع</small></summary>
      <div className="sm-qs">
        <div className="sm-qc"><b>المدة</b><p>هتتابع السهم كام يوم أو أسبوع؟ الشارت مبني على أيام وأسابيع.</p></div>
        <div className="sm-qc"><b>التذبذب</b><p>أقصى تذبذب تقدر تستحمله في السهم ده كام %؟ قارنه بالتذبذب اليومي فوق.</p></div>
        <div className="sm-qc"><b>القطاع</b><p>السهم ده بيخلي أغلب فلوسك في نفس القطاع؟ فكر في الأسهم اللي عندك من نفس القطاع.</p></div>
      </div><Tip t={T.q} /></details>
    {legacy ? <details className="sm-full"><summary>الشرح بالنص الكامل<small>تفاصيل الأرقام والمصادر (آراء جهات تانية ظاهرة فوق)</small></summary>{legacy}</details> : null}
  </div>;
}
