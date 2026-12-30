// The card-face registry: one entry per stock whose face has been converted from prose to shapes.
//
// A code with no entry here renders exactly as it did before - the pilot is scoped by this object and by nothing else,
// so adding a stock cannot change another stock's card. The face is bundled rather than fetched (one import, no flash
// of the old paragraphs while a request lands); when the rollout reaches 220 stocks the entries move to per-code files
// and the component reads them the way pbcard.ts reads a card, which is a change of transport, not of shape.
//
// WHAT A FACE MUST CARRY, in Youssef's words: «مش عاوز اشوف اشكال براجراف», «اهم حاجه الكلام يكون مختصر وسطر تحته
// الاستفاده ازاي», and every arrow opens what it means, what it affects and what it compares with, one line each.
// So each row is {label, figure, shape, one-line benefit} and its explanation is three short lines plus a drawer.
import ADCI from './adci';
import { GENERATED } from './generated';

export type Why = { short: string[]; full: string[] };
export type PairBar = { now: number; ref: number; max?: number };
export type PeerBar = { name: string; value: number; own?: boolean };
export type Row = {
  key: string;
  label: string;
  value: string;
  unit?: string;
  was?: string;          // what the figure was, named in words: «كان 1,115»
  pct?: string;          // the change as a signed percentage, a pure LTR run: «+23%»
  chg_kind?: 'up' | 'down' | 'flat';
  bar?: PairBar;
  peer_bars?: PeerBar[];
  peer_held?: number;   // rows the record holds
  peer_drawn?: number;  // rows this face draws
  benefit: string;
  why: Why;
};
export type Chip = { key: string; place: 'top' | 'risk'; text: string; tone?: 'warn'; why: Why };
export type Band = {
  title: string;
  axis_min: number;
  axis_max: number;
  price: number;
  bands: { low: number; high: number; label: string; short: string; tone: 'a' | 'b' }[];
  benefit: string;
  note?: string;
  why: Why;
};
export type FaceSpec = {
  code: string;
  name_ar: string;
  as_of: string;
  band: Band;
  rows: Row[];
  chips: Chip[];
  detail?: { label: string; lines: string[] };   // absent: CardFace reads lines_ar off the card itself
  method?: { label: string; text: string };      // absent: CardFace reads method_ar off the card itself
};

export const FACES: Record<string, FaceSpec> = { ADCI, ...GENERATED };

export function faceOf(code: unknown): FaceSpec | null {
  const c = String(code || '').toUpperCase();
  return c && FACES[c] ? FACES[c] : null;
}
