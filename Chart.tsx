import React from 'react';
// The chart library (lightweight-charts) loads only when a page draws a chart. Spark and Ring stay here, they are plain SVG.
const Impl = React.lazy(() => import('./ChartFull').then(m => ({ default: m.StockChart as any })));
export function StockChart(props: React.ComponentProps<typeof import('./ChartFull').StockChart>) {
    const C: any = Impl;
    return <React.Suspense fallback={<div className="eg-chart pro-chart" dir="ltr" style={{ minHeight: 320 }} aria-busy="true" />}><C {...props} /></React.Suspense>;
}
export function Spark({ vals, up }: { vals: number[]; up: boolean }) {
    const lo = Math.min(...vals), hi = Math.max(...vals);
    const pts = vals.map((v, i) => `${(i / (vals.length - 1) * 100).toFixed(1)},${(26 - 24 * (v - lo) / ((hi - lo) || 1)).toFixed(1)}`);
    const c = up ? '#2ee59d' : '#ff5c70';
    return <svg viewBox="0 0 100 28" className="eg-spark eg-reveal" preserveAspectRatio="none" aria-hidden="true"><path d={'M' + pts.join('L')} fill="none" stroke={c} strokeWidth="1.2" /></svg>;
}

export function Ring({ value, color }: { value: number; color: string }) {
    const r = 22, c = 2 * Math.PI * r;
    return <svg viewBox="0 0 56 56" className="eg-ring" aria-label={`قوة ${value} من 100`}>
        <circle cx="28" cy="28" r={r} className="eg-ringbg" />
        <circle cx="28" cy="28" r={r} className="eg-ringfg" stroke={color} strokeDasharray={c} style={{ ['--to' as any]: c * (1 - value / 100), strokeDashoffset: c * (1 - value / 100) }} transform="rotate(-90 28 28)" />
        <text x="28" y="33" textAnchor="middle" className="eg-ringt">{value}</text>
    </svg>;
}
