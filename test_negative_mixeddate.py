#!/usr/bin/env python3
# Negative test (QA condition on the flag-2 guard extension, 2 Dec): a peer whose old-date marker is absent
# both in the field and card-level must still make the engine REFUSE (raise -> card skipped), never skip silently.
# Fixture: UNIP lines_ar[1] with MEGM's code separated from its multiple and no (سعر ...) marker.
import importlib.util, io, json, os, shutil, subprocess, sys
SRC = sys.argv[1] if len(sys.argv) > 1 else '.'
TMP = '/tmp/t41neg'
subprocess.check_call(['bash', '-c', 'rm -rf %s && cp -r %s %s' % (TMP, SRC, TMP)])
pb_p = os.path.join(TMP, 'studies_rest/studies_rest/pb/UNIP.json')
pb = json.load(open(pb_p))
old = 'MEGM 0.369 (سعر 26 نوفمبر، والسهم مش بتداول من أبريل 2022)'
assert old in pb['lines_ar'][1], 'fixture anchor missing in pb'
pb['lines_ar'][1] = pb['lines_ar'][1].replace(old, 'MEGM بسعر 0.3689')
json.dump(pb, open(pb_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
open(pb_p, 'a', encoding='utf-8').write('\n')
ct_p = os.path.join(TMP, 'fairvalue/card_templates.json')
ct = json.load(open(ct_p))
row = ct['rows']['UNIP']['fields']['lines_ar']
found = False
for i, l in enumerate(row):
    if old in l:
        row[i] = l.replace(old, 'MEGM بسعر 0.3689'); found = True
assert found, 'fixture anchor missing in template'
open(ct_p, 'w', encoding='utf-8').write(json.dumps(ct, ensure_ascii=False, indent=1))
spec = importlib.util.spec_from_file_location('eng', os.path.join(TMP, 'scripts/pilot_peer_reprice.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
rep = m.run(TMP, dry=True)
sk = rep.get('UNIP', {})
assert 'skipped' in sk, 'UNIP converted despite the unlabelled mixed-date peer - GUARD HOLE'
# A CHECK'S MESSAGE IS PART OF ITS TEST, so changing the message changed this test: the refusal used to say "without its
# code" and now says what it measures - "matches one peer and the sentence does not read as a list of peer multiples".
# The assertion accepts both and matches the words that carry the meaning rather than the whole sentence, so the next
# rewording does not have to come back here.
assert ('different dates' in str(sk['skipped'])) or ('without its code' in str(sk['skipped'])) or ('does not read as a list of peer multiples' in str(sk['skipped'])), 'unexpected skip reason: %s' % sk['skipped']
assert 'before' in rep.get('MEPA', {}), 'control failed: MEPA should still convert'
print('PASS negative mixed-date guard: engine refuses (skip with "different dates") when a peer has no label in the field and none card-level; MEPA control converts')
