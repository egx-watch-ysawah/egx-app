// THE CARD FACE, AS SHAPES (pilot: ADCI, 30 December 2026).
//
// Youssef's rule, twice over: «مش عاوز اشوف اشكال براجراف وجنب كل حاجه سهم تضغط عليه يظهرلك الشرح» and «اهم حاجه الكلام
// يكون مختصر وسطر تحته الاستفاده ازاي». So this component draws one item per line - a label, the figure, the shape that
// carries it (a bar, a pair of bands, a chip), one line of benefit under it - and every explanation that does not fit a
// line opens on that item's own arrow as three one-line answers, never as a paragraph.
//
// THE RULE THIS FILE MUST NOT SOFTEN: a card whose face is converted loses nothing. The record's study lines and its
// method sentence are still on the card, verbatim, one tap down; the record's headline is the band's own comparison
// line; the peer table is the peer bars plus their drawer. The conversion changes the FORM of what a reader meets
// first, and the count of prose blocks that left the face is a number the report carries, not a deletion.
//
// IT READS THE SAME RECORD THE CARD READS. Nothing here recomputes a figure the record already holds; the two numbers
// that depend on the price on screen (the distance to each band) are computed from the price the card is printing, so a
// stored sentence written at an older close cannot disagree with the number above it.
import React from 'react';
import { Arrow } from './Why';
import { CapitalReturns } from './CapitalReturns';
import { useUnit } from './StockStatus';
import type { FaceSpec, Row } from '../face/faces';

const DAYS = ['الأحد', 'الاتنين', 'التلات', 'الأربع', 'الخميس', 'الجمعة', 'السبت'];
const MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
const dateAr = (iso: string) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || '')); if (!m) return '';
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  return DAYS[d.getUTCDay()] + ' ' + (+m[3]) + ' ' + MONTHS[+m[2] - 1] + ' ' + m[1];
};
const f2 = (v: number) => (v < 0 ? 'ناقص ' : '') + Math.abs(v).toFixed(Math.abs(v) < 1 ? 3 : 2);
const nb = (v: number) => v.toLocaleString('en-US', { maximumFractionDigits: 2 });
const pcAr = (n: number) => (n === 0 ? 'ولا واحد' : n === 1 ? 'صف واحد' : n === 2 ? 'صفين' : n <= 10 ? n + ' صفوف' : n + ' صف');
// A percentage inside an Arabic sentence moves to the wrong side of its word without its own direction run («بـ15.2%»
// prints as «%15.2بـ»), so every figure in a sentence is set as one: the same treatment the card's own T() gives.
const T = (t: string) => String(t || '').split(/(\d[\d.,]*\s*[%٪]|\d[\d.,]*–\d[\d.,]*)/).map((x, i) => (i % 2 ? <bdi key={i} dir="ltr">{x}</bdi> : x));

