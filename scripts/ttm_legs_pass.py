# one-off: recomputed the TTM legs and bases for fourteen cards once; its output is the data in the commit that added it (10 Dec 2026). Run by hand and not wired to any workflow (marked 16 Dec 2026).
import json, pathlib

PB = pathlib.Path("/tmp/wt-live/studies_rest/studies_rest/pb")

ETEL_MIRROR = "https://chiefcapitalco.com/wp-content/uploads/companydata/egx-egyptian-stock-exchange/it-and-media-and-communication-services/financialstatements.pdfs/telecom-egypt/telecom-egypt_2025.pdf"
ETEL_ISSUER = "https://ir.te.eg/IRMedia/Financial_Information/EAS_Consolidated_Statement/2026/EAS_Consolidated_Statement38a2837b-8610-4c24-aa82-ac57ea993e7e.pdf"
ETEL_9M = "https://foudalens.com/disclosures/ETEL.CA/financial_statement/2026-11-12_297456_2.pdf"
VALU_9M = "https://foudalens.com/disclosures/VALU.CA/financial_statement/2026-11-16_297958_2.pdf"
VALU_NEWS = "https://www.zawya.com/en/capital-markets/equities/egypt-u-consumer-finances-2025-consolidated-profit-leaps-80-8-yoy-355338"
QNBE_MIRROR = "https://chiefcapitalco.com/wp-content/uploads/companydata/egx-egyptian-stock-exchange/banks/financialstatements.pdfs/qatar-national-bank/qatar-national-bank_2025.pdf"
QNBE_ISSUER = "https://www.qnb.com.eg/sites/qnb/qnbegypt/document/en/enQ42025PressRelease"
GBCO_AUDITED = "https://ir.gb-corporation.com/media/fundamentals/statements/GB_Corp_Consolidated_E_31_December_2025..pdf"

def load(sym):
    return json.loads((PB / f"{sym}.json").read_text(encoding="utf-8"))

def save(sym, doc):
    (PB / f"{sym}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

# --- GBCO: the e5d1de5 redo ------------------------------------------------
g = load("GBCO")
for leg in g["eps"]["legs"]:
    leg["source_kind"] = "release"
    if leg["name"] == "FY2025":
        leg["preferred_source_url"] = GBCO_AUDITED
        leg["preferred_source_note"] = ("audited consolidated statements for the year ended 31 December 2025, the "
                                        "preferred source for the annual leg; the file on the company's site did not "
                                        "open when read, so the leg figure is taken from the 4Q25 release")
save("GBCO", g)

# --- ETEL ------------------------------------------------------------------
e = load("ETEL")
e["eps"]["legs"] = [
    {"name": "FY2025", "profit_m": 22550.0, "source_kind": "filing",
     "source_url": ETEL_MIRROR,
     "period_from": "2025-01-01", "period_to": "2025-12-31", "verified": True,
     "source_note": ("audited consolidated statements FY2025, income statement page 3: net profit for the year for "
                     "shareholders of the company 22,554,632 thousand, non-controlling interest 23,431, total "
                     "22,578,063. Card prints 22,550.0, the same figure rounded to the nearest 10m. Read from an EGX "
                     "filing mirror (chiefcapitalco.com), not the issuer's own copy, because ir.te.eg did not respond."),
     "issuer_url": ETEL_ISSUER,
     "tie_note": ("second host, same figure: Zawya carrying Arab Finance, 26 February 2026, reported consolidated net "
                  "profit attributable to shareholders of EGP 22.554bn for 2025")},
    {"name": "9M2026", "profit_m": 24382.8, "source_kind": "filing",
     "source_url": ETEL_9M,
     "period_from": "2026-01-01", "period_to": "2026-09-30", "verified": False,
     "source_note": ("interim consolidated statements for the nine months ended 30 September 2026, lodged 12 November "
                     "2026; attributable to shareholders per note 12 as the card states. The file is an Arabic scan and "
                     "I did not read this row myself.")},
    {"name": "9M2025", "profit_m": 16968.5, "source_kind": "filing",
     "source_url": ETEL_9M,
     "period_from": "2025-01-01", "period_to": "2025-09-30", "verified": False,
     "source_note": ("comparative column of the same interim filing, same caveat: Arabic scan, row not read by me.")},
]
save("ETEL", e)

# --- VALU ------------------------------------------------------------------
v = load("VALU")
v["eps"]["legs"] = [
    {"name": "FY2025", "profit_m": 764.0, "source_kind": "release",
     "source_url": VALU_NEWS,
     "period_from": "2025-01-01", "period_to": "2025-12-31", "verified": False,
     "source_note": ("FY2025 consolidated net profit attributable to the parent 764,390,000 as reported. FY2025 "
                     "consolidated statements are not in the FoudaLens archive, which starts in 2026, so this leg rests "
                     "on the reported result and not on a filing I could open.")},
    {"name": "9M2026", "profit_m": 731.0, "source_kind": "filing",
     "source_url": VALU_9M,
     "period_from": "2026-01-01", "period_to": "2026-09-30", "verified": True,
     "source_note": ("consolidated income statement, page 5: profit attributable to owners of the company "
                     "730,762,824; non-controlling interest 13,761; EPS 0.35. Scan read as an image.")},
    {"name": "9M2025", "profit_m": 541.5, "source_kind": "filing",
     "source_url": VALU_9M,
     "period_from": "2025-01-01", "period_to": "2025-09-30", "verified": True,
     "source_note": ("same statement, comparative column: attributable to owners 541,431,138; non-controlling interest "
                     "9,700; EPS 0.26. Card prints 541.5 while the figure rounds to 541.4, so the printed arithmetic "
                     "is 0.1m high.")},
]
save("VALU", v)

# --- QNBE ------------------------------------------------------------------
q = load("QNBE")
q["eps"]["legs"] = [
    {"name": "FY2025", "profit_m": 30070.0, "source_kind": "filing",
     "source_url": QNBE_MIRROR,
     "period_from": "2025-01-01", "period_to": "2025-12-31", "verified": True,
     "source_note": ("audited consolidated statements FY2025 (KPMG), income statement: net profit for the year "
                     "30,065,417,445, attributable in full to equity holders of the Bank, non-controlling interest nil; "
                     "weighted average shares 2,154,822,966. Card prints 30,070.0, the same figure rounded to the "
                     "nearest 10m. Read from an EGX filing mirror (chiefcapitalco.com), not the issuer's own copy."),
     "issuer_url": QNBE_ISSUER},
    {"name": "9M2026", "profit_m": 28050.0, "source_kind": "none",
     "period_from": "2026-01-01", "period_to": "2026-09-30", "verified": False,
     "source_note": ("no interim consolidated statements reachable: the FoudaLens archive holds only a one-page board "
                     "report for QNBE and qnbalahli.com refuses clients. Row not verified.")},
    {"name": "9M2025", "profit_m": 22209.0, "source_kind": "none",
     "period_from": "2025-01-01", "period_to": "2025-09-30", "verified": False,
     "source_note": "same gap as the 9M2026 leg; row not verified."},
]
q["eps"]["eps_definition_note"] = ("the bank's own FY2025 EPS is 12.14, computed in note 14 on the separate statements: "
                                   "net profit 29,120,218,205 less board remuneration 19,500,000 and staff profit share "
                                   "2,941,336,190 = 26,159,382,015 over 2,154,822,966 shares. The card's 16.6654 is "
                                   "consolidated attributable TTM over the same share count, so the two are different "
                                   "measures and the gap is not an error in either.")
save("QNBE", q)
print("written")
