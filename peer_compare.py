#!/usr/bin/env python3
"""Daily peer comparison for the six held stocks, the 5 P0 pilot stocks, the 21 B1-B3 batch stocks and the 20 B4-B6 batch stocks and the 20 C1 batch stocks and the 19 D1 batch stocks and the 13 D3 batch stocks and the 17 D4 batch stocks and the 23 D5 batch stocks and the 23 D6 batch stocks and the 22 D7 batch stocks and the 10 D8 batch stocks and the 26 D2 batch stocks (223 in all). Source: TradingView scanner (free, delayed, single source).
Writes peer_compare.json. Peer groups use the feed's own labels (not EGX official sectors).
Rules: medians exclude the stock; only positive values count; n<3 => no comparison; n<5 => quality 'weak'.
If the feed fails or returns too few rows, the old data is kept, marked status=stale, and the run exits 1 (job fails = alert).
Unchanged data keeps its old generated_utc; checked_utc says when it was last checked."""
import json,sys,datetime,statistics as st,urllib.request
from pathlib import Path
SCAN_FILE=None
if '--scan-file' in sys.argv:
    i=sys.argv.index('--scan-file'); SCAN_FILE=Path(sys.argv[i+1]); del sys.argv[i:i+2]
OUT=Path(sys.argv[1] if len(sys.argv)>1 else 'peer_compare.json')
COLS=['name','close','sector','industry','price_earnings_ttm','price_book_fq','time','earnings_per_share_basic_ttm','book_value_per_share_fq','volume','open','high','low']
# Corrections that must survive a scanner refresh. A hand-edit of fundamentals.json would be reverted by the next pull, so the
# corrected figures live in peer_overrides.json and are applied after the feed, keyed by code, with their basis and as-of date.
try:
    OVERRIDES=json.loads((Path(__file__).resolve().parent / 'peer_overrides.json').read_text(encoding='utf8')).get('stocks') or {}
except Exception:
    OVERRIDES={}
