import React from 'react';
import { srcAr, srcCloseAr, srcHistAr, isCombined } from './srcname';

// THE PROVENANCE CLAUSE UNDER THE PRICE: which source the close comes from, and which source the history behind it
// comes from. Extracted from idx.tsx (29 December 2026) so that a test can render the sentence for every store row
// and read it, instead of trusting the branch that builds it. A field being right in JSON is not the page being right.
export const SrcClause = (p: { source?: string | null; sourceName?: string | null; tvr?: boolean; nohist?: boolean }) => {
  if (p.nohist) return <span>مفيش تاريخ أسعار للسهم ده عندنا</span>;
  const name = <bdi>{srcAr(p.sourceName)}</bdi>;
  const link = p.source ? <a href={p.source} target="_blank" rel="noreferrer">{name}</a> : name;
  if (p.tvr) return <span data-tv-close="1">المصدر: TradingView و{link} · تحليل آلي</span>;
  // A combined row's close is a TradingView bar and its history is the old feed: two clauses, one source each.
  if (isCombined(p.sourceName)) {
    const hist = p.source ? <a href={p.source} target="_blank" rel="noreferrer"><bdi>{srcHistAr(p.sourceName)}</bdi></a> : <bdi>{srcHistAr(p.sourceName)}</bdi>;
    return <span style={{ whiteSpace: 'nowrap' }}>الإقفال من <bdi>{srcCloseAr(p.sourceName)}</bdi>، والتاريخ من {hist} · تحليل آلي</span>;
  }
  return <span style={{ whiteSpace: 'nowrap' }}>الإقفال والتاريخ من {link} · تحليل آلي</span>;
};
