import React, { useState } from 'react';
import { useStarta, loadStarta, getFeed, sourceState, fileAt, disagree, inSessionNow, marketOpenNow, marketPhaseNow } from './feed';
import { stampNote } from './scen_core';
const hm = (iso?: string) => { try { return new Date(iso as string).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit' }); } catch { return ''; } };
const dmS = (iso?: string) => { try { return new Date(iso as string).toLocaleDateString('en-GB', { timeZone: 'Africa/Cairo', day: '2-digit', month: '2-digit' }); } catch { return ''; } };
// Manual refresh: reloads the price feed on demand and says honestly what came back.
const afterCloseCairo = (iso: any): boolean => { const d = new Date(iso); if (!iso || isNaN(+d)) return false; const p: any = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(d).map(x => [x.type, x.value])); return +p.hour * 60 + +p.minute >= 14 * 60 + 45; };
export function RefreshBar({ at, src, none, closeDate, closeOnly, baseText, tvOnly, tvClose }: { tvClose?: { n: number; total: number; date: string }; tvOnly?: boolean; baseText?: string; at?: string | null; src?: 'starta' | 'tv' | null; none?: boolean; closeDate?: string; closeOnly?: boolean } = {}) {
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
  const tvc = tvClose && !inSessionNow() && tvClose.n > 0 && tvClose.date ? tvClose : null; const tvAll = !!tvc && tvc.n === tvc.total; const tvDm = tvc ? tvc.date.slice(8, 10) + '/' + tvc.date.slice(5, 7) : '';
  const snapTxt = tvAll ? 'إقفال ' + tvDm + ' من TradingView' : 'آخر لقطة لأسعار الأسهم ' + snap; // after the close a list whose rows all have a TradingView close row says "إقفال", not "لقطة"
  const msg = none && st !== 'load' && st !== 'fail' ? (st === 'idle' ? 'اضغط تحديث تجرب تاني.' : 'اتحدّث الساعة ' + when + '. لسه مفيش أسعار لحظية للأسهم دي.')
    : st === 'load' ? 'بيحدّث الأسعار...'
    : st === 'fail' ? 'مقدرتش أوصل للمصدر دلوقتي. لسه معروض آخر بيانات اتحمّلت.'
    : st === 'new' ? 'اتحدّث الساعة ' + when + '. ' + snapTxt + '.'
    : st === 'same' ? 'مفيش جديد من المصدر الساعة ' + when + '. ' + snapTxt + '.'
    : closeOnly && !inSessionNow() && closeDate ? 'الأسعار والتغيّر لإقفال ' + closeDate + '، ومفيش لقطة أحدث للأسهم دي.'
    : tvc && f ? (tvAll ? 'الأسعار إقفال ' + tvDm + ' من TradingView' : 'إقفال ' + tvDm + ' من TradingView لـ' + tvc.n + ' من ' + tvc.total + ' سهم، والباقي لقطة ' + snap + ' (' + dmS(f.at) + ')') + (closeDate ? '، والتغيّر من إقفال ' + closeDate : baseText ? '، ' + baseText : '')
    : f ? (!inSessionNow() && closeDate ? 'آخر لقطة سعر ' : 'آخر لقطة لأسعار الأسهم ') + snap + (inSessionNow() ? (marketOpenNow() ? '' : marketPhaseNow() === 'auction' ? '، مزاد الإغلاق' : marketPhaseNow() === 'tradeAtClose' ? '، التداول بسعر الإقفال' : '، السوق قفل') + ' · ' + stampNote(f.at, viaLp ? 30 : 20) : ' (' + dmS(f.at) + ')' + (closeDate ? '، والتغيّر من إقفال ' + closeDate : baseText ? '، ' + baseText : '، السوق مقفول')) : 'لسه ما اتحملتش لقطة أسعار.';
  const srcLine = none ? '' : tvAll ? 'مصدر الأسعار TradingView' : sourceState.tv === 'stale' ? (!inSessionNow() && (tvc || closeDate || !afterCloseCairo(fileAt)) ? '' : !inSessionNow() && afterCloseCairo(fileAt) ? 'آخر لقطة أسعار ' + hm(fileAt) + ' (بعد الإقفال)' : 'آخر لقطة أسعار عندنا الساعة ' + hm(fileAt) + '، وفيه لقطة أحدث لسه ماوصلتش') : viaLp || sourceState.tv === 'ok' ? 'لقطة الأسعار من TradingView (متأخر 15 دقيقة)' : sourceState.tv === 'down' ? 'مصدر الأسعار مش جاهز دلوقتي' : '';
  const dis = disagree.length ? ' المصدرين مختلفين في ' + disagree.length + ' سهم بأكتر من 1.5% (ممكن يكون فرق توقيت)، والمعروض الأحدث.' : '';
  return <div className="rf-bar">
    <button type="button" className={'rf-btn' + (st === 'load' ? ' spin' : '')} onClick={go} disabled={st === 'load'} aria-label="تحديث الأسعار">
      <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.6-5.9" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/><path d="M20 4v5h-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
      <span>تحديث</span>
    </button>
    <small className="rf-msg" role="status" aria-live="polite">{msg}{srcLine ? <><br />{srcLine}.</> : null}{dis}</small>
  </div>;
}