# stock -> (label, filter on feed row). Group definitions are fixed here, so a change is a visible code change.
G={
 'ORHD':('Real Estate Development (wider group; feed label is Homebuilding)',lambda r:r['industry']=='Real Estate Development'),
 'MASR':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'BONY':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'HRHO':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'PHAR':('Pharmaceuticals (Health Technology sector)',lambda r:r['sector']=='Health Technology'),
 'UNIP':('Containers/Packaging',lambda r:r['industry']=='Containers/Packaging'),
 # P0 pilot stocks added 28 Nov. Group choices are by feed label only; reasons are in NOTES below (not in the group label, which must stay a short clean label).
 'COMI':('Regional Banks',lambda r:r['industry']=='Regional Banks'),
 'ETEL':('Major Telecommunications',lambda r:r['industry']=='Major Telecommunications'),
 'TMGH':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'SWDY':('Electrical Products',lambda r:r['industry']=='Electrical Products'),
 'EAST':('Tobacco',lambda r:r['industry']=='Tobacco'),
 # B1-B3 batches added 28 Nov (one cumulative package). Group choices are by feed label only; reasons are in NOTES below.
 'TAQA':('Electric Utilities',lambda r:r['industry']=='Electric Utilities'),
 'SKPC':('Chemicals: Specialty + Agricultural',lambda r:r['industry'] in ('Chemicals: Specialty','Chemicals: Agricultural')),
 'ABUK':('Chemicals: Agricultural',lambda r:r['industry']=='Chemicals: Agricultural'),
 'ORAS':('Engineering & Construction',lambda r:r['industry']=='Engineering & Construction'),
 'PHDC':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'ADIB':('Regional Banks',lambda r:r['industry']=='Regional Banks'),
 'FWRY':('Technology Services',lambda r:r['sector']=='Technology Services'),
 'RMDA':('Pharmaceuticals: Major',lambda r:r['industry']=='Pharmaceuticals: Major'),
 'RAYA':('Technology Services',lambda r:r['sector']=='Technology Services'),
 'ORWE':('Home Furnishings',lambda r:r['industry']=='Home Furnishings'),
 'MFPC':('Chemicals: Agricultural',lambda r:r['industry']=='Chemicals: Agricultural'),
 'MCQE':('Construction Materials',lambda r:r['industry']=='Construction Materials'),
 'LCSW':('Producer Manufacturing',lambda r:r['sector']=='Producer Manufacturing'),
 'JUFO':('Food: Meat/Fish/Dairy',lambda r:r['industry']=='Food: Meat/Fish/Dairy'),
 'ISPH':('Medical Distributors',lambda r:r['industry']=='Medical Distributors'),
 'ISMA':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'ICFC':('Chemicals: Agricultural',lambda r:r['industry']=='Chemicals: Agricultural'),
 'HDBK':('Regional Banks',lambda r:r['industry']=='Regional Banks'),
 'ELKA':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'EFIH':('Technology Services',lambda r:r['sector']=='Technology Services'),
 'EFID':('Food: Specialty/Candy',lambda r:r['industry']=='Food: Specialty/Candy'),
 # B4-B6 batches added 28 Nov (one cumulative package). Group choices are by feed label only; reasons are in NOTES below.
 'DSCW':('Apparel/Footwear',lambda r:r['industry']=='Apparel/Footwear'),
 'ARCC':('Construction Materials',lambda r:r['industry']=='Construction Materials'),
 'AMOC':('Oil Refining/Marketing',lambda r:r['industry']=='Oil Refining/Marketing'),
 'UEGC':('Engineering & Construction',lambda r:r['industry']=='Engineering & Construction'),
 'ETRS':('Other Transportation',lambda r:r['industry']=='Other Transportation'),
 'AMER':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'MCRO':('Pharmaceuticals: Major',lambda r:r['industry']=='Pharmaceuticals: Major'),
 'ENGC':('Building Products',lambda r:r['industry']=='Building Products'),
 'MPRC':('Movies/Entertainment',lambda r:r['industry']=='Movies/Entertainment'),
 'ATQA':('Producer Manufacturing',lambda r:r['sector']=='Producer Manufacturing'),
 'POUL':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'MTIE':('Electronics Distributors',lambda r:r['industry']=='Electronics Distributors'),
 'MBSC':('Construction Materials',lambda r:r['industry']=='Construction Materials'),
 'SCEM':('Construction Materials',lambda r:r['industry']=='Construction Materials'),
 'EXPA':('Regional Banks',lambda r:r['industry']=='Regional Banks'),
 'OCDI':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'EGAL':('Aluminum + Steel',lambda r:r['industry'] in ('Aluminum','Steel')),
 'CLHO':('Hospital/Nursing Management',lambda r:r['industry']=='Hospital/Nursing Management'),
 'CCAP':('Investment Managers',lambda r:r['industry']=='Investment Managers'),
 # C1 batch added 28 Nov: studies_rest stocks that have flow data and a viable peer group. Group choices are by feed label only; reasons are in NOTES below.
 'AIFI':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'ALCN':('Other Transportation',lambda r:r['industry']=='Other Transportation'),
 'ASCM':('Construction Materials',lambda r:r['industry']=='Construction Materials'),
 'DAPH':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'EGCH':('Chemicals: Agricultural',lambda r:r['industry']=='Chemicals: Agricultural'),
 'EHDR':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'ELSH':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'EMFD':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'GBCO':('Wholesale Distributors',lambda r:r['industry']=='Wholesale Distributors'),
 'GPIM':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'HELI':('Homebuilding',lambda r:r['industry']=='Homebuilding'),
 'IDRE':('Homebuilding',lambda r:r['industry']=='Homebuilding'),
 'IEEC':('Engineering & Construction',lambda r:r['industry']=='Engineering & Construction'),
 'MPCO':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'NCCW':('Engineering & Construction',lambda r:r['industry']=='Engineering & Construction'),
 'OBRI':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'PRDC':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'SDTI':('Hotels/Resorts/Cruise lines',lambda r:r['industry']=='Hotels/Resorts/Cruise lines'),
 'SIPC':('Pharmaceuticals: Major',lambda r:r['industry']=='Pharmaceuticals: Major'),
 'ZMID':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 # D1 batch added 28 Nov: unavailable-study stocks that have flow data (19 of the 20; VLMR left out, removed from the app 28 Nov, because VLMRA is the EGP line the app carries). Group choices are by feed label only; reasons are in NOTES below.
 'AIH':('Financial Conglomerates',lambda r:r['industry']=='Financial Conglomerates'),
 'AMIA':('Finance/Rental/Leasing',lambda r:r['industry']=='Finance/Rental/Leasing'),
 'ASPI':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'ATLC':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'BTFH':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'CIEB':('Major Banks',lambda r:r['industry']=='Major Banks'),
 'CNFN':('Finance/Rental/Leasing',lambda r:r['industry']=='Finance/Rental/Leasing'),
 'CSAG':('Other Transportation',lambda r:r['industry']=='Other Transportation'),
 'EGTS':('Electric Utilities',lambda r:r['industry']=='Electric Utilities'),
 'ISMQ':('Steel',lambda r:r['industry']=='Steel'),
 'KABO':('Apparel/Footwear',lambda r:r['industry']=='Apparel/Footwear'),
 'MOED':('Miscellaneous Commercial Services',lambda r:r['industry']=='Miscellaneous Commercial Services'),
 'MPCI':('Pharmaceuticals: Major',lambda r:r['industry']=='Pharmaceuticals: Major'),
 'OFH':('Financial Conglomerates',lambda r:r['industry']=='Financial Conglomerates'),
 'OIH':('Wireless Telecommunications',lambda r:r['industry']=='Wireless Telecommunications'),
 'PRCL':('Specialty Stores',lambda r:r['industry']=='Specialty Stores'),
 'SVCE':('Construction Materials',lambda r:r['industry']=='Construction Materials'),
 'VALU':('Finance/Rental/Leasing',lambda r:r['industry']=='Finance/Rental/Leasing'),
 'ZEOT':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 # D3 batch added 28 Nov: unavailable-study stocks with a small peer group (weak comparison, 3-4 peers with figures). Group choices are by feed label only; reasons are in NOTES below.
 'ACAMD':('Investment Managers',lambda r:r['industry']=='Investment Managers'),
 'BIGP':('Wholesale Distributors',lambda r:r['industry']=='Wholesale Distributors'),
 'BINV':('Investment Managers',lambda r:r['industry']=='Investment Managers'),
 'ELWA':('Hotels/Resorts/Cruise lines',lambda r:r['industry']=='Hotels/Resorts/Cruise lines'),
 'MBEG':('Wholesale Distributors',lambda r:r['industry']=='Wholesale Distributors'),
 'MHOT':('Hotels/Resorts/Cruise lines',lambda r:r['industry']=='Hotels/Resorts/Cruise lines'),
 'MMAT':('Hotels/Resorts/Cruise lines',lambda r:r['industry']=='Hotels/Resorts/Cruise lines'),
 'ODIN':('Investment Managers',lambda r:r['industry']=='Investment Managers'),
 'SCTS':('Miscellaneous Commercial Services',lambda r:r['industry']=='Miscellaneous Commercial Services'),
 'SEIG':('Investment Managers',lambda r:r['industry']=='Investment Managers'),
 # D4 batch added 28 Nov: unavailable-study stocks whose own feed industry has too few peers with figures. AMII and VERT use wider like-business groups (same approach as LCSW and FWRY); the rest get no comparison.
 'AFMC':('Food Retail',lambda r:r['industry']=='Food Retail'),
 'AMII':('Producer Manufacturing',lambda r:r['sector']=='Producer Manufacturing'),
 'APSW':('Textiles',lambda r:r['industry']=='Textiles'),
 'BIOC':('Medical Distributors',lambda r:r['industry']=='Medical Distributors'),
 'EDFM':('Food: Specialty/Candy',lambda r:r['industry']=='Food: Specialty/Candy'),
 'EGREF':('Investment Trusts/Mutual Funds',lambda r:r['industry']=='Investment Trusts/Mutual Funds'),
 'GTWL':('Textiles',lambda r:r['industry']=='Textiles'),
 'MOIL':('Oilfield Services/Equipment',lambda r:r['industry']=='Oilfield Services/Equipment'),
 'MOIN':('Multi-Line Insurance',lambda r:r['industry']=='Multi-Line Insurance'),
 'SPIN':('Textiles',lambda r:r['industry']=='Textiles'),
 'SPMD':('Medical/Nursing Services',lambda r:r['industry']=='Medical/Nursing Services'),
 'TALM':('Other Consumer Services',lambda r:r['industry']=='Other Consumer Services'),
 'VERT':('Technology Services',lambda r:r['sector']=='Technology Services'),
 # D5 batch added 28 Nov: unavailable-study stocks with no own P/B or P/E in the feed (no comparison; group shown for context).
 'AALR':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'ACAP':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'ACTF':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'ADPC':('Food: Meat/Fish/Dairy',lambda r:r['industry']=='Food: Meat/Fish/Dairy'),
 'ADRI':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'AIDC':('Regional Banks',lambda r:r['industry']=='Regional Banks'),
 'AJWA':('Food: Specialty/Candy',lambda r:r['industry']=='Food: Specialty/Candy'),
 'AMES':('Hospital/Nursing Management',lambda r:r['industry']=='Hospital/Nursing Management'),
 'AMPI':('Packaged Software',lambda r:r['industry']=='Packaged Software'),
 'BQDC':('Major Banks',lambda r:r['industry']=='Major Banks'),
 'CFGH':('Apparel/Footwear Retail',lambda r:r['industry']=='Apparel/Footwear Retail'),
 'CICH':('Finance/Rental/Leasing',lambda r:r['industry']=='Finance/Rental/Leasing'),
 'CPME':('Financial Conglomerates',lambda r:r['industry']=='Financial Conglomerates'),
 'DGTZ':('Information Technology Services',lambda r:r['industry']=='Information Technology Services'),
 'DOMT':('Food: Meat/Fish/Dairy',lambda r:r['industry']=='Food: Meat/Fish/Dairy'),
 'ECAP':('Building Products',lambda r:r['industry']=='Building Products'),
 # D6 batch added 28 Nov: unavailable-study stocks with no own P/B or P/E in the feed (no comparison; group shown for context).
 'EGSA':('Broadcasting',lambda r:r['industry']=='Broadcasting'),
 'FIRE':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'FTNS':('Internet Software/Services',lambda r:r['industry']=='Internet Software/Services'),
 'GMCI':('Wholesale Distributors',lambda r:r['industry']=='Wholesale Distributors'),
 'GSSC':('Food Retail',lambda r:r['industry']=='Food Retail'),
 'IRON':('Steel',lambda r:r['industry']=='Steel'),
 # D7 batch added 28 Nov: unavailable-study stocks with no own P/B or P/E in the feed (no comparison; group shown for context).
 'NAHO':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'PHGC':('Medical/Nursing Services',lambda r:r['industry']=='Medical/Nursing Services'),
 'QNBE':('Regional Banks',lambda r:r['industry']=='Regional Banks'),
 'RAKT':('Pulp & Paper',lambda r:r['industry']=='Pulp & Paper'),
 'TWSA':('Finance/Rental/Leasing',lambda r:r['industry']=='Finance/Rental/Leasing'),
 'TYCN':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'UBEE':('Major Banks',lambda r:r['industry']=='Major Banks'),
 'UPMS':('Medical/Nursing Services',lambda r:r['industry']=='Medical/Nursing Services'),
 'WCDF':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'WKOL':('Engineering & Construction',lambda r:r['industry']=='Engineering & Construction'),
 # D8 batch added 28 Nov: unavailable-study stocks the feed does not carry (no row at all). Empty entries; the note says why.
 'AIHC':('Not in the feed',lambda r:False),
 'EEPM':('Not in the feed',lambda r:False),
 'EGS220N1C016':('Not in the feed',lambda r:False),
 'HALN':('Not in the feed',lambda r:False),
 'SIDC':('Not in the feed',lambda r:False),
 # D2 batch added 28 Nov: unavailable-study stocks with a full comparison (own figure and enough peers). FAIT is the line the app carries; FAITA (the USD line of the same bank) stays out and remains a peer-excluded duplicate. Group choices are by feed label only; reasons are in NOTES below.
 'AFDI':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'ARAB':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'CANA':('Regional Banks',lambda r:r['industry']=='Regional Banks'),
 'CEFM':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'CPCI':('Pharmaceuticals: Major',lambda r:r['industry']=='Pharmaceuticals: Major'),
 'EASB':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'EBSC':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'EGBE':('Regional Banks',lambda r:r['industry']=='Regional Banks'),
 'ELNA':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'EOSB':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'FAIT':('Regional Banks',lambda r:r['industry']=='Regional Banks'),
 'GRCA':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'IFAP':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'KWIN':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'MILS':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'MIPH':('Pharmaceuticals: Major',lambda r:r['industry']=='Pharmaceuticals: Major'),
 'MOSC':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'NEDA':('Chemicals: Agricultural',lambda r:r['industry']=='Chemicals: Agricultural'),
 'NIPH':('Pharmaceuticals: Major',lambda r:r['industry']=='Pharmaceuticals: Major'),
 'PRMH':('Investment Banks/Brokers',lambda r:r['industry']=='Investment Banks/Brokers'),
 'RKAZ':('Chemicals: Agricultural',lambda r:r['industry']=='Chemicals: Agricultural'),
 'ROTO':('Real Estate Development',lambda r:r['industry']=='Real Estate Development'),
 'SAUD':('Regional Banks',lambda r:r['industry']=='Regional Banks'),
 'SCFM':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
 'UEFM':('Agricultural Commodities/Milling',lambda r:r['industry']=='Agricultural Commodities/Milling'),
}
NOTES={ # structural explanations only (design choices that do not depend on today's data). Data-state sentences are generated from the reason fields.
 'ORHD':'Uses the wider Real Estate Development group because the feed label (Homebuilding) has too few stocks.',
 'COMI':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'ETEL':'Group is the feed industry and is not widened to a broader sector.',
 'SWDY':'Group is the feed industry and is not widened to a broader sector.',
 'EAST':'Group is the feed industry and is not widened to a broader sector.',
 'TAQA':'Group is the feed industry (Electric Utilities). It is not widened to the whole Utilities sector, which mixes gas distribution with power generation.',
 'SKPC':'Group combines the two feed chemicals industries (Specialty and Agricultural) because Specialty alone has too few stocks with figures. Both are chemical producers in the same feed sector.',
 'ABUK':'Group is the feed industry and is not widened to a broader sector.',
 'ORAS':'Group is the feed industry and is not widened to a broader sector.',
 'PHDC':'Group is the feed industry and is not widened to a broader sector.',
 'ADIB':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'FWRY':'Uses the wider Technology Services sector because the feed industry (Packaged Software) has too few stocks with figures. All members are technology companies; the comparison is flagged weak.',
 'RMDA':'Group is the feed industry (Pharmaceuticals: Major, 9 peers with P/B and 5 with P/E) and is not widened, same treatment as ETEL, SWDY and EAST.',
 'RAYA':'Uses the wider Technology Services sector because the feed industry (Information Technology Services) has only one other stock, with no figures. All members are technology companies; the comparison is flagged weak.',
 'ORWE':'Group is the feed industry (Home Furnishings). It is not widened: the wider Consumer Durables sector is mostly real-estate developers, a different business.',
 'MFPC':'Group is the feed industry (Chemicals: Agricultural, mainly fertilizer makers) and is not widened.',
 'MCQE':'Group is the feed industry (Construction Materials, cement and related) and is not widened.',
 'LCSW':'Uses the wider Producer Manufacturing sector because the feed industry (Building Products) has only 2 peers with a P/B. The sector is all industrial manufacturers; the comparison is flagged weak.',
 'JUFO':'Group is the feed industry (Food: Meat/Fish/Dairy). It is not widened: the wider Consumer Non-Durables sector mixes tobacco, personal care and sweets, which are different businesses.',
 'ISPH':'Group is the feed industry (Medical Distributors) and is not widened to wholesale distributors or pharma makers, which have a different business model.',
 'ISMA':'Group is the feed industry (Agricultural Commodities/Milling), which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'ICFC':'Group is the feed industry (agricultural chemicals and fertilizers).',
 'HDBK':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'ELKA':'Group is the feed industry (Real Estate Development), the same group used for ORHD, MASR, BONY and TMGH. P/B is read against asset-heavy peers.',
 'EFIH':'Uses the wider Technology Services sector because the feed industry (Packaged Software) has only 2 peers with a P/B. Same treatment as FWRY and RAYA; the comparison is flagged weak.',
 'EFID':'Group is the feed industry (Food: Specialty/Candy) and is not widened to the wider Consumer Non-Durables sector, which mixes unlike businesses.',
 # B4-B6. Structural explanations only; no fixed numbers that depend on the data of the day.
 'DSCW':'Group is the feed industry (Apparel/Footwear). It is not widened to the wider Consumer Non-Durables sector, which mixes tobacco, personal care and food, different businesses.',
 'ARCC':'Group is the feed industry (Construction Materials, cement and related), the same group as MCQE, and is not widened.',
 'AMOC':'Group is the feed industry (Oil Refining/Marketing). It is the only stock in that industry in the feed; the other energy names are drilling, oilfield services and gas distribution, different businesses, so the group is not widened.',
 'UEGC':'Group is the feed industry, the same group as ORAS, and is not widened to a broader sector.',
 'ETRS':'Group is the feed industry (Other Transportation, transport and logistics). It is not widened: the rest of the Transportation sector is marine shipping, a different business.',
 'AMER':'Group is the feed industry, the same group used for ORHD, MASR, BONY, TMGH, PHDC and ELKA. P/B is read against asset-heavy peers.',
 'MCRO':'Group is the feed industry, the same group as RMDA, and is not widened to the whole Health Technology sector.',
 'ENGC':'Group is the feed industry (Building Products) and is not widened to a broader sector.',
 'MPRC':'Group is the feed industry (Movies/Entertainment). It is the only stock in that industry in the feed; the wider Consumer Services sector mixes hotels and other services, different businesses, so the group is not widened.',
 'ATQA':'Uses the wider Producer Manufacturing sector because the feed industry (Metal Fabrication) has too few peers with figures. The sector is all industrial manufacturers; the comparison is flagged weak.',
 'POUL':'Group is the feed industry, the same group as ISMA, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'MTIE':'Group is the feed industry (Electronics Distributors). It is the only stock in that industry in the feed; it is not widened to wholesale or food distributors, a different business model.',
 'MBSC':'Group is the feed industry, the same group as MCQE, and is not widened.',
 'SCEM':'Group is the feed industry, the same group as MCQE and MBSC, and is not widened.',
 'EXPA':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'OCDI':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'EGAL':'Group combines the feed Aluminum and Steel industries, both primary metal producers, because the Aluminum industry alone is too small.',
 'CLHO':'Group is the feed industry (Hospital/Nursing Management, hospital operators). It is not widened to the wider Health Services sector.',
 'CCAP':'Group is the feed industry (Investment Managers, asset and investment management). It is not mixed with investment banks and brokers, a different business.',
 # C1. Structural explanations only; no fixed numbers that depend on the data of the day.
 'AIFI':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'ALCN':'Group is the feed industry (Other Transportation, transport and logistics), the same group as ETRS. It is not widened: the rest of the Transportation sector is marine shipping, a different business.',
 'ASCM':'Group is the feed industry, the same group as MCQE, and is not widened.',
 'DAPH':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'EGCH':'Group is the feed industry (agricultural chemicals and fertilizers), the same group as ABUK, MFPC and ICFC.',
 'EHDR':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'ELSH':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'EMFD':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'GBCO':'Group is the feed industry (Wholesale Distributors, wholesale traders). It is not widened to the whole Distribution Services sector, which mixes food and electronics distribution.',
 'GPIM':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'HELI':'Group is the feed industry (Homebuilding, residential builders) and is not widened to the wider real-estate development group.',
 'IDRE':'Group is the feed industry (Homebuilding, residential builders) and is not widened to the wider real-estate development group.',
 'IEEC':'Group is the feed industry, the same group as ORAS, and is not widened to a broader sector.',
 'MPCO':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'NCCW':'Group is the feed industry, the same group as ORAS, and is not widened to a broader sector.',
 'OBRI':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'PRDC':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'SDTI':'Group is the feed industry (Hotels/Resorts/Cruise lines, hotels and resorts). It is not widened to the wider Consumer Services sector, which mixes movies and other services.',
 'SIPC':'Group is the feed industry, the same group as RMDA and MCRO, and is not widened to the whole Health Technology sector.',
 'ZMID':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 # D1. Structural explanations only; no fixed numbers that depend on the data of the day.
 'AIH':'Group is the feed industry (Financial Conglomerates, holding companies with mixed portfolios). The holdings differ from company to company, so the spread is wide.',
 'AMIA':'Group is the feed industry (Finance/Rental/Leasing, leasing and finance companies) and is not widened.',
 'ASPI':'Group is the feed industry (Investment Banks/Brokers) and is not widened to a broader sector.',
 'ATLC':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'BTFH':'Group is the feed industry (Investment Banks/Brokers) and is not widened to a broader sector.',
 'CIEB':'Group is the feed industry (Major Banks) and is not widened to regional banks. Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'CNFN':'Group is the feed industry (Finance/Rental/Leasing, leasing and finance companies) and is not widened.',
 'CSAG':'Group is the feed industry (Other Transportation, transport and logistics), the same group as ETRS and ALCN. It is not widened: the rest of the Transportation sector is marine shipping, a different business.',
 'EGTS':'Group is the feed industry (Electric Utilities), the same group as TAQA. It is not widened to the whole Utilities sector, which mixes gas distribution with power generation.',
 'ISMQ':'Group is the feed industry (Steel, steel producers) and is not widened.',
 'KABO':'Group is the feed industry (Apparel/Footwear), the same group as DSCW. It is not widened to the wider Consumer Non-Durables sector, which mixes tobacco, personal care and food, different businesses.',
 'MOED':'Group is the feed industry (Miscellaneous Commercial Services). The businesses inside the label differ, so the comparison is approximate.',
 'MPCI':'Group is the feed industry, the same group as RMDA, MCRO and SIPC, and is not widened to the whole Health Technology sector.',
 'OFH':'Group is the feed industry (Financial Conglomerates, holding companies with mixed portfolios). The holdings differ from company to company, so the spread is wide.',
 'OIH':'Group is the feed industry (Wireless Telecommunications). It is not widened: the other telecom labels are fixed-line and specialty carriers, a different business.',
 'PRCL':'Group is the feed industry (Specialty Stores). It is not widened to the wider Retail Trade sector, which mixes food and apparel retail, different businesses.',
 'SVCE':'Group is the feed industry, the same group as MCQE, and is not widened.',
 'VALU':'Group is the feed industry (Finance/Rental/Leasing, leasing and finance companies) and is not widened.',
 'ZEOT':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 # D3. Structural explanations only; no fixed numbers that depend on the data of the day.
 'ACAMD':'Group is the feed industry (Investment Managers, asset and investment management), the same group as CCAP. It is not mixed with investment banks and brokers, a different business.',
 'BIGP':'Group is the feed industry (Wholesale Distributors, wholesale traders), the same group as GBCO. It is not widened to the whole Distribution Services sector, which mixes food and electronics distribution.',
 'BINV':'Group is the feed industry (Investment Managers, asset and investment management), the same group as CCAP. It is not mixed with investment banks and brokers, a different business.',
 'ELWA':'Group is the feed industry (Hotels/Resorts/Cruise lines, hotels and resorts), the same group as SDTI. It is not widened to the wider Consumer Services sector, which mixes movies and other services.',
 'MBEG':'Group is the feed industry (Wholesale Distributors, wholesale traders), the same group as GBCO. It is not widened to the whole Distribution Services sector, which mixes food and electronics distribution.',
 'MHOT':'Group is the feed industry (Hotels/Resorts/Cruise lines, hotels and resorts), the same group as SDTI. It is not widened to the wider Consumer Services sector, which mixes movies and other services.',
 'MMAT':'Group is the feed industry (Hotels/Resorts/Cruise lines, hotels and resorts), the same group as SDTI. It is not widened to the wider Consumer Services sector, which mixes movies and other services.',
 'ODIN':'Group is the feed industry (Investment Managers, asset and investment management), the same group as CCAP. It is not mixed with investment banks and brokers, a different business.',
 'SCTS':'Group is the feed industry (Miscellaneous Commercial Services), the same group as MOED. The businesses inside the label differ, so the comparison is approximate.',
 'SEIG':'Group is the feed industry (Investment Managers, asset and investment management), the same group as CCAP. It is not mixed with investment banks and brokers, a different business.',
 # D4. Structural explanations only; no fixed numbers that depend on the data of the day.
 'AFMC':'Group is the feed industry (Food Retail, grocery and food stores). It is not widened to the wider Retail Trade sector, which mixes apparel and specialty retail, different businesses.',
 'AMII':'Uses the wider Producer Manufacturing sector because the feed industry (Building Products) has too few peers with figures. Same approach as LCSW; the sector is all industrial manufacturers and the comparison is flagged weak.',
 'APSW':'Group is the feed industry (Textiles). It is not widened to the wider Process Industries sector, which mixes chemicals, paper and metals, different businesses.',
 'BIOC':'Group is the feed industry (Medical Distributors), the same group as ISPH. It is not widened to wholesale distributors or pharma makers, which have a different business model.',
 'EDFM':'Group is the feed industry (Food: Specialty/Candy), the same group as EFID. It is not widened to the wider Consumer Non-Durables sector, which mixes unlike businesses.',
 'EGREF':'Group is the feed industry (Investment Trusts/Mutual Funds). A fund is not mixed with investment managers or brokers, a different business.',
 'GTWL':'Group is the feed industry (Textiles). It is not widened to the wider Process Industries sector, which mixes chemicals, paper and metals, different businesses.',
 'MOIL':'Group is the feed industry (Oilfield Services/Equipment). It is not widened: the other energy names are refining, drilling and gas distribution, different businesses.',
 'MOIN':'Group is the feed industry (Multi-Line Insurance). It is not combined with the other insurance labels (property/casualty, life): even together the insurance group is too small for a comparison.',
 'RUBX':'Manual group: the card\'s reference pair (MEGM and MEPA), not the feed\'s Home Furnishings group, which holds one other name (ORWE). The pair\'s multiples are the card\'s own (scan session 2026-11-26), so the tab and the card agree; the tab does not follow their daily ratio while the card stays frozen there.',
 'SPIN':'Group is the feed industry (Textiles). It is not widened to the wider Process Industries sector, which mixes chemicals, paper and metals, different businesses.',
 'SPMD':'Group is the feed industry (Medical/Nursing Services). It is not widened to hospital operators or the wider Health Services sector, a different business mix.',
 'TALM':'Group is the feed industry (Other Consumer Services). It is not widened to the wider Consumer Services sector, which mixes hotels, movies and other services.',
 'VERT':'Uses the wider Technology Services sector because the feed industry (Packaged Software) has too few peers with figures. All members are technology companies; the comparison is flagged weak.',
 # D5. Structural explanations only; no fixed numbers that depend on the data of the day.
 'AALR':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'ACAP':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'ACTF':'Group is the feed industry (Investment Banks/Brokers) and is not widened to a broader sector.',
 'ADPC':'Group is the feed industry (Food: Meat/Fish/Dairy). It is not widened: the wider Consumer Non-Durables sector mixes tobacco, personal care and sweets, which are different businesses.',
 'ADRI':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'AIDC':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'AJWA':'Group is the feed industry (Food: Specialty/Candy), the same group as EFID. It is not widened to the wider Consumer Non-Durables sector, which mixes unlike businesses.',
 'AMES':'Group is the feed industry (Hospital/Nursing Management, hospital operators), the same group as CLHO. It is not widened to the wider Health Services sector.',
 'AMPI':'Group is the feed industry (Packaged Software) and is not widened to the wider Technology Services sector.',
 'BQDC':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'CFGH':'Group is the feed industry (Apparel/Footwear Retail). It is not widened to the wider Retail Trade sector, which mixes food and specialty retail, different businesses.',
 'CICH':'Group is the feed industry (Finance/Rental/Leasing, leasing and finance companies), the same group as AMIA, CNFN and VALU. It is not widened to the wider Finance sector.',
 'CPME':'Group is the feed industry (Financial Conglomerates, holding companies with mixed portfolios), the same group as AIH and OFH. The holdings differ from company to company, so the spread is wide.',
 'DGTZ':'Group is the feed industry (Information Technology Services) and is not widened to the wider Technology Services sector.',
 'DOMT':'Group is the feed industry (Food: Meat/Fish/Dairy). It is not widened: the wider Consumer Non-Durables sector mixes tobacco, personal care and sweets, which are different businesses.',
 'ECAP':'Group is the feed industry (Building Products), the same group as ENGC. It is not widened to a broader sector.',
 # D6. Structural explanations only; no fixed numbers that depend on the data of the day.
 'EGSA':'Group is the feed industry (Broadcasting). It is not widened to the wider Consumer Services sector, which mixes hotels and other services.',
 'FIRE':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'FTNS':'Group is the feed industry (Internet Software/Services) and is not widened to the wider Technology Services sector.',
 'GMCI':'Group is the feed industry (Wholesale Distributors, wholesale traders), the same group as GBCO. It is not widened to the whole Distribution Services sector, which mixes food and electronics distribution.',
 'GSSC':'Group is the feed industry (Food Retail, grocery and food stores). It is not widened to the wider Retail Trade sector, which mixes apparel and specialty retail, different businesses.',
 'IRON':'Group is the feed industry (Steel, steel producers), the same group as ISMQ. It is not widened.',
 # D7. Structural explanations only; no fixed numbers that depend on the data of the day.
 'NAHO':'Group is the feed industry (Investment Banks/Brokers) and is not widened to a broader sector.',
 'PHGC':'Group is the feed industry (Medical/Nursing Services). It is not widened to hospital operators or the wider Health Services sector, a different business mix.',
 'QNBE':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'RAKT':'Group is the feed industry (Pulp & Paper) and is not mixed with packaging companies, a different business.',
 'TWSA':'Group is the feed industry (Finance/Rental/Leasing, leasing and finance companies), the same group as AMIA, CNFN and VALU. It is not widened to the wider Finance sector.',
 'TYCN':'Group is the feed industry (Investment Banks/Brokers) and is not widened to a broader sector.',
 'UBEE':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'UPMS':'Group is the feed industry (Medical/Nursing Services). It is not widened to hospital operators or the wider Health Services sector, a different business mix.',
 'WCDF':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'WKOL':'Group is the feed industry, the same group as ORAS, and is not widened to a broader sector.',
 # D8. Structural explanations only.
 'AIHC':'The feed does not carry this stock, so there are no figures and no comparison.',
 'EEPM':'The feed does not carry this stock, so there are no figures and no comparison.',
 'EGS220N1C016':'The feed does not carry this stock, so there are no figures and no comparison.',
 'HALN':'The feed does not carry this stock, so there are no figures and no comparison.',
 'SIDC':'The feed does not carry this stock, so there are no figures and no comparison.',
 # D2. Structural explanations only; no fixed numbers that depend on the data of the day.
 'AFDI':'Group is the feed industry (Investment Banks/Brokers), the same group as ASPI and BTFH, and is not widened to a broader sector.',
 'ARAB':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'CANA':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'CEFM':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'CPCI':'Group is the feed industry, the same group as RMDA, MCRO, SIPC and MPCI, and is not widened to the whole Health Technology sector.',
 'EASB':'Group is the feed industry (Investment Banks/Brokers), the same group as ASPI and BTFH, and is not widened to a broader sector.',
 'EBSC':'Group is the feed industry (Investment Banks/Brokers), the same group as ASPI and BTFH, and is not widened to a broader sector.',
 'EGBE':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'ELNA':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'EOSB':'Group is the feed industry (Investment Banks/Brokers), the same group as ASPI and BTFH, and is not widened to a broader sector.',
 'FAIT':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'GRCA':'Group is the feed industry (Investment Banks/Brokers), the same group as ASPI and BTFH, and is not widened to a broader sector.',
 'IFAP':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'KWIN':'Group is the feed industry (Investment Banks/Brokers), the same group as ASPI and BTFH, and is not widened to a broader sector.',
 'MILS':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'MIPH':'Group is the feed industry, the same group as RMDA, MCRO, SIPC and MPCI, and is not widened to the whole Health Technology sector.',
 'MOSC':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'NEDA':'Group is the feed industry (agricultural chemicals and fertilizers), the same group as ABUK, MFPC, ICFC and EGCH.',
 'NIPH':'Group is the feed industry, the same group as RMDA, MCRO, SIPC and MPCI, and is not widened to the whole Health Technology sector.',
 'PRMH':'Group is the feed industry (Investment Banks/Brokers), the same group as ASPI and BTFH, and is not widened to a broader sector.',
 'RKAZ':'Group is the feed industry (agricultural chemicals and fertilizers), the same group as ABUK, MFPC, ICFC and EGCH.',
 'ROTO':'Group is the feed industry, the same group used for the other real-estate developers. P/B is read against asset-heavy peers.',
 'SAUD':'Banks are compared on P/B first. P/E is secondary and must not be read alone.',
 'SCFM':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.',
 'UEFM':'Group is the feed industry, the same group as ISMA and POUL, which mixes poultry, feed, sugar and milling companies, so the spread is wide.'}