const CSS = `
.fc .fc-chips{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:8px}
.fc .fc-cell{display:inline-flex;align-items:center;gap:2px}
.fc .fc-chip{font-size:12px;border:1px solid #454950;color:#b4bac4;border-radius:10px;padding:3px 9px;white-space:nowrap}
.fc .fc-chip.w{border-color:#de575b;color:#e8898c}
.fc .fc-band{margin-top:12px}
.fc .fc-bt{display:flex;align-items:center;gap:2px;font-size:12.5px;font-weight:700;color:#edeef0}
.fc .fc-track{position:relative;direction:ltr;height:14px;background:#0b0f12;border:1px solid #1e252f;border-radius:7px;margin:22px 2px 4px}
.fc .fc-z{position:absolute;top:2px;bottom:2px;border-radius:4px}
.fc .fc-za{background:#6a717c}.fc .fc-zb{background:#39434f}
.fc .fc-mk{position:absolute;top:-6px;bottom:-6px;width:3px;background:#fff;border-radius:2px}
.fc .fc-mk b{position:absolute;top:-19px;left:50%;transform:translateX(-50%);font-size:11.5px;color:#fff;white-space:nowrap;font-variant-numeric:tabular-nums}
.fc .fc-ax{display:flex;flex-direction:column;gap:3px;margin-top:8px;font-size:11.5px;color:#a5aab2}
.fc .fc-zl{display:flex;align-items:center;gap:6px;white-space:nowrap}
.fc .fc-zl i{width:12px;height:8px;border-radius:3px;display:inline-block;flex:none}
.fc .fc-zl.za i{background:#6a717c}.fc .fc-zl.zb i{background:#39434f}
.fc .fc-zl b{color:#edeef0;font-variant-numeric:tabular-nums}
.fc .fc-note{font-size:11px;color:#8b94a1;margin-top:4px}
.fc .fc-row{margin-top:12px;padding-top:10px;border-top:1px solid #1e252f}
.fc .fc-line{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.fc .fc-lab{font-size:12.5px;font-weight:700;color:#edeef0}
.fc .fc-val{font-size:15px;font-weight:700;color:#fff;font-variant-numeric:tabular-nums}
.fc .fc-val i{font-size:11.5px;font-weight:400;color:#a5aab2;font-style:normal}
.fc .fc-chg{font-size:11.5px;border-radius:8px;padding:1px 6px;border:1px solid #454950;color:#b4bac4;white-space:nowrap}
.fc .fc-chg.u{color:#7ddc9b;border-color:#2c5b3f}
.fc .fc-chg.d{color:#e8898c;border-color:#5c3033}
.fc .fc-barwrap{margin-top:8px}
.fc .fc-bar{position:relative;direction:ltr;height:10px;background:#0b0f12;border:1px solid #1e252f;border-radius:5px}
.fc .fc-fill{position:absolute;top:1px;bottom:1px;left:1px;background:#3d4855;border-radius:4px}
.fc .fc-mark{position:absolute;top:-4px;bottom:-4px;width:2px;background:#8b94a1;border-radius:1px}
.fc .fc-ben{font-size:11.5px;color:#a5aab2;margin-top:6px;line-height:1.65}
.fc .fc-peers{margin-top:8px;display:grid;gap:4px}
.fc .fc-pr{display:flex;align-items:center;gap:6px;font-size:11.5px;color:#a5aab2}
.fc .fc-pn{min-width:62px;white-space:nowrap}
.fc .fc-pb{flex:1;height:8px;background:#0b0f12;border:1px solid #1e252f;border-radius:4px;position:relative;direction:ltr}
.fc .fc-pb i{position:absolute;top:1px;bottom:1px;left:1px;background:#39434f;border-radius:3px}
.fc .fc-pr.own{color:#edeef0;font-weight:700}
.fc .fc-pr.own .fc-pb i{background:#6a717c}
.fc .fc-pv{font-size:11.5px;color:#cfd6e0;min-width:34px;text-align:end;font-variant-numeric:tabular-nums}
.fc .fc-taps{margin-top:12px;display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.fc .fc-taps ol{margin:6px 0 0;padding-inline-start:18px;font-size:12px;line-height:1.75;color:#b9c2ce}
.fc .fc-taps ol li{margin:2px 0}
`;

// A bar is the whole reason a row exists: the figure alone says nothing about what it was before. The fill is the
// current number, the tick is what it was, and the two labels under it name both so the bar never has to be guessed.
function PairBar({ bar }: { bar: { now: number; ref: number; max?: number } }) {
  const max = bar.max && bar.max > 0 ? bar.max : Math.max(bar.now, bar.ref) * 1.05;
  const nowPct = Math.max(2, Math.min(100, (bar.now / max) * 100));
  const refPct = Math.max(0, Math.min(100, (bar.ref / max) * 100));
  return <div className="fc-barwrap">
    <div className="fc-bar" role="img" aria-label={'دلوقتي ' + nb(bar.now) + ' وقبل ' + nb(bar.ref)}>
      <span className="fc-fill" style={{ width: nowPct + '%' }} />
      <span className="fc-mark" style={{ left: refPct + '%' }} />
    </div>
  </div>;
}

