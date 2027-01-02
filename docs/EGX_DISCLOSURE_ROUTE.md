# The exchange disclosure route (for annual statements the archive does not have)

Written 10 December 2026, after FoudaLens could not produce a single consolidated annual statement for the December year-end names (its archive floor is 17-30 March 2026, so the FY2025 consolidated statements, published February to April, sit behind it).

The Egyptian Exchange site answers where the archive does not. Two URL shapes, both plain GET:

1. Search a company's disclosures:
   https://www.egx.com.eg/en/NewsSearch.aspx?com=<CODE>&word=&from=<dd/mm/yyyy>&to=<dd/mm/yyyy>&isin=&sec_id=20
   `com` is the ticker without the .CA suffix. `sec_id=20` is the disclosure-news section. The result page lists every disclosure in the window with its title and its NewsID.

2. Read one disclosure:
   https://www.egx.com.eg/en/NewsDetails.aspx?NewsID=<id>
   This page prints, for a financial-results disclosure: the period, the currency, net profit, the comparative period and its profit, the audit status (Audited / Reviewed), and a line saying whether the figures are after minority rights ("Taking minority rights into consideration"). Attachments are listed below that when the news item carried any.

Notes that cost time to learn:
- The Arabic path (/ar/NewsDetails.aspx) renders empty to a plain fetch; the English path renders.
- A plain fetch of either page returns no content (CRAWL_EMPTY_CONTENT). It needs a real browser session.
- The consolidated and the standalone results are two separate NewsIDs published minutes apart, and FoudaLens often captured only one of them. DSCW: 287164 consolidated FY2025, 287165 standalone FY2025.
- The disclosure summary is a results release, not a statement set: it gives the headline profit and the comparative, not the line items. That is enough for a leg record when the statement PDF is not published.

## Legs built this way

- DSCW, 10 Dec 2026: FY2025 366,553,396 (287164, audited), 9M 2025 301,659,723 and 9M 2026 215,285,069 (298268, reviewed), all consolidated after minority rights; TTM 280,179k.
- NAHO, 10 Dec 2026: not this route. NAHO is dual-listed and its consolidated statements are on the Dubai Financial Market, filed 24 February 2026 (FY2025) and 12 November 2026 (9M 2026).

## Fetching the FoudaLens mirror: the throttle, and how to tell a document from a challenge page

Measured 2 January 2027 against all 223 statement addresses in `fairvalue/statement_addresses.json`.

The mirror admits roughly **20 to 25 requests per window**, then answers every request with
**429 and 1,569 bytes of HTML** — the Cloudflare "Just a moment..." interstitial, error 1015.
The window clears in **two to four minutes**. One request every five seconds still trips it: the
limit is not about the interval, it is about the count.

A reader that bursts through a shard therefore sees about **a fifth of its addresses** come back as
an interstitial, and a downloader that trusts the HTTP client saves 1,569 bytes of HTML under a
`.pdf` name. That is the failure this note exists to stop: the file looks downloaded, and the
address looks verified, and neither is true.

**The same URL serves the document to a different client in the same minute.** A 1015 is a fact
about the client, never about the address. Before a 429 is recorded as a dead or wrong address,
re-fetch it after the window clears.

The safe shape:

- **Batches of about 20**, then a pause of three to five minutes. Roughly 45 requests can be made
  before the first block.
- **Check what landed**: a saved file must be **larger than 2 KB** and its first bytes must be
  `%PDF` before it is called downloaded. `pdfinfo` then gives the page count; a PDF with zero pages
  is not a document.
- **Do not count an address as verified because it answered 200.** `verified` means bytes > 0 and
  pages > 0 seen from a direct download. Where only the platform fetch action could read it, record
  it as `verified_by_fetcher` — the document exists, but no byte size or page count was observed.
- **Four addresses are not readable by any text route**: GOUR, GPIM, MMAT and UPMS. The fetch action
  refuses their content type or fails conversion, and a direct client is throttled. All four render
  in a cloud browser. Route them there; do not send them back to a text fetcher.

The platform fetch action (`web_fetch`) is not subject to this throttle and returns the document's
text, capped at 50,000 characters per document. It is the route for reading; it is not a route for
bytes, page counts, or a rendered page.