# --- Manual peer groups (added 29 Nov 2026, pod3 round 2) -----------------------------------------
# Stocks whose feed industry has fewer than three peers with a P/B, or whose group the cards define themselves.
# Each entry is (group label, peer codes in the feed). The set is the same one the stock's card uses, so the tab and
# the card show one group. The stock itself is never in its own list.
MANUAL={
 'AREH':('Engineering & Construction',['GGCC','ORAS','IEEC','FNAR','NCCW','CRST']),
 'CCRS':('Real Estate Development (11 developers)',['HELI','OBRI','EHDR','ORHD','OCDI','ELSH','TMGH','AMER','PHDC','EMFD','ELKA']),
 'AMIA':('Investment holdings (manual group)',['NARE','ASPI','VLMRA','BTFH','ODIN','AIH']),
 'CIEB':('Bank P/B table (manual group)',['FAIT','EXPA','SAUD','CANA','ADIB','COMI','HDBK']),
 # Packaging (1 Dec 2026): one group of four cards, UNIP, MEPA, DTPP and RUBX, so every one of them reads the same names
 # at the same multiples. The set is MEGM, MEPA, UNIP and DTPP and each card excludes itself. RUBX's book value per share
 # is dated now (3.9163 = equity 240.93m / 61.52m shares, statements at 30 Sep 2026, 4 Dec 2026) but RUBX is still not a
 # peer inside another card: its card is the one that reads the group, and the packaging lines keep the four-name set.
 # EPPK is out of every set: suspended 10 Sep 2026.
 'UNIP':('Packaging (4-name group)',['MEGM','MEPA','DTPP']),
 'MEPA':('Packaging (4-name group)',['MEGM','UNIP','DTPP']),
 'DTPP':('Packaging (4-name group)',['MEGM','UNIP','MEPA']),
 'RUBX':('Packaging (4-name group)',['MEGM','MEPA','DTPP']),
}
# Peer P/B used instead of the feed ratio so the tab matches the card: the bank table's published figures, each
# developer's own 30 Sep 2026 book value (close / book value from studies_rest/studies_rest/pages), and VLMRA's
# reviewed book value (the feed's 26.90 contradicts the filed statements, see STUDY_PEER).
PEER_PB={
 'RUBX':{'MEGM':0.3689,'MEPA':3.6604},  # the card's two multiples as the card prints them, 4 decimals (scan session 2026-11-26): the card is frozen there, so the tab matches it, not today's ratio
 'MEPA':{'MEGM':0.37,'UNIP':1.35},  # the card's two multiples, as the card prints them (median 0.86, band 0.3689 / 0.86 / 1.35)
 'CIEB':{'FAIT':0.68,'EXPA':0.90,'SAUD':0.92,'CANA':1.27,'ADIB':1.45,'COMI':1.64,'HDBK':2.05},
 'CCRS':{'HELI':2.414,'OBRI':2.372,'EHDR':1.933,'ORHD':1.910,'OCDI':1.777,'ELSH':1.665,'TMGH':1.626,
         'AMER':1.612,'PHDC':1.597,'EMFD':0.877,'ELKA':0.418},
 'AMIA':{'VLMRA':0.963},
}
NOTES.update({
 'AREH':'Manual group: the six listed contractors in the feed industry, the same set as the card.',
 'CCRS':'Manual group: the 11 listed developers used on the developer cards (ROTO tourism and DAPH engineering consultancy excluded). Peer P/B is the peer close on its own 30 Sep 2026 book value.',
 'AMIA':'Manual group: six listed investment holdings, because the feed industry (Finance/Rental/Leasing) has one other member.',
 'CIEB':'Manual group: the bank P/B table used on the bank cards (CIEB excluded).',
 'ASCM':'Group is the feed industry (Construction Materials, cement producers). The card values ASCM on the coverage P/E set instead, because cement P/B is not comparable to a mining contractor, so the P/B line here is context only.',
 'APSW':'Group is the feed industry (Textiles). Only two listed textile companies carry a P/B and the stock has no readable statements, so no comparison.',
})
def make_note(c,res):
    parts=[NOTES[c]] if c in NOTES else []
    for key,lab in (('pb','P/B'),('pe','P/E')):
        r=res['reason_'+key]
        if r=='no_own_figure': parts.append('The feed has no own %s for this stock.'%lab)
        elif r=='no_peers': parts.append('Fewer than 3 peers with a %s in the feed group, so no %s comparison.'%(lab,lab))
    return ' '.join(parts) or None
