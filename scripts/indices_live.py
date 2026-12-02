#!/usr/bin/env python3
"""Each block (egx30, egx70) carries its own fetched_at_utc = when that value was first fetched (unchanged values keep their old stamp). No top-level fetched_at_utc: the file has written_at_utc only.
Writes indices.json: egx30 (TradingView EGX:EGX30, fallback Starta) and egx70 (TradingView EGX:EGX70EWI).
Fail-soft: if one index fails its fetch or validation, its old block is kept; the job fails only when BOTH fail.
Run from the repo root in the existing 'indices' workflow step. Usage: update_indices.py [OUT_PATH]"""
import json,sys,urllib.request,datetime
from zoneinfo import ZoneInfo
OUT=sys.argv[1] if len(sys.argv)>1 else 'indices.json'
UA={'User-Agent':'Mozilla/5.0'}
def num(x): return isinstance(x,(int,float)) and not isinstance(x,bool)
def clean(x):
    x=round(float(x),2)
    return 0.0 if x==0 else x          # no "-0.0"
def tv(sym,name):
    body={'symbols':{'tickers':[sym]},'columns':['name','close','change','change_abs','time']}
    req=urllib.request.Request('https://scanner.tradingview.com/egypt/scan',data=json.dumps(body).encode(),headers={**UA,'Content-Type':'application/json'})
    rows=json.load(urllib.request.urlopen(req,timeout=30)).get('data') or []
    if len(rows)!=1 or rows[0]['s']!=sym: raise ValueError(sym+' row missing')
    n,c,ch,ca,t=rows[0]['d']
    if not all(num(x) for x in (c,ch,ca,t)) or c<=0: raise ValueError('bad '+sym)
    date=datetime.datetime.fromtimestamp(t,datetime.timezone.utc).strftime('%Y-%m-%d')   # daily bar time = session date (08:00 UTC)
    return {'name':name,'close':round(c,2),'chg':clean(ch),'chg_abs':clean(ca),'date':date,'source':'TradingView '+sym+' (delayed 15 min, single source)'}
def starta_blocked():
    try:
        st=json.load(open('idx/source_status.json'))
        age=(datetime.datetime.now(ZoneInfo('Africa/Cairo'))-datetime.datetime.fromisoformat(st['checked_at'])).total_seconds()/3600
        return st.get('status')=='blocked' and 0<=age<6
    except (OSError,ValueError,KeyError): return False
def egx30_starta():
    if starta_blocked(): raise ValueError('Starta blocked (idx/source_status.json), no request')
    d=json.load(urllib.request.urlopen(urllib.request.Request('https://startamarkets.com/api/v1/egx30/index',headers=UA),timeout=30))
    q=d.get('quote') or {}
    if not d.get('available') or not all(num(q.get(x)) for x in ('value','change','changePercent')) or q['value']<=0: raise ValueError('bad EGX30 Starta')
    return {'name':'EGX 30','close':q['value'],'chg':round(q['changePercent'],2),'chg_abs':round(q['change'],2),'source':'Starta live quote'}
def egx30():
    # 1) TradingView (15 min delayed), 2) Starta live quote, 3) caller keeps the old block (26/11 close fallback)
    try: return tv('EGX:EGX30','EGX 30')
    except Exception as e1:
        try: return egx30_starta()
        except Exception as e2: raise ValueError('TV: %s; Starta: %s'%(str(e1)[:60],str(e2)[:60]))
def egx70(): return tv('EGX:EGX70EWI','EGX 70 EWI')
NOW=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
try: old=json.load(open(OUT))
except Exception: old={}
oi=old.get('indices',{})
new={};errs=[];failed=set()
def core(b): return {k:v for k,v in (b or {}).items() if k!='fetched_at_utc'}
for k,f in (('egx30',egx30),('egx70',egx70)):
    try:
        b=f()
        ob=oi.get(k)
        # same value as before: keep the old stamp (no new commit, no fresher look)
        b['fetched_at_utc']=(ob.get('fetched_at_utc') or old.get('fetched_at_utc') or NOW) if ob and core(ob)==core(b) else NOW
        new[k]=b
    except Exception as e:
        errs.append(k+': '+str(e)[:80]);failed.add(k)
        if k in oi:
            new[k]=dict(oi[k])          # keep old block with its old stamp
            new[k].setdefault('fetched_at_utc',old.get('fetched_at_utc'))   # migration: old files had the stamp at top level
if failed>={'egx30','egx70'}: raise SystemExit('both indices failed: '+'; '.join(errs))
if errs: print('kept old for:',errs)
if oi!=new:
    out={'source':'https://startamarkets.com/api/v1/egx30/index and https://scanner.tradingview.com/egypt/scan','note':'delayed free data, not real-time. Read the stamp inside each block, not the file time.','indices':new,'written_at_utc':NOW}
    json.dump(out,open(OUT,'w'),ensure_ascii=False,indent=1);print('updated')
else: print('unchanged')
