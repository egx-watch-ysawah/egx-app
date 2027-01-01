import React from 'react';
import { whyFromRecord } from './whyFromRecord';

// ONE ARROW, ONE PLACE (main, 28 December 2026, after Youssef asked for it twice). A number shows alone on the face, a
// small chevron sits beside it, one tap opens that number's three one-line answers - what it means, what it affects,
// what it is compared with - and a second tap closes them. Never a paragraph: a paragraph behind a tap is still a
// paragraph. This lived inside CapitalReturns, which meant a second card wanting the same arrow would have written a
// second copy of it. It lives here now so every card mounts the same control.
//
// TWO SOURCES, AND THE STRUCTURED ONE WINS. The record can carry `why` keyed by the number: { roce: { short: [3],
// full: [3] }, fcf: {...} }. That is the shape new records should use, because a missing key is visible as missing.
// The tagged-prose fallback (drawer_notes_short / drawer_notes carrying «(العائد)» and «(التدفق الحر)») is kept only
// for the cards already written that way: one missing bracket there and the arrow vanishes with no error anywhere,
// which is the fault this whole evening was about, in a different costume.
//
// A NUMBER WITH NO ANSWERS IS VISIBLE AS MISSING, NOT SILENTLY ARROWLESS. A page that carries a `why` object has opted
// in, so on that page every number this component is mounted for shows either its arrow or the missing marker. A page
// with no `why` object at all is not on the scheme yet and shows nothing, which is the old behaviour rather than 226
// pages growing a marker overnight.
export type WhyEntry = { short?: string[] | null; full?: string[] | null };
export type WhyRec = { why?: Record<string, WhyEntry> | null; drawer_notes?: string[] | null; drawer_notes_short?: string[] | null;
  unit?: string | null; source?: string | null };

const ARABIC = /[\u0600-\u06FF]/;
const arOnly = (v: unknown): string => (typeof v === 'string' && ARABIC.test(v) ? v : '');

export const LIMB_TAG: Record<string, string> = { roce: 'العائد', roe: 'العائد', fcf: 'التدفق الحر' };
const LINE_PREFIX: [string, string][] = [['معناها', 'means'], ['بتأثر', 'affects'], ['مقارنة', 'compared']];

const clean = (a: unknown): string[] => (Array.isArray(a) ? a.map(arOnly).filter((x: string) => !!x) : []);

function structured(rec: WhyRec, limb: string): { short: string[]; full: string[] } | null {
  const w = rec && rec.why;
  if (!w || typeof w !== 'object') return null;
  const e = (w as Record<string, WhyEntry>)[limb];
  if (!e || typeof e !== 'object') return null;
  return { short: clean(e.short), full: clean(e.full) };
}

function tagged(rec: WhyRec, limb: string): { short: string[]; full: string[] } {
  const tag = LIMB_TAG[limb];
  const pick = (src: unknown): string[] => {
    const raw = clean(src);
    const mine = raw.filter((n: string) => !!tag && n.indexOf('(' + tag + ')') >= 0);
    const out: string[] = [];
    for (const [prefix] of LINE_PREFIX) {
      const hit = mine.find((n: string) => n.trim().startsWith(prefix));
      if (hit) out.push(hit.trim());
    }
    return out;
  };
  return { short: pick(rec && rec.drawer_notes_short), full: pick(rec && rec.drawer_notes) };
}

