// The two small pieces of scen.tsx that screens import without the team/study data behind them.
import React from 'react';

export const Use = ({ children }: { children: React.ReactNode }) => <p className="eg-use"><b>ده بيفيدك في إيه؟</b> {children}</p>;

// Honest freshness note: "delayed up to 20 minutes" only when the snapshot really is that recent.
export function stampNote(iso?: string, bound = 20): string {
  const t = iso ? Date.parse(iso) : NaN;
  if (!Number.isFinite(t)) return 'مش لحظي';
  if ((Date.now() - t) / 60000 <= bound) return 'آخر لقطة من أقل من ' + bound + ' دقيقة، مش لحظي';
  const h = Number(new Date(t).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', hour12: false }));
  const mm = Number(new Date(t).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }).replace(':', '')) ;
  if (mm >= 1420) return 'إقفال آخر جلسة، السوق مقفول، مش لحظي';
  return h < 10 ? 'قبل فتح السوق (10:00): آخر لقطة معانا، مش لحظي' : 'آخر لقطة معانا، أقدم من ' + bound + ' دقيقة، مش لحظي';
}
