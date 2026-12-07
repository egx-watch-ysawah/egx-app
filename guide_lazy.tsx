// The guide body is 600 KB of the bundle and only the stock page's tabs need it. Loaded after the page paints,
// so the header, price and chart are not held back by it. Wording on the placeholder is the app's existing one.
import React, { Suspense } from 'react';
import { LazyGuard } from './lazyguard';
const Inner = React.lazy(() => import('./guide').then(m => ({ default: m.StockGuide })));
export function StockGuide(props: any) {
  return <LazyGuard><Suspense fallback={<p className="eg-note">بحمّل...</p>}><Inner {...props} /></Suspense></LazyGuard>;
}