REVIEWED_BVPS={'CNFN':3.68}  # CNFN has no studies_rest page; BVPS from its reviewed study in guide.tsx (reviewed 2026-11-25): parent equity 4,400.1m / 1,196.3m shares
# Peer ratios from the reviewed study when the feed's figures contradict it. VLMRA (Valmore Holding, reviewed 2026-11-25, 9M2026 consolidated
# statements in USD, EY limited review unqualified, as of 30 Sep 2026): BVPS 21.94 EGP (parent equity $496.7m / 1,177.1m shares, converted at
# 51.9854 EGP/USD), adjusted full-year EPS 4.00 EGP. The feed carries BVPS 26.90 and EPS 5.21 for both Valmore lines, which disagree with the
# filed statements, so the study figures win. Ratios are computed at the peer's own session close, same as the own-figure fallback.
# REMINDER: these BVPS/EPS are hard-coded until the 12M2026 statements land and the study is updated; keep scripts/fundamentals.py
# STUDY_DERIVED in sync.
PACKING={'UNIP','MEPA','DTPP','RUBX'}
# Packaging (1 Dec 2026): the peer multiples and the card's own multiple are read from the cards themselves, so the tab cannot
# drift from them. PACK_PB is what the cards print for each peer; PACK_OWN is the card's own price over its own book value per
# share. DTPP's book value per share 13.48 is the figure its packaging line prints (its own card is a P/E card and carries no
# book value field).
def _pack_from_cards():
    pb, own, bv_fallback = {}, {}, {'DTPP': 13.48}
    _RR = json.load(open('fairvalue/ranges.json', encoding='utf8'))['rows']
    for _c in sorted(PACKING):
        _p = Path('studies_rest/studies_rest/pb/%s.json' % _c)
        if not _p.exists(): continue
        _d = json.load(open(_p, encoding='utf8'))
        for _pr in _d.get('peers') or []:
            if _pr.get('code') and _pr.get('pb') and _pr.get('applied', True) is not False:
                pb[_pr['code']] = round(float(_pr['pb']), 4)
        _r = (_RR.get(_c) or {})
        _bv = _r.get('base') if _r.get('method') == 'pb' else (_d.get('bvps') or _d.get('own_bvps') or bv_fallback.get(_c))
        _px = _r.get('price') if _r.get('price') is not None else _d.get('price')
        if _bv and _px: own[_c] = round(float(_px) / float(_bv), 2)
    return pb, own