export function whyLines(rec: WhyRec, limb: string, code?: string): { short: string[]; full: string[]; optedIn: boolean } {
  if (!isPilot(code)) return { short: [], full: [], optedIn: false };
  const s = structured(rec, limb);
  const optedIn = !!(rec && rec.why && typeof rec.why === 'object');
  if (s && s.short.length === 3) return { short: s.short, full: s.full.length === 3 ? s.full : [], optedIn };
  const t = tagged(rec, limb);
  if (t.short.length === 3) return { short: t.short, full: t.full.length === 3 ? t.full : [], optedIn };
  if (t.full.length === 3) return { short: t.full, full: [], optedIn };
  // THE TEMPLATE, FOR A RECORD THAT CARRIES NO WRITTEN ANSWERS (main, 1 January 2027). On the served build at 02:18 EET
  // 1 of 226 ready records carried a `why` object, so 225 cards mounted no arrow at all. The record already holds what
  // two of the three answers need - the period and the figure, the threshold or the prior - and the third is the
  // metric's definition, which is one sentence for every card that prints it. whyFromRecord builds the three from the
  // record's own fields and names an answer it cannot build rather than leaving a line out or borrowing one.
  // It only runs for a record that looks like a capital-returns record: CardFace passes a synthetic {why:{...}} with no
  // figures behind it, and deriving from that would print three named absences on every card in the app.
  // ONE STOCK FIRST (main, 1 January 2027): the template renders for the pilot code only until the three sentences have
  // been read and approved. Removing a code from this list is the rollout; it is one line.
  const looksLikeRecord = !!(rec && ((rec as any).roce || (rec as any).fcf || (rec as any).period_months || (rec as any).statement_date))
    && PILOT_RECORDS.indexOf(String(code || '').toUpperCase()) >= 0;
  if (looksLikeRecord) {
    const built = whyFromRecord(rec as any);
    const key = limb === 'roe' ? 'roce' : limb;
    const b = built[key];
    if (b && b.short.length === 3) return { short: b.short, full: b.full.length === 3 ? b.full : [], optedIn: true };
  }
  return { short: [], full: [], optedIn };
}

