#!/usr/bin/env python3
"""mmc_refresh.py: rebuild fairvalue/market_multiple_cards.json on the store close. Runs market_multiple_card.py (full facts), keeps the served allowlist projection
(same one as before: only close, close_date, price_date, figure and peer statistics ship; UTOP is the only market_multiple sentence that ships), drops MEPA (not served in main), writes indent=1 + newline.
Usage: python3 scripts/mmc_refresh.py <root> <full_json> <strip_script>"""
import json, sys, importlib.util
root, full, stripp = sys.argv[1:4]
sp = importlib.util.spec_from_file_location('s', stripp); s = importlib.util.module_from_spec(sp); sp.loader.exec_module(s)
g = s.strip(full); g['rows'].pop('MEPA', None)
open(f'{root}/fairvalue/market_multiple_cards.json', 'w', encoding='utf8').write(json.dumps(g, ensure_ascii=False, indent=1) + '\n')
print(len(g['rows']), 'rows')
