# v57 failures (30) -> replacement coverage (QA adjudicates each; v57 itself is NOT re-pinned or edited)
Cause of all 30: v57 asserts the old closed-card markup (range numbers, bar, peer list, method line, "نطاق تقريبي" label, UTOP bar). The contract since v66 is display-only sentences, UTOP-only valuation, no range/bar anywhere.
| v57 group | status | replacement in test_v68_guard.mts / browser scans |
|---|---|---|
| LUTS/VERT/INFI hold cards (no headline, no peer list, no method, no range/bar) | superseded markup | per-code loop: "never shows legacy leak text", "no state other than UTOP market_multiple"; 49x4 browser scan: 0 range/bar elements, 0 leak markers |
| ARAB/CRST/DTPP/EALR/EASB/EOSB/GRCA/GSSC/HBCO/KWIN/MAAL/NARE/NIPH/OCPH/SCFM flagged: withheld, wording says the close needs confirming | superseded markup | closed-card flagged state read from the live store row (ClosedValuation); browser: all 20 flagged pages show "(قيد التأكيد)" + close-specific warning (8 blocked pages pixel-inspected) |
| UTOP market-vs-peers headline, range second, bar kept | superseded (bar removed by contract) | "renderer control ALLOWED", "UTOP sentence order", "no legacy pound range / bar wording" |
| control: same card without flag prints its range (test can fail) | superseded (no range prints for any code) | "renderer control DENIED" (AFMC/all nonpilot market_multiple rows pending) + mutation m1 (widening the allowlist fails them) |
| V1 range-edge labels never printed | superseded | no-range assertions above + scan |
| V2 flagged price labelled "(قيد التأكيد)" | covered in browser | blk_all8 montage and status shots show it next to the price |
| V3 / V3b flag clears when row normalizes, not sticky, no cache | replaced | "store flag recomputed each call", "clears when the row normalizes", "returns when the row flags again"; mutations m2 (sticky cache) and m3 (flag never set) fail them |