// THE FACE IS THREE ROWS OF FIGURES, NOT THREE SENTENCES IN A BOX (Youssef, 28 December 2026: «حلو بس الشكل بدائي اوي»,
// and his standing rule since the redesign: «كل حاجه محولها لشارتات وارقام افضل بكتير من كلام مرصوص»). The content is
// untouched - the record's three short lines and three full ones, word for word. What changes is the face: one row per
// question, a coloured edge and a mark so the eye sorts the three before reading a word, and every figure lifted out of
// its sentence and set in its own weight so a reader can take the number without the line around it. The label the card
// already printed is stripped from the row, because a row that repeats it adds nothing.
// ONE LINE PER ROW, AND THE BUDGET IS THE COMPONENT'S (main, 28 December 2026). A row that grows to fit whatever the
// record gives it turns the face back into prose on the next stock. The face clamps to one line at phone width and the
// coverage gate refuses a record whose face line runs past the budget, so an over-long line goes back to the writer
// instead of stretching the card. Forty-two characters is what a 360px row holds after the mark, the gap and the
// padding; التفصيل carries the rest.
type Kind = { key: string; mark: string; cls: string; prefix: string };
const KINDS: Kind[] = [
  { key: 'means', mark: '◼', cls: 'why-m', prefix: 'معناها' },
  { key: 'affects', mark: '▲', cls: 'why-a', prefix: 'بتأثر' },
  { key: 'compared', mark: '⇄', cls: 'why-c', prefix: 'مقارنة' },
];
const NUM = /([\u0660-\u0669\u06F0-\u06F9\d][\u0660-\u0669\u06F0-\u06F9\d\u066B\u066C\u060C.,]*)(\s*[\u066A%])?/;
function kindOf(line: string): Kind {
  const t = line.trim();
  return KINDS.find(k => t.startsWith(k.prefix)) || KINDS[0];
}
function bodyOf(line: string): string {
  const k = kindOf(line);
  let t = line.trim();
  if (t.startsWith(k.prefix)) t = t.slice(k.prefix.length).trim();
  t = t.replace(/^(بـ|ب|على|عن)\s*/, '');
  t = t.replace(/^\([^)]*\)\s*[:：]?\s*/, '');
  return t.trim();
}
function split(t: string): { text: string; nums: string[] } {
  const nums: string[] = [];
  let rest = t; let text = '';
  for (;;) {
    const m = NUM.exec(rest);
    if (!m || m.index === undefined) { text += rest; break; }
    text += rest.slice(0, m.index);
    nums.push(m[1] + (m[2] ? m[2].trim() : ''));
    rest = rest.slice(m.index + m[0].length);
    if (!rest) break;
  }
  return { text: text.replace(/\s+/g, ' ').trim(), nums };
}
const NUMG = new RegExp(NUM.source, 'g');
// THE FIGURE STAYS WHERE THE SENTENCE PUT IT (main, 28 December 2026): the number is set in the home page's figure
// treatment - tabular numerals, one step up, the weight of .hp-v - without moving out of the words that explain it.
// Pulling it into a column reordered it and broke the sentence; this only changes how it is set.
function markNums(s: string) {
  const out: Array<string | JSX.Element> = [];
  let last = 0; let m: RegExpExecArray | null;
  NUMG.lastIndex = 0;
  while ((m = NUMG.exec(s)) !== null) {
    if (!m[0]) { NUMG.lastIndex++; continue; }
    if (m.index > last) out.push(s.slice(last, m.index));
    out.push(<span key={m.index} className="why-num">{m[0]}</span>);
    last = m.index + m[0].length;
  }
  if (last < s.length) out.push(s.slice(last));
  return out;
}
function Rows({ lines, face }: { lines: string[]; face?: boolean }) {
  return (
    <div className={'why-grid' + (face ? ' why-grid-face' : '')}>
      {lines.map((l, i) => {
        const k = kindOf(l);
        // THE FACE IS THE GRID; التفصيل IS NOT. A detail line carries many figures, and a 72px figure column turns them
        // into a stack of one number per line - three detail rows measured 1102, 1516 and 1372 pixels tall. The grid is
        // the shape of a glance, not of a paragraph: the detail keeps its sentence.
        if (!face) {
          return (
            <div key={i} className="why-detail" data-why-row={k.key}>
              <b>{k.prefix}</b> <span>{bodyOf(l)}</span>
            </div>
          );
        }
        // THE SENTENCE STAYS A SENTENCE. Pulling the figures out of it and setting them in the last column reordered
        // them and broke the words («٩٠٫٥٥٫٨٨٪» and «على مليون رأس مال»), because an Arabic sentence's figures sit where
        // the sentence puts them and bidi does not survive being moved. So the face takes the home page's SURFACE and
        // type scale and keeps the line intact; the figure column is empty on these rows for the same reason the bar is
        // - there is nothing there that a column can carry without cutting the words.
        const { text } = split(bodyOf(l));
        // THE HOME PAGE'S ROW, SHAPE ONLY (main, 28 December 2026): name and its small line, an empty measure column
        // where there is nothing to measure, and the figure at the end. Same words, same numbers, new positions - no
        // bar invented for a row that has nothing to measure.
        return (
          <div key={i} className="hp-r why-row" data-why-row={k.key} data-why-len={bodyOf(l).length}>
            <span className="why-n"><b>{k.prefix}</b><small><bdi>{markNums(bodyOf(l))}</bdi></small></span>
          </div>
        );
      })}
    </div>
  );
}


// THE DRAWER CARRIES WHERE THE SCALE CAME FROM (main, 1 January 2027). The face prints the unit beside the figure, which
// tells a reader what scale to read; this line tells them where it came from, which is the question a reader checking us
// against the filing actually asks. It lived in a local Why() in CapitalReturns.tsx that nothing rendered after the arrow
// moved here, so the statement's own wording of the unit reached nobody.
function unitLine(rec: WhyRec): string {
  const u = String(rec?.unit || '').trim();
  if (!u) return '';
  const b = String(rec?.source || '').split('/').filter(Boolean).pop() || '';
  return u + ' في القوائم' + (b ? ' · من ' + b : '');
}

