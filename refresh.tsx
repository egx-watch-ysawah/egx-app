import React, { useState } from 'react';
import { useStarta, loadStarta, getFeed, sourceState, disagree, inSessionNow, marketOpenNow } from './feed';
import { stampNote } from './scen';
const hm = (iso?: string) => { try { return new Date(iso as string).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit' }); } catch { return ''; } };
const dmS = (iso?: string) => { try { return new Date(iso as string).toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); } catch { return ''; } };
// Manual refresh: reloads the price feed on demand and says honestly what came back.
export function RefreshBar({ at, src, none, closeDate, closeOnly, baseText, tvOnly }: { tvOnly?: boolean; baseText?: string; at?: string | null; src?: 'starta' | 'tv' | null; none?: boolean; closeDate?: string; closeOnly?: boolean } = {}) {
  const f0 = useStarta();
  const viaLp = src === 'tv' && !!at; // the board says which source its stamp comes from
  const f = at ? { at: at as string } : f0; // a board or list that passes its own stamp gets that stamp on both lines
  const [st, setSt] = useState<'idle' | 'load' | 'new' | 'same' | 'fail'>('idle');
  const [when, setWhen] = useState('');
  const go = async () => {
    if (st === 'load') return;
    setSt('load');
    const before = getFeed();
    const sig = (x: any) => x ? x.at + '|' + Object.keys(x.rows).map(k => k + x.rows[k].price).join(',') : '';
    const b = sig(before);
    const after = await loadStarta(true);
    window.dispatchEvent(new Event('egx-refresh'));
    await new Promise(r => setTimeout(r, 700));
    setWhen(new Date().toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit' }));
    setSt(!after ? 'fail' : sig(after) !== b ? 'new' : 'same');
  };
  const snap = f ? hm(f.at) : '';
  const msg = none && st !== 'load' && st !== 'fail' ? (st === 'idle' ? 'اضغط تحديث تجرب تاني.' : 'اتحدّث الساعة ' + when + '. لسه مفيش أسعار لحظية للأسهم دي.')
    : st === 'load' ? 'بيحدّث الأسعار...'
    : st === 'fail' ? 'مقدرتش أوصل للمصدر دلوقتي. لسه معروض آخر بيانات اتحمّلت.'
    : st === 'new' ? 'اتحدّث الساعة ' + when + '. آخر لقطة لأسعار الأسهم ' + snap + '.'
    : st === 'same' ? 'مفيش جديد من المصدر الساعة ' + when + '. آخر لقطة لأسعار الأسهم ' + snap + '.'
    : closeOnly && !inSessionNow() && closeDate ? 'الأسعار والتغيّر لإقفال ' + closeDate + '، ومفيش لقطة أحدث للأسهم دي.'
    : f ? (!inSessionNow() && closeDate ? 'آخر لقطة سعر ' : 'آخر لقطة لأسعار الأسهم ') + snap + (inSessionNow() ? (marketOpenNow() ? '' : '، السوق قفل') + ' · ' + stampNote(f.at, viaLp ? 30 : 20) : ' (' + dmS(f.at) + ')' + (closeDate ? '، والتغيّر من إقفال ' + closeDate : baseText ? '، ' + baseText : '، السوق مقفول')) : 'لسه ما اتحملتش لقطة أسعار.';
  const bothOk = sourceState.starta === 'ok' && sourceState.tv === 'ok'; // one statement about sources, built from what is actually reachable (never "no second source" next to a comparison)
  const srcLine = none ? '' : tvOnly && viaLp ? 'لقطة الأسعار من TradingView (متأخر 15 دقيقة)' + (sourceState.starta === 'ok' ? '، وStarta Markets مش بيدي نسبة للأسهم دي' : '، وStarta Markets مردّش دلوقتي') : bothOk ? 'مصدر لقطة الأسعار: Starta Markets وTradingView (متأخر 15 دقيقة)' + (disagree.length ? '' : '، وبنقارن بينهم') : sourceState.starta === 'ok' ? 'مصدر لقطة الأسعار: Starta Markets' : sourceState.tv === 'ok' ? 'Starta Markets مش جاهز، لقطة الأسعار من TradingView (متأخر 15 دقيقة)، ومفيش مصدر تاني نقارن بيه' : sourceState.starta === 'down' ? 'المصدرين مش جاهزين دلوقتي' : viaLp ? 'لقطة الأسعار من TradingView (متأخر 15 دقيقة)' : '';
  const dis = disagree.length ? ' المصدرين مختلفين في ' + disagree.length + ' سهم بأكتر من 1.5% (ممكن يكون فرق توقيت)، والمعروض الأحدث.' : '';
  return <div className="rf-bar">
    <button type="button" className={'rf-btn' + (st === 'load' ? ' spin' : '')} onClick={go} disabled={st === 'load'} aria-label="تحديث الأسعار">
      <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.6-5.9" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/><path d="M20 4v5h-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
      <span>تحديث</span>
    </button>
    <small className="rf-msg" role="status" aria-live="polite">{msg}{srcLine ? <><br />{srcLine}.</> : null}{dis}</small>
  </div>;
}