PACK_PB, PACK_OWN = _pack_from_cards()
def _pack_norange():
    out = set()
    for _c in sorted(PACKING):
        _p = Path('studies_rest/studies_rest/pb/%s.json' % _c)
        if _p.exists() and json.load(open(_p, encoding='utf8')).get('status') == 'no_range': out.add(_c)
    return out
PACK_NORANGE = _pack_norange()  # a packaging card with no range: the tab shows no comparison for it, so the two agree
STUDY_PEER={'VLMRA':{'bvps':21.94,'eps':4.00}}
def reviewed_bvps(c):
    # Book value per share from the stock's reviewed study page (9M 2026 statements, as of 30 Sep 2026). Only positive values count.
    # THIS INPUT HAS NO WRITER (28 December 2026): studies_rest/studies_rest/pages/<CODE>.json is not regenerated by
    # anything in this repo - news_pull.py writes only the seven news fields, and study_page_build.py is a one-off import
    # with no caller because the specs it eats are not in the repo. A book read from here is a number nobody maintains:
    # PHAR's page says 34.93 (associate investment deducted) while its own pb card states 37.15 on the un-deducted basis
    # "same as the comparables", so this fallback and the card disagree by 6%; DSCW differs by 26%. Treat a P/B that
    # comes through this path as reviewed once, not as current, and see scripts/page_ratio_check.py for the check that
    # does run over the pages.
    # BONY excluded: its study book value is a valuer's upper bound (asset revaluation), not the reported equity,
    # and the UI has no way to flag that, so a computed P/B would mislead. BONY keeps quality 'none' for P/B.
    if c=='BONY': return None
    try:
        v=json.loads(Path('studies_rest/studies_rest/pages/%s.json'%c).read_text())['stocks'][c]['book_value']['value']
        return v if isinstance(v,(int,float)) and v>0 else None
    except Exception:
        return REVIEWED_BVPS.get(c)
