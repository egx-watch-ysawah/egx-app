// One shared live-price layer. Every screen reads prices through here, so one stock has one number on every screen.
// Rule per stock (quoteFor): a fresh Starta row that passes the reference check, else the live_prices.json row, else nothing.
// The two sources are fetched by one loop each (feed.ts, livepx.ts); both are shared singletons, so one fetch serves all screens.
import { useStarta, inSessionNow } from './feed';
import { useLivePrices } from './livepx';
import { quoteFor, LiveQ } from './ui2026/LivePrice';
export type { LiveQ };
export type LiveStore = { feed: ReturnType<typeof useStarta>; file: ReturnType<typeof useLivePrices> };
export function useLiveStore(): LiveStore { const feed = useStarta(); const file = useLivePrices(); return { feed, file }; }
export const quote = (s: LiveStore, k: string): LiveQ | null => quoteFor(s.feed, s.file, k);
export const liveOpen = () => inSessionNow();
