import { useEffect, useState } from 'react';

// signals_provisional.json: provisional (preliminary-candle) signals + build facts. Display only; never counted.
export type Prov = { build: any; note_ar: string; entries: any[]; flowPaused: boolean; flowLabel: string };
let P: { at: number; p: Promise<Prov | null> } | null = null;
const cairoToday = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Cairo' });
const load = (): Promise<Prov | null> => {
  if (P && Date.now() - P.at < 60000) return P.p;
  const p = fetch('signals_provisional.json?t=' + Math.floor(Date.now() / 60000), { cache: 'no-store' }).then(r => (r.ok ? r.json() : null)).then((j: any) => {
    if (!j || !j.build || typeof j.build !== 'object') return null;
    const b = j.build; const fl = b.flow && typeof b.flow === 'object' ? b.flow : null;
    // provisional entries only when the file is for today's session, after the last official close, and its basis is preliminary
    const live = j.preliminary === true && b.basis === 'preliminary' && String(b.signals_date || '') === cairoToday() && String(b.signals_date) > String(b.as_of_close || '');
    const entries = live && Array.isArray(j.entries) ? j.entries.filter((e: any) => e && e.status === 'preliminary' && (e.signal === 'breakout60' || e.signal === 'rsi30') && !e.locked_combo && e.code && typeof e.price === 'number' && String(e.fired_at) === String(b.signals_date)) : [];
    return { build: b, note_ar: String(j.note_ar || ''), entries, flowPaused: !!fl && fl.status === 'paused', flowLabel: fl ? 'إشارات السيولة موقوفة: آخر بيانات ' + (/^(\d{4})-(\d{2})-(\d{2})/.test(String(fl.last_data_date || '')) ? String(fl.last_data_date).replace(/^(\d{4})-(\d{2})-(\d{2}).*$/, (_m: string, y: string, mo: string, d: string) => +d + '/' + +mo + '/' + y) : 'غير معروف') + '. بتتحدث لما بيانات البورصة الرسمية توصل.' : '' } as Prov;
  }).catch(() => null);
  P = { at: Date.now(), p }; return p;
};
export function useProv(): Prov | null {
  const [f, setF] = useState<Prov | null>(null);
  useEffect(() => { let on = true; load().then(x => on && setF(x)); const t = setInterval(() => load().then(x => on && setF(x)), 120000); return () => { on = false; clearInterval(t); }; }, []);
  return f;
}