BANK_INDUSTRIES={'Regional Banks','Major Banks'}
# Second share line of the same company (identical market cap in the feed). Excluded as a peer so one company is not counted twice.
# VLMR is Valmore's USD line, removed from the app 28 Nov (VLMRA is the EGP line the app carries), so Valmore is counted once, as VLMRA. FAITA is FAIT's USD line.
DUP={'VLMR','FAITA'}
# Not a peer anywhere: EPPK is out of every peer set, MEPA's included (EPPK is suspended).
# Removed from the app 1 Dec 2026 (no trading, or removed earlier that day); they stay in the feed, so they must never be admitted as a peer.
NO_PEER={'FERC','EPPK','ACFR','BIDI','DEIN','EGOTH','GPPL','GTEX','ICLE','MISR','MITR','MMHC','NBCC','NDRL','NFCI','NMIN','POCO','RTVC','SAIB','SEIGA','SIEG','SPHT'}  # FERC added 4 Dec 2026: removed from the app on 3 Dec (remove5), so it is out of every peer group; MEGM is NOT here, it stays a peer on the packaging group with its frozen 26 Nov multiple
# USD-priced lines (price in USD, not EGP). Kept out of EGP totals and peer medians, so they are excluded as peers everywhere. Their own entries stay; only their peer membership is removed.
USD={'MOIL','NAHO','GTEX','EGBE','ELAB','ENPI','EGSA','CFGH','PMSC','SAIB','SPHT','NDRL','GPPL'}
# Stocks the feed does not carry at all (no price, no industry, no figures). They get an empty entry, not a job failure.
NOFEED={'AIHC','EEPM','EGS220N1C016','EGS73M81C012','HALN','SIDC'}
def post(b):
    req=urllib.request.Request('https://scanner.tradingview.com/egypt/scan',data=json.dumps(b).encode(),headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req,timeout=40).read())
