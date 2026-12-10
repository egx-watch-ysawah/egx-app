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
