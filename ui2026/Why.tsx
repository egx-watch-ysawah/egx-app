import React from 'react';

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
export type WhyRec = { why?: Record<string, WhyEntry> | null; drawer_notes?: string[] | null; drawer_notes_short?: string[] | null };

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

export function whyLines(rec: WhyRec, limb: string): { short: string[]; full: string[]; optedIn: boolean } {
  const s = structured(rec, limb);
  const optedIn = !!(rec && rec.why && typeof rec.why === 'object');
  if (s && s.short.length === 3) return { short: s.short, full: s.full.length === 3 ? s.full : [], optedIn };
  const t = tagged(rec, limb);
  if (t.short.length === 3) return { short: t.short, full: t.full.length === 3 ? t.full : [], optedIn };
  if (t.full.length === 3) return { short: t.full, full: [], optedIn };
  return { short: [], full: [], optedIn };
}

export function Arrow({ rec, limb }: { rec: WhyRec; limb: string }) {
  const { short, full, optedIn } = whyLines(rec, limb);
  if (short.length !== 3) {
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
        {short.map((l, i) => <p key={i} className="cr-arrow-l">{l}</p>)}
        {full.length ? (
          <details className="cr-arrow cr-arrow2" data-arrow-detail={limb}>
            <summary aria-label="التفصيل"><span className="cr-arrow2-l">التفصيل</span><i className="cr-chev" aria-hidden="true" /></summary>
            <div className="cr-arrow-b">
              {full.map((l, i) => <p key={i} className="cr-arrow-l">{l}</p>)}
            </div>
          </details>
        ) : null}
      </div>
    </details>
  );
}