from zoneinfo import ZoneInfo
HOL=set()
for a,b in [("2026-01-07",None),("2026-01-29",None),("2026-03-19","2026-03-23"),("2026-04-13",None),("2026-04-25",None),("2026-05-07",None),("2026-05-26",None),("2026-05-27","2026-05-31"),("2026-06-18",None),("2026-07-02",None),("2026-07-23",None),("2026-08-27",None),("2026-10-06",None)]:
    x=datetime.date.fromisoformat(a);y=datetime.date.fromisoformat(b or a)
    while x<=y: HOL.add(x);x+=datetime.timedelta(1)
def expected_session():
    # latest session whose data should exist: today if open and Cairo time >= 15:00, else the previous trading day. Same holiday list as calendar.js (2026 only).
    n=datetime.datetime.now(ZoneInfo('Africa/Cairo'));d=n.date()
    if n.time()<datetime.time(15,0): d-=datetime.timedelta(1)
    for _ in range(31):
        if d.weekday() not in (4,5) and d not in HOL: return d.isoformat()
        d-=datetime.timedelta(1)
    return None
def sess(r):
    t=r.get('time')
    return datetime.datetime.fromtimestamp(t,datetime.timezone.utc).date().isoformat() if isinstance(t,(int,float)) and t>0 else None
def pos(v): return v if isinstance(v,(int,float)) and v>0 else None
# Par-value placeholders: for a stock that has never traded the feed shows its nominal (par) value as open=high=low=close
# with volume 0 (seen 29 Nov 2026: 24 stocks at exactly 10, 5 or 1). That number is not a price and must not reach a card.
# Rule: volume 0, open=high=low=close, close in PAR, AND the repo's stock_status.json lists the stock as never traded
# (not_trading_yet / no_trades_in_data / temporary_listing_sme). Halted stocks keep their real last price (not matched).
PAR={1,5,10}
NEVER_TRADED={'not_trading_yet','no_trades_in_data','temporary_listing_sme'}
try:
    # resolved from the script folder (repo root), never from the working directory
    STATUS={r['code']:r.get('status') for r in json.loads((Path(__file__).resolve().parent/'stock_status.json').read_text())['stocks']}
except Exception as e:
    STATUS=None
    print('WARNING: stock_status.json unreadable (%s); NO par placeholder is nulled this run'%e)
def par_like(r):
    return bool(r) and r.get('volume')==0 and isinstance(r.get('close'),(int,float)) and r['close'] in PAR and r.get('open')==r.get('high')==r.get('low')==r['close']
def placeholder(c,r):
    return par_like(r) and STATUS is not None and STATUS.get(c) in NEVER_TRADED
MIN_N={}  # no per-stock override: every group now runs at n>=3
MED_DP={'RUBX':4}  # RUBX's card prints its two multiples and the median at 4 decimals; every other code keeps 2
def med(vals):
    return round(st.median(vals),2) if vals else None
try:
    if SCAN_FILE:
        # Offline rebuild from a saved scan payload ({code: {column: value}}). Same rows the live scan returns, no network call.
        rows={c:dict(r) for c,r in json.loads(SCAN_FILE.read_text()).items()}
    else:
        data=post({'symbols':{'query':{'types':[]},'tickers':[]},'columns':COLS,'range':[0,600]})['data']
        rows={x['d'][0]:dict(zip(COLS,x['d'])) for x in data}
    # FEED RENAME, verified 28 December 2026 against the scan itself: TradingView's Egypt scan carries this stock
    # as AIHC and no longer as AIH (EGX:AIH returns 0 rows, EGX:AIHC returns 1, and the 299-row scan contains AIHC
    # and not AIH). The app publishes AIH, so the lookup falls back to the feed's symbol and prints that it did.
    # A lookup, never a merge: when the feed carries the published code itself that row wins untouched, and when it
    # carries neither the stock stays missing and the pull still fails - the alias cannot turn a missing stock into a
    # pass. This decides whether AIH's peer row refreshes; it is not a basis for restating AIH's own price.
    ALIAS={'AIH':'AIHC'}
    for _pub,_feed in ALIAS.items():
        if _pub not in rows and _feed in rows:
            rows[_pub]=rows[_feed]
            print('ALIAS: %s read from feed symbol %s (feed rename, verified 2026-12-28); published code stays %s'%(_pub,_feed,_pub))
    missing=[c for c in list(G)+list(MANUAL) if c not in rows and c not in NOFEED]
    if len(rows)<200: raise AssertionError('feed returned only %d stocks'%len(rows))
    if missing: raise AssertionError('stocks missing from feed: '+', '.join(missing))
except Exception as e:
    # keep the old data and its old generated_utc, but mark it stale so the UI can show it; exit 1 fails the job (alert)
    now=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    try: old=json.loads(OUT.read_text())
    except Exception: old={'stocks':{}}
    old['status']='stale';old['stale_checked_utc']=now;old['stale_reason']=type(e).__name__+': '+str(e)[:120]
    OUT.write_text(json.dumps(old,ensure_ascii=False,indent=1))
    print('FEED FAILED, old data kept and marked stale:',e);sys.exit(1)
