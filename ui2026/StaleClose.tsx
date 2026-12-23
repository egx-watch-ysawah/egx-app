// One sentence, one look, one place to change it. Rendered under the price wherever the reader is shown a close date.
//
// THE COMPARISON IS THE CARD'S DATE AGAINST THE STORE ROW'S DATE FOR THE SAME CODE (main, 23 December 2026), not against
// the last expected session and never against whether the price moved. A flat price is not a young price: under the old
// rule a card that did not move and a card a week old both printed nothing, and a reader cannot tell them apart. The store
// row's date is read here rather than passed in, so every caller gets the same comparison without carrying it.
import React from 'react';
import { loadStoreIndex } from '../storeindex';
import { cardDateLine } from './session';
import { contOf } from './LivePrice';

export function StaleClose({ date, code }: { date?: string; code?: string }) {
  const [storeDate, setStoreDate] = React.useState('');
  React.useEffect(() => {
    let on = true;
    if (!code) { setStoreDate(''); return; }
    Promise.resolve(loadStoreIndex()).then((si: any) => {
      if (!on) return;
      const r = si && si.rows && si.rows[code];
      setStoreDate(r && typeof r.date === 'string' ? r.date : '');
    }).catch(() => {});
    return () => { on = false; };
  }, [code]);
  // ONE OF THEM SPEAKS, NOT BOTH (main, 23 December 2026). A code whose store row is behind the market already carries the
  // continuity line on its page - it names the missing sessions and says the price above is not today's - and that line
  // says the age AND the why. This sentence is for a card older than ITS OWN store row, a different gap: the card did not
  // follow a store that did advance. Where both could render, the continuity line wins and this one yields.
  const line = contOf(code || '') ? null : cardDateLine(date, storeDate);
  return line ? <p className="sm-stale">{line}</p> : null;
}
