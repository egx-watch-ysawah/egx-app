import { useEffect, useState } from 'react';
import { STATUS_SHORT } from './canonicalNames';
// A held card is a fact about the card, not about its price series. fairvalue/card_status.json is the record the
// list badge already reads; the stock page has to read the same file, because the price-quality rule only fires on
// some held codes. A held code with a clean series (in_window false, valuation_hold clear) would otherwise print a
// full valuation and nothing would stop it. This is the second, independent gate.
export const HELD_WORD = 'التقييم موقوف';
export type HeldState = { codes: Set<string>; asOf: string };
const dm = (iso: string) => (/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(iso) ? iso.slice(8, 10) + '/' + iso.slice(5, 7) : '');
// One sentence, two places: the list badge and the page banner print this exact string. A cause that already opens
// with the state word is the sentence and stays as written; any other cause follows the state word; a code with no
// Arabic cause yet prints the state word alone rather than a cause nobody wrote.
export const heldText = (short: string | undefined, asOf: string) => {
  const c = String(short || '').trim();
  const d = dm(String(asOf || ''));
  const head = c ? (c.indexOf(HELD_WORD) === 0 ? c : HELD_WORD + ' — ' + c) : HELD_WORD;
  return head + (d ? ' · ' + d : '');
};
// The withheld set is the file's own list of rows whose status is withhold. Parsed once, here, so the page and the
// list badge cannot disagree about which codes are held.
export const heldStateOf = (j: any): HeldState => {
  const rows = (j && j.rows) || {};
  const codes = new Set<string>(Object.keys(rows).filter(k => rows[k] && rows[k].status === 'withhold').map(k => k.toUpperCase()));
  return { codes, asOf: String((j && j.as_of) || '') };
};
let P: Promise<HeldState | null> | null = null;
const bust = () => Math.floor(Date.now() / 300000);
export const loadHeld = (): Promise<HeldState | null> => P || (P = fetch('fairvalue/card_status.json?t=' + bust(), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).catch(() => null).then((j: any) => {
  return heldStateOf(j);
}));
export function useHeld(): HeldState | null {
  const [s, setS] = useState<HeldState | null>(null);
  useEffect(() => { let on = true; loadHeld().then(x => { if (on) setS(x); }); return () => { on = false; }; }, []);
  return s;
}
export const isHeld = (h: HeldState | null, code: string) => !!(h && h.codes.has(String(code || '').toUpperCase()));
// The Arabic cause comes from the checked table, read directly rather than through the static guarded() list: a code the
// pipeline withholds has to print its cause even if nobody added it to a hand-kept set. A code with no Arabic cause yet
// prints the state word alone.
export const heldCause = (code: string) => { const c = STATUS_SHORT[String(code || '').toUpperCase()]; return typeof c === 'string' && c.trim() ? c : undefined; };
export const heldLine = (h: HeldState | null, code: string) => heldText(heldCause(code), h ? h.asOf : '');