from collections import Counter
unexplained=[c for c,r in rows.items() if par_like(r) and not placeholder(c,r)]
if unexplained: print('WARNING: par-like feed rows not confirmed as never traded by stock_status.json (price kept):',', '.join(sorted(unexplained)))
print('par placeholders nulled:',len([c for c,r in rows.items() if placeholder(c,r)]))
sd=Counter(sess(r) for r in rows.values() if sess(r)).most_common(1)[0][0]  # latest daily-bar date shared by most stocks
out={'price_session':sd,'generated_utc':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
 'source':'TradingView scanner egypt/scan (single source, not cross-checked, reuse terms unverified)',
 'expected_session':expected_session(),'up_to_date':sd==expected_session(),'note':'Peer groups are the feed\'s own labels, not EGX official sectors. Medians exclude the stock itself. Hint only, not fair value.','stocks':{}}
GROUPS={**G, **{k:(v[0], None) for k, v in MANUAL.items()}}
for c,(label,f) in GROUPS.items():
    me=rows.get(c)
    if c in MANUAL:
        peers=[(k,r) for k,r in rows.items() if k in MANUAL[c][1] and k not in DUP and k not in USD and k not in NO_PEER and not placeholder(k,r)]
    else:
        peers=[(k,r) for k,r in rows.items() if k!=c and k not in DUP and k not in USD and k not in NO_PEER and f(r) and not placeholder(k,r)]
    rd=lambda v:round(v,2) if v else None
    ph=bool(me) and placeholder(c,me)
    res={'group':label,'feed_industry':me['industry'] if me else None,'price_session':None if ph else (sess(me) if me else None),'price':None if ph else (me['close'] if me else None),'pb':(PACK_OWN[c] if c in PACK_OWN else (rd(pos(me['price_book_fq'])) if me else None)),'pe':rd(pos(me['price_earnings_ttm'])) if me else None}
    # Own-figure fallback when the feed's ratio fields are null: compute from feed components (same source, same session), then from the reviewed study's book value per share.
    if me and res['pb'] is None:
        bv=pos(me.get('book_value_per_share_fq'))
        if bv and res['price']: res['pb']=rd(res['price']/bv);res['pb_src']='feed:book_value_per_share_fq'
        else:
            bv=reviewed_bvps(c)
            if bv and res['price']: res['pb']=rd(res['price']/bv);res['pb_src']='reviewed-study:book value per share (9M 2026 statements, as of 30 Sep 2026)'
    _ov=OVERRIDES.get(c)
    if _ov and res.get('price'):
        if _ov.get('bvps'):
            res['pb']=rd(res['price']/float(_ov['bvps'])); res['pb_src']='override: '+str(_ov.get('bvps_basis') or '')+' (as of '+str(_ov.get('bvps_as_of') or '?')+')'
        if _ov.get('eps'):
            res['pe']=rd(res['price']/float(_ov['eps'])); res['pe_src']='override: '+str(_ov.get('eps_basis') or '')+' (as of '+str(_ov.get('eps_as_of') or '?')+')'
    if me and res['pe'] is None:
        eps=pos(me.get('earnings_per_share_basic_ttm'))
        if eps and res['price']: res['pe']=rd(res['price']/eps);res['pe_src']='feed:earnings_per_share_basic_ttm'
    for key,fld in (('pb','price_book_fq'),('pe','price_earnings_ttm')):
        def pval(kr,key=key,fld=fld):
            k,r=kr;o=STUDY_PEER.get(k)
            if key=='pb' and c in PACKING and k in PACK_PB: return PACK_PB[k]
            if key=='pb' and k in PEER_PB.get(c,{}): return PEER_PB[c][k]
            if o and r['close']:
                base=o['bvps'] if key=='pb' else o['eps']
                pv=r['close']/base
                return pv if pv>0 else None
            return pos(r[fld])
        v=sorted(x for x in (pval(kr) for kr in peers) if x is not None)
        minn=MIN_N.get(c,3)
        n=len(v);res['n_'+key]=n;res['median_'+key]=(round(st.median(v),MED_DP.get(c,2)) if n>=minn else None)
        if res[key] is not None and n>=minn: res['vs_'+key]='cheaper' if res[key]<res['median_'+key] else 'dearer' if res[key]>res['median_'+key] else 'same'
        else: res['vs_'+key]=None
        res['range_'+key]=[v[0],v[-1]] if n else None
        if key=='pb':
            # the tab shows the smallest and largest peer multiple, not the card's quartile band: say so, so the two are not read as the same thing
            res['range_pb_kind']='min_max'
            res['range_pb_label_ar']='أقل رقم وأعلى رقم في الشركات المقارنة (مش أرباع النطاق اللي في الكارت)'
        wide=n>=3 and (v[-1]>5*med(v) or v[0]<0.2*med(v))
        res['comparable_'+key]=res['vs_'+key] is not None   # medians/ranges may be stored for context but are a comparison only when this is true
        res['range_'+key+'_show']=n>=minn and not wide       # hide ranges under the code's minimum count or with extreme values
        res['reason_'+key]=None if res['comparable_'+key] else ('no_own_figure' if res[key] is None else 'no_peers')
    if ph: res['price_note']='the feed shows the par value (%s), not a market price'%me['close']
    ql=lambda n,minn=MIN_N.get(c,3):'none' if n<minn else 'weak' if n<5 else 'ok'
    if c in PACK_NORANGE:
        res['pb']=None; res['comparable_pb']=False; res['vs_pb']=None; res['median_pb']=None; res['range_pb']=None; res['range_pb_show']=False
        res['reason_pb']='card_has_no_range'
        res['no_range_note_ar']='الكارت بتاع الشركة دي مفيش فيه نطاق، فالتاب مش بيعرض مقارنة ليها'
    res['quality_pb']=ql(res['n_pb']);res['quality_pe']=ql(res['n_pe'])
    # overall quality = the best metric that has an own figure (a valid comparison on one metric is not hidden by the other)
    n=max([res[k] for k in('n_pb','n_pe') if res['pb' if k=='n_pb' else 'pe'] is not None] or [0])
    res['quality']=ql(n)
    res['quality_reason']=None if res['quality']!='none' else ('no_own_figure' if res['pb'] is None and res['pe'] is None else 'no_peers')
    res['pe_secondary']=(me['industry'] if me else None) in BANK_INDUSTRIES   # banks: P/B first, vs_pe must not be read alone
    res['note']=make_note(c,res)
    out['stocks'][c]=res
# the card prints its own price and date; the row above is the live scan session, so state both
for _c in ('UNIP', 'MEPA', 'DTPP', 'RUBX'):
    _row = out.get('stocks', {}).get(_c)
    _p = Path('studies_rest/studies_rest/pb/%s.json' % _c)
    if _row is not None and _p.exists():
        _d = json.loads(_p.read_text(encoding='utf8'))
        _row['card_price_note'] = ('card price %s on %s; this row is the live scan session %s'
                                   % (_d.get('price'), _d.get('price_date'), _row.get('price_session')))

try: old=json.loads(OUT.read_text())
except Exception: old=None
core=lambda d:{k:v for k,v in d.items() if k not in('generated_utc','status','stale_checked_utc','stale_reason','checked_utc','expected_session','up_to_date')}
if old and core(old)==core(out):
    out['generated_utc']=old['generated_utc']  # unchanged data keeps its old stamp, never restamped as new
out['checked_utc']=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
OUT.write_text(json.dumps(out,ensure_ascii=False,indent=1))
for c,r in out['stocks'].items(): print(c,r['pb'],r['median_pb'],r['n_pb'],'|',r['pe'],r['median_pe'],r['n_pe'],r['quality'],r['quality_reason'],r['vs_pb'],r['vs_pe'],'pe_secondary' if r['pe_secondary'] else '')
