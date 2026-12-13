import json,sys
# Explicit display allowlist projection (no recursive blacklist). Only fields the UI reads are copied;
# anything else (study_*, value_full, provenance, derivation, caveats, filing, research, ...) never reaches the served file.
def num(x):return isinstance(x,(int,float)) and not isinstance(x,bool)
def proj(r):
  d=r.get('display')
  # served-text allowlist: only UTOP's valuation sentence ships from the generator. The non-UTOP
  # market_multiple sentences the generator writes carry the computed multiple in Arabic prose and are
  # blanked here; hold_only sentences render, so they stay. The guard DOES render a row's own
  # sentence for these codes (valuationGuard.displayCard: STATUS_LABELS[code] || row sentence ||
  # generic line), so a sentence a person wrote for a code is re-applied by mmc_refresh from
  # fairvalue/mmc_recorded_reasons.json after this projection. Do not hand-edit the served JSON.
  sent=r['sentence_ar']
  if r['state']=='market_multiple' and r['code']!='UTOP':sent=''
  o={'code':r['code'],'state':r['state'],'sentence_ar':sent}
  if not isinstance(d,dict):return o
  p={k:d[k] for k in ('close','close_date','price_date') if k in d}
  if r['code']=='UTOP' and r['state']=='market_multiple':
    f=d.get('figure')
    if isinstance(f,dict) and f.get('display') is not False:
      p['figure']={k:f[k] for k in ('value','period_display_ar') if k in f}
    if num(d.get('market_multiple')):p['market_multiple']=d['market_multiple']
  ps=d.get('peer_statistics')
  if isinstance(ps,dict) and ps.get('display') is not False:
    p['peer_statistics']={'members':[m for m in ps.get('members',[]) if isinstance(m,str)],'has_values':ps.get('values') is not None}
  o['display']=p;return o
def strip(src):
  j=json.load(open(src));return {'schema':j['schema'],'lexicon':j['lexicon'],'rows':{c:proj(r) for c,r in j['rows'].items()}}
if __name__=='__main__':
  json.dump(strip(sys.argv[1]),open(sys.argv[2],'w'),ensure_ascii=False,indent=1)
