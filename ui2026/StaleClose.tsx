// One sentence, one look, one place to change it. Rendered under the price wherever the reader is
// shown a close date: the summary price card and the closed/held card. Both use the same conditions,
// so the line appears on a stale close and disappears the moment the close is current.
// It is only as good as egx_holidays.json: the day after a holiday nobody has entered yet, the
// expected session comes out one weekday early and the line would show when it should not.
import React from 'react';
import { lastExpectedSession, staleCloseLine } from './session';

export function StaleClose({ date }: { date?: string }) {
  const line = staleCloseLine(date, lastExpectedSession());
  return line ? <p className="sm-stale">{line}</p> : null;
}
