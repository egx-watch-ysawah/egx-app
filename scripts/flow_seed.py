#!/usr/bin/env python3
"""flow_seed.py HIST_DIR: if HIST_DIR/chunk_0.json is missing, rebuild it from the committed base64 seed (flow_hist_seed/part_*.b64 + manifest.json), checking every sha256.
Same logic as the seed step of flow-signal.yml. Exit 1 when the seed is missing or fails verification. Usage: python3 scripts/flow_seed.py flow_hist"""
import base64, gzip, hashlib, json, os, sys
hd = sys.argv[1]; os.makedirs(hd, exist_ok=True)
if os.path.getsize(os.path.join(hd, 'chunk_0.json')) > 0 if os.path.exists(os.path.join(hd, 'chunk_0.json')) else False: print('history present, no seed needed'); sys.exit(0)
d = 'flow_hist_seed'; m = json.load(open(os.path.join(d, 'manifest.json'))); buf = b''
for p in m['parts']:
    raw = open(os.path.join(d, p['file']), 'rb').read()
    if hashlib.sha256(raw).hexdigest() != p['sha256']: sys.exit('bad part hash: ' + p['file'])
    buf += raw
gz = base64.b64decode(buf)
if hashlib.sha256(gz).hexdigest() != m['original_sha256']: sys.exit('bad seed hash')
data = json.loads(gzip.decompress(gz))
if not isinstance(data, dict) or len(data) < 50: sys.exit('seed has too few symbols')
json.dump(data, open(os.path.join(hd, 'chunk_0.json.tmp'), 'w')); os.replace(os.path.join(hd, 'chunk_0.json.tmp'), os.path.join(hd, 'chunk_0.json'))
open(os.path.join(hd, 'chunk_0.meta'), 'w').write('{}'); print('seeded from flow_hist_seed:', len(data), 'symbols')
