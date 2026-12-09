import React, { useEffect, useState } from 'react';
import { getLc, FLAG } from './HomePanel';

// Status of one stock's last close in the static last-close snapshot. Renders nothing when confirmed or when the file is missing.
export function useLcStatus(code?: string): { text: string; date: string } | null {
  const [lc, setLc] = useState<any>(null);
  useEffect(() => { let on = true; getLc().then(l => on && setLc(l)); return () => { on = false; }; }, []);
  const st = code && lc && lc.stocks && lc.stocks[code.toUpperCase()] && lc.stocks[code.toUpperCase()].status;
  const txt = st && st !== 'confirmed' ? FLAG[st] : ''; // unknown status: no tag rather than 'غير مؤكد'
  return txt ? { text: txt, date: String(lc.session_date || '') } : null;
}
// small = inline tag for list rows. Default = one line for the stock page header.
export function LcFlag({ code, small, closeDate }: { code?: string; small?: boolean; closeDate?: string }) {
  const f = useLcStatus(code);
  if (!f) return null;
  // The snapshot flag belongs to the snapshot's own session: when the page's close is another date (the 6 portfolio stocks after Starta's last bar), the flag is not about that close, so it is not shown.
  if (closeDate && /^\d{4}-\d{2}-\d{2}/.test(String(closeDate)) && /^\d{4}-\d{2}-\d{2}/.test(String(f.date)) && String(closeDate).slice(0, 10) !== String(f.date).slice(0, 10)) return null;
  return small ? <em className="hp-fl"> · {f.text}</em>
    : <p className="lc-fl">{f.text}: إقفال {/^\d{4}-\d{2}-\d{2}/.test(String(f.date)) ? String(f.date).slice(8, 10) + '/' + String(f.date).slice(5, 7) : f.date}. {f.text === 'مصدر واحد' ? 'السعر جاي من مصدر واحد، ومفيش مصدر تاني نقارن بيه.' : 'السعر مش متطابق بين المصدرين، فاعتبره تقريبي.'}</p>;
}