// Peers are a bar per company on one scale, sorted, the stock itself lit. The table with names, dates and the codes
// that were left out is the drawer, not the face.
function PeerBars({ bars }: { bars: { name: string; value: number; own?: boolean }[] }) {
  const max = Math.max.apply(null, bars.map(b => b.value)) * 1.05;
  return <div className="fc-peers">
    {bars.map((p, i) => <div className={'fc-pr' + (p.own ? ' own' : '')} key={p.name + i}>
      <span className="fc-pn">{p.name}</span>
      <span className="fc-pb"><i style={{ width: Math.max(2, (p.value / max) * 100) + '%' }} /></span>
      <b className="fc-pv"><bdi dir="ltr">{p.value.toFixed(2)}</bdi></b>
    </div>)}
  </div>;
}

function RowBlock({ r, peerKeep }: { r: Row; peerKeep?: number[] | null }) {
  const kept = peerKeep && peerKeep.length && r.peer_bars ? r.peer_bars.filter(function(b){ return peerKeep.some(function(v){ return Math.abs(Number(b.value) - v) < 0.005; }); }) : null;
  const drawN = kept && kept.length ? kept.length : (typeof r.peer_drawn === 'number' ? r.peer_drawn : (r.peer_bars ? r.peer_bars.length : 0));
  return <div className="fc-row" data-face-row={r.key}>
    <div className="fc-line">
      <span className="fc-lab">{r.label}</span>
      <span className="fc-val"><bdi dir="ltr">{r.value}</bdi>{r.unit ? <i> {r.unit}</i> : null}</span>
      {r.was ? <span className="fc-chg">{T(r.was)}</span> : null}
      {r.pct ? <span className={'fc-chg ' + (r.chg_kind === 'up' ? 'u' : r.chg_kind === 'down' ? 'd' : '')}><bdi dir="ltr">{r.pct}</bdi></span> : null}
      <Arrow rec={{ why: { [r.key]: r.why } }} limb={r.key} />
    </div>
    {r.bar ? <PairBar bar={r.bar} /> : null}
    {r.peer_bars ? <PeerBars bars={peerKeep && peerKeep.length ? r.peer_bars.filter(function(b){ return peerKeep.some(function(v){ return Math.abs(Number(b.value) - v) < 0.005; }); }) : r.peer_bars} /> : null}
    {/* A ROW THE CARD HOLDS AND CANNOT DRAW IS SAID OUT LOUD, on the face as well as in the drawer (main, 30 December
        2026): how many peer rows the record holds and how many of them this face draws. Equal numbers are the line that
        makes the other case mean something. */}
    {r.peer_bars && typeof r.peer_held === 'number' ? <div className="fc-note" data-peer-count="1">الكارت شايل {pcAr(r.peer_held)} مقارنة، وبيرسم {pcAr(drawN)} منهم.</div> : null}
    <div className="fc-ben">{T(r.benefit)}</div>
  </div>;
}

