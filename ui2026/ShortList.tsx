import React from 'react';
// The FRA's published list of the 80 securities that may be lent and sold short from 17 December 2026.
// fairvalue/short_sellable.json prints issuer names, not tickers, so a code is on this list because its issuer name
// matched; the row keeps the name it matched on and the page prints only that the stock is one of the 80 on the
// published list. The list is the trigger for the caveat: a code on it carries the caveat, a code off it does not, so
// no page needs editing when the list changes.
export type ShortRow = { n: number; name_printed: string; code: string | null; match: string; matched_on?: string };
export type ShortFile = { source?: { publisher?: string; date?: string; url?: string; title?: string }; rows: ShortRow[] };
let SP: Promise<ShortFile | null> | null = null;
const load = () => SP || (SP = fetch('fairvalue/short_sellable.json?t=' + Date.now(), { cache: 'no-store' })
  .then(r => (r.ok ? r.json() : null)).catch(() => null)
  .then((j: any) => (j && Array.isArray(j.rows) && j.rows.length ? (j as ShortFile) : null)));
export function useShortList(): ShortFile | null | undefined {
  const [f, setF] = React.useState<ShortFile | null | undefined>(undefined);
  React.useEffect(() => { let on = true; load().then(x => { if (on) setF(x); }); return () => { on = false; }; }, []);
  return f;
}
export const shortRow = (f: ShortFile | null | undefined, k: string): ShortRow | null => (f ? f.rows.find(r => r && r.code === k) || null : null);
const M = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
export const arDate = (iso?: string): string => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || '')); return m ? Number(m[3]) + ' ' + M[Number(m[2]) - 1] + ' ' + m[1] : String(iso || ''); };
// The caveat says what we do not hold, not what the signal does: a borrowed sale and an owned sale print identically,
// and nothing in our data says who sold. It must never read as if the signal already accounts for borrowing.
export const SHORT_CAVEAT_AR = 'مش بنعرف نفرّق بين سهم مستلف اتباع وسهم مملوك اتباع: الاتنين بيظهروا في نفس الحجم، ومفيش في بياناتنا حاجة تقول مين باع. فالإشارة دي بتقيس ضغط التداول على السهم، ومش بتقول إن البيع كان على المكشوف ولا لأ.';
// The membership fact, on the stock's own page. It names the date and the publisher, and it says the stock is one of
// the 80 on the published list - it does not say the FRA approved this stock, and the match basis stays in the data.
export function ShortListNote({ k }: { k: string }) {
  const f = useShortList(); const r = shortRow(f, k);
  if (!r || !f) return null;
  const from = arDate(f.source?.date);
  return <p className="eg-note" data-short-list={k}>
    السهم ده واحد من <bdi dir="ltr">{f.rows.length}</bdi> ورقة مالية على قائمة هيئة الرقابة المالية المسموح إقراضها والبيع على المكشوف من 17 ديسمبر 2026
    {from ? <> (إعلان الرقابة المالية {from})</> : null}
    {f.source?.url ? <> · <a href={f.source.url} target="_blank" rel="noreferrer">القائمة</a></> : null}
  </p>;
}
// The tag on a row: short, and never the word «مسموح» on its own.
export function ShortTag({ k }: { k: string }) {
  const f = useShortList(); const r = shortRow(f, k);
  if (!r) return null;
  return <span data-short-tag={k} style={{ display: 'inline-block', flex: '0 0 auto', width: 'max-content', alignSelf: 'center', marginInlineStart: 8, padding: '1px 7px', borderRadius: 6, border: '1px solid #3a4350', color: '#b4bac4', fontSize: 11, lineHeight: 1.7, whiteSpace: 'nowrap' }}>مسموح اقتراضه</span>;
}
// The caveat, attached to the list once rather than repeated into 80 stocks' prose.
export function ShortCaveat() {
  const f = useShortList();
  if (!f || !f.rows.length) return null;
  return <div data-short-caveat="1" style={{ margin: '10px 0', padding: '10px 12px', borderRadius: 12, background: '#0b0f12', border: '1px solid #1e252f', fontSize: 12.5, lineHeight: 1.8, color: '#b4bac4' }}>
    <b style={{ display: 'block', color: '#edeef0', fontSize: 13, marginBottom: 2 }}>قائمة الاقتراض: <bdi dir="ltr">{f.rows.length}</bdi> سهم، والقائمة تسري من 17 ديسمبر 2026</b>
    <span style={{ display: 'block' }}>{SHORT_CAVEAT_AR}</span>
  </div>;
}
