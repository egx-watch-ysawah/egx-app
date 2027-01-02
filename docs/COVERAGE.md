# Coverage: four numbers, four populations

Written 2 January 2027 because the same week produced 228, 227, 225 and 224 in four different conversations, each of them
correct about something and none of them about the same thing. Whenever a coverage number is quoted, quote the
population with it.

| Number | What it counts | Where it comes from |
| --- | --- | --- |
| 227 | codes in the served index, the union of its four lists | `files_index.json`: idx 89, studies 7, combo 219, store 225 |
| 225 | listed securities in the store | `store/*.json` minus the three report files (price_stamps, session_extend_report, tv_extend_report) |
| 224 | companies | 225 securities, because FAIT (EGP) and FAITA (USD) are two listings of Faisal Islamic Bank |
| 226 | pages | `studies_rest/studies_rest/pages/*.json` |
| 228 | store FILES, and the app's population on 3 December 2026 | store directory listing; not a count of anything a reader sees |

## The rules that keep them apart

- A code is a security, not a company. One issuer can have two codes: FAIT (EGP) and FAITA (USD, ISIN EGS60322C012,
  par 1.0 USD, its own EGX disclosures) are the same bank. They are never merged - two price series, two disclosures -
  and currency-neutral ratios derive from the issuer's record while per-share figures do not cross a currency.
- A file is not a code. Three store files are reports.
- The index is a union of four lists, so its size is not the size of any one of them.
- The 3 December figure of 228 was measured over a different corpus and cannot be reproduced from git, because
  `files_index.json` is generated at build and is not tracked. A number that cannot be reproduced should not be quoted.