// A NEW FORMAT GETS A ONE-STOCK PILOT (Youssef's standing instruction, carried by main 1 January 2027). The arrow is a
// new format, so the list gates BOTH ways its three lines can arrive - a why object and the tagged drawer_notes
// fallback - because two ways in and one gate is the only shape that holds. A record not on this list mounts no arrow.
// The list is the one thing here that is not derived: it is a decision, and it lives where the component can read it.
// EXTENDED, NOT ENDED (main, 1 January 2027). The pilot was ABUK alone, and ABUK's notes are untagged, so the pilot drew
// nothing on any page - the format has been built, wired, tested and never seen. SMFR and UPMS are the two records whose
// notes were read line by line and whose numbers are proved against their statements, so they are the next two stocks for
// a format nobody has looked at. Whether the list goes and every record with tagged notes draws is a decision about 150
// cards and it is open: it belongs with the reader once he has seen two.
export const PILOT_RECORDS: string[] = ['ABUK', 'SMFR', 'UPMS'];
// ONE LIST, ONE PREDICATE (main, 1 January 2027): the lines and the mount ask the same question, so a measurement that
// calls whyLines() is a measurement of what renders rather than of one half of it. No code means no gate: CardFace and
// LivePrice mount their own arrows from data they build, and they are not this surface.
export function isPilot(code?: string): boolean {
  return !code || PILOT_RECORDS.indexOf(String(code).toUpperCase()) >= 0;
}

export function Arrow({ rec, limb, barNote, code }: { rec: WhyRec; limb: string; barNote?: string; code?: string }) {
  if (!isPilot(code)) return null;
  const { short, full, optedIn } = whyLines(rec, limb, code);
  const ul = unitLine(rec);
  if (short.length !== 3) {
    // A RECORD WITH NO ANSWERS STILL HAS A DRAWER IF IT KNOWS ITS SCALE (main, 1 January 2027). The unit line moved here
    // from a dead component, and this early return is the same condition that made the old one unreachable: a card with
    // no why object mounted no arrow, so a unit line that only lives inside the arrow would have been dead a second
    // time. Where the scale came from is a fact a reader asks for whether or not the number's own answers are written.
    if (ul) {
      return (
        <details className="cr-arrow" data-arrow={limb} data-arrow-unit-only="1">
          <summary aria-label="اشرحلي"><i className="cr-chev" aria-hidden="true" /></summary>
          <div className="cr-arrow-b">
            <p data-drawer-unit="1"><b>الوحدة:</b> {ul}</p>
            {limb === 'fcf' && barNote ? <p data-drawer-bar="1"><b>الشريط:</b> {barNote}</p> : null}
          </div>
        </details>
      );
    }
    // The page is on the scheme and this number has no answers yet: say so, do not vanish.
    if (!optedIn) return null;
    return (
      <span className="cr-arrow cr-why-missing" data-why-missing={limb} title="التفسير لسه مش مكتوب للرقم ده">
        <i className="cr-chev" aria-hidden="true" />
      </span>
    );
  }
  return (
    <details className="cr-arrow" data-arrow={limb}>
      <summary aria-label="اشرحلي"><i className="cr-chev" aria-hidden="true" /></summary>
      <div className="cr-arrow-b">
        <Rows lines={short} face />
        {ul ? <p data-drawer-unit="1"><b>الوحدة:</b> {ul}</p> : null}
        {limb === 'fcf' && barNote ? <p data-drawer-bar="1"><b>الشريط:</b> {barNote}</p> : null}
        {full.length ? (
          <details className="cr-arrow cr-arrow2" data-arrow-detail={limb}>
            <summary aria-label="التفصيل"><span className="cr-arrow2-l">التفصيل</span><i className="cr-chev" aria-hidden="true" /></summary>
            <div className="cr-arrow-b">
              <Rows lines={full} />
            </div>
          </details>
        ) : null}
      </div>
    </details>
  );
}