export function CardFace({ f, d, price, pdt, capRec, head, foot }: {
  f: FaceSpec; d: any; price: number; pdt: string; capRec?: any; head: React.ReactNode; foot: React.ReactNode;
}) {
  const uu = useUnit(String((d && d.code) || f.code));
  const unit = uu && uu.ready ? uu.txt : '';
  const b = f.band;
  const holdNo = !!(d && d.hold_no_headline === true);
  // THE LIST MUST BE THE PANEL THE NUMBER CAME FROM (31 December 2026). MASR prints «مضاعف الشركات اللي زيها 1.77»
  // over a list of 19 peers, while the multiple is computed from the 11 whose books are dated; the other 8 are
  // marked applied:false in the record. A reader counts the list and gets 19. So the bars are filtered to the peers
  // that went into the number, and the count of the wider set stays in the record for the detail text. Cards whose
  // peers carry no applied flag, or where every peer was applied, draw exactly what they drew before.
  const peerKeep = (function(){
    const ps = d && Array.isArray(d.peers) ? d.peers : null;
    if (!ps || !ps.length) return null;
    const off = ps.filter(function(x){ return x && x.applied === false; });
    if (!off.length) return null;
    const on = ps.filter(function(x){ return x && x.applied === true && typeof x.pb === 'number'; });
    return on.length ? on.map(function(x){ return x.pb; }) : null;
  })();
  // THE AXIS IS COMPUTED WHERE THE PRICE IS, NOT WHERE THE FACE WAS WRITTEN. A generated face carries the axis it was
  // built with, and a close that moves afterwards would put the marker outside the track - the one mark on this card a
  // reader takes without thinking. So the axis is derived from the bands and the price on screen every render, and the
  // position is clamped so no band and no marker can ever be drawn off the track.
  const axisLo = Math.min.apply(null, b.bands.map(z => z.low).concat([price])) * 0.92;
  const axisHi = Math.max.apply(null, b.bands.map(z => z.high).concat([price])) * 1.05;
  const span = axisHi - axisLo > 0 ? axisHi - axisLo : 1;
  const X = (v: number) => Math.max(0.6, Math.min(99.4, ((v - axisLo) / span) * 100));
  // THE DISTANCE IS COMPUTED AT THE PRICE ON THE CARD, never read back out of a stored sentence: the record's own
  // sentence was written at 207.90 and would print 24.3% under a price of 209.96.
  const pct1 = (x: number) => (Math.round(x * 1000) / 10).toFixed(1) + '%';
  const za = b.bands.filter(z => z.tone === 'a')[0];
  const zb = b.bands.filter(z => z.tone === 'b')[0];
  const benefit = za && zb && price < za.low && price > zb.high
    ? 'أقل من تقدير ' + za.short + ' بـ' + pct1(1 - price / za.low) + '، وأعلى من تقدير ' + zb.short + ' بـ' + pct1(price / zb.high) + '.'
    : b.benefit;
  const top = f.chips.filter(c => c.place === 'top');
  const risk = f.chips.filter(c => c.place === 'risk');
  // THE RECORD'S OWN TEXT IS READ OFF THE CARD, NOT COPIED INTO THE FACE. A generated face carries only its shapes; the
  // study lines and the method sentence are already in the pb card this component was handed, so 121 faces do not carry
  // 121 copies of their own paragraphs and a corrected line cannot drift from the card it came from.
  const detailLines: string[] = f.detail && f.detail.lines && f.detail.lines.length ? f.detail.lines : (Array.isArray(d && d.lines_ar) ? d.lines_ar.map(String) : []);
  const detailLabel = (f.detail && f.detail.label) || 'التفصيل';
  const methodText = (f.method && f.method.text) || String((d && d.method_ar) || '').trim();
  const methodLabel = (f.method && f.method.label) || 'طريقة الحساب';
  const cut = (x: any) => dateAr(String(x || '')).split(' ').slice(1).join(' ');
  const pD = cut((d && d.price_date) || pdt);
  // THE READER IS TOLD THE PRICE DATE AND THE PERIOD THE ACCOUNTS COVER, and both are read off the record (main, 31
  // December 2026). What stood here was a typed sentence whose second half printed base_date - 26 November for ISPH,
  // which is when the accounts were announced, not the date of the accounts, and a reader read it as the accounting
  // date. It was wrong on every card that carried it, and no gate could see it because the words were in this file
  // rather than in the record. The period now comes from statements_period_end and statements_period_months; a card
  // whose record carries no period says the price date alone rather than inventing one, and the length is printed only
  // when the record carries it as a number.
  const perEnd = d && d.statements_period_end ? cut(String(d.statements_period_end)) : '';
  const perMonths = d && Number(d.statements_period_months) > 0 ? Number(d.statements_period_months) : 0;
  const perClause = perEnd
    ? (perMonths ? '، وأحدث قوائم منشورة هي ' + perMonths + ' شهور حتى ' + perEnd : '، وأحدث قوائم منشورة حتى ' + perEnd)
    : '';
  return <section className="dc fc" aria-label="ملخص القرار" data-face={f.code}>
    <style>{CSS}</style>
    {head}
    <div className="fc-chips">
      <span className="fc-chip">نطاق تقديري</span>
      {top.map(c => <span className="fc-cell" key={c.key}>
        <span className={'fc-chip' + (c.tone === 'warn' ? ' w' : '')}>{c.text}</span>
        <Arrow rec={{ why: { [c.key]: c.why } }} limb={c.key} />
      </span>)}
    </div>
    <div className="dc-px"><bdi dir="ltr">{f2(price)}</bdi><small>{unit ? ' ' + unit : ''}، إقفال {dateAr(pdt)}</small></div>
    <CapitalReturns code={String((d && d.code) || f.code)} rec={capRec} />
    {/* A WITHHELD BAND IS A CARD RULE, NOT A LAYOUT (31 December 2026). multiples sets hold_no_headline when the price is
        more than twice the range high, and LegacyFinal6 withholds the range and the bar on that flag. The face drew
        them anyway. The flag is honoured HERE, inside the face, rather than by routing the card to the legacy render,
        so the card keeps its face and loses only the range. */}
    {/* A WITHHELD BAND SAYS WHY IT IS WITHHELD (31 December 2026). The legacy card prints the reason in the same
        words; a band that disappears without one is the same fault as a section that vanishes. */}
    {holdNo ? <p className="dc-ft" data-face-held="1">{T('السعر بعيد عن النطاق المحسوب بأكتر من 100%، فالنطاق مش بنعرضه لسهم ' + String((d && (d.name_ar || d.code)) || f.code) + '، ومفيش مقارنة بالشركات المشابهة نقدر نعرضها.')}</p> : <div className="fc-band" data-face-band="1">
      <div className="fc-bt">{b.title}<Arrow rec={{ why: { band: b.why } }} limb="band" /></div>
      <div className="fc-track" role="img" aria-label={'السعر ' + f2(price) + ' بين تقديرين'}>
        {b.bands.map((z, i) => <span key={i} className={'fc-z fc-z' + z.tone} style={{ left: X(z.low) + '%', width: Math.max(2, X(z.high) - X(z.low)) + '%' }} />)}
        <span className="fc-mk" style={{ left: X(price) + '%' }}><b dir="ltr">{f2(price)}</b></span>
      </div>
      <div className="fc-ax">
        {b.bands.map((z, i) => <span key={i} className={'fc-zl ' + (z.tone === 'a' ? 'za' : 'zb')}>
          <i /><span>{z.label}</span><b><bdi dir="ltr">{f2(z.low)}–{f2(z.high)}</bdi></b>
        </span>)}
      </div>
      <div className="fc-ben" data-face-gap="1">{T(benefit)}</div>
      {b.note ? <div className="fc-note">{b.note}</div> : null}
    </div>}
    {f.rows.map(r => <RowBlock key={r.key} r={r} peerKeep={r.key==='peers'?peerKeep:null} />)}
    {risk.length ? <div className="fc-chips" style={{ marginTop: 12 }}>
      {risk.map(c => <span className="fc-cell" key={c.key}>
        <span className={'fc-chip' + (c.tone === 'warn' ? ' w' : '')}>{c.text}</span>
        <Arrow rec={{ why: { [c.key]: c.why } }} limb={c.key} />
      </span>)}
    </div> : null}
    <div className="fc-taps">
      {detailLines.length ? <details className="cr-arrow cr-arrow2" data-arrow="lines">
        <summary aria-label={detailLabel}><span className="cr-arrow2-l">{detailLabel}</span><i className="cr-chev" aria-hidden="true" /></summary>
        <div className="cr-arrow-b"><ol>{detailLines.map((t, i) => <li key={'d' + i}>{t}</li>)}</ol></div>
      </details> : null}
      {methodText ? <details className="cr-arrow cr-arrow2" data-arrow="method">
        <summary aria-label={methodLabel}><span className="cr-arrow2-l">{methodLabel}</span><i className="cr-chev" aria-hidden="true" /></summary>
        <div className="cr-arrow-b"><p className="cr-arrow-l">{methodText}</p></div>
      </details> : null}
    </div>
    <p className="dc-ft">{pD ? 'الأرقام على إقفال ' + pD : 'الأرقام على الإقفال المسجل'}{perClause}.</p>
    {foot}
  </section>;
}
