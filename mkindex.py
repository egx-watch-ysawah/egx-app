import json,sys,os,time,datetime,urllib.request,urllib.error
import numpy as np,pandas as pd
from pathlib import Path
from zoneinfo import ZoneInfo
from egx import ind,quality,RULES
T0=time.monotonic()
MAX_TOTAL_S=float(os.environ.get('MKINDEX_MAX_SECONDS','300'))   # whole run: after this nothing more is requested (the job step also has its own timeout-minutes)
REQ_TIMEOUT_S=float(os.environ.get('MKINDEX_REQ_TIMEOUT','20'))  # one request (was 40 s for Starta, 30 s for TradingView)
BREAKER_N=int(os.environ.get('MKINDEX_BREAKER','3'))             # this many symbols in a row that fail on the network: Starta counts as blocked for this run
class SourceBlocked(Exception):pass
def remaining():return MAX_TOTAL_S-(time.monotonic()-T0)
def req_timeout():
    r=remaining()
    if r<=1:raise SourceBlocked('total time cap %ds reached'%MAX_TOTAL_S)
    return min(REQ_TIMEOUT_S,r)
def starta_gate(path='idx/source_status.json',hours=6):
    # reason when source_status.json says blocked and checked_at is under `hours` old, else None. Local file only, no request.
    try:
        st=json.loads(Path(path).read_text())
        if st.get('status')!='blocked':return None
        age=(datetime.datetime.now(ZoneInfo('Africa/Cairo'))-datetime.datetime.fromisoformat(st['checked_at'])).total_seconds()/3600
        if 0<=age<hours:return 'blocked at %s (%.1f h ago): %s'%(st['checked_at'],age,st.get('reason'))
    except Exception:pass
    return None
_gate=starta_gate()
if _gate:print('Starta skipped, no request made:',_gate)   # no Starta request this run; the TradingView scanner part and the 6 full-page rows still run (blocked path below)
def is_net_error(e):
    # counts toward the breaker: our time cap, timeouts, connection errors, URLError (no answer), HTTP 429, 403 and 5xx. Not 404, 400 or other 4xx (one stock missing is not a blocked source).
    if isinstance(e,SourceBlocked):return True
    if isinstance(e,urllib.error.HTTPError):return e.code in (429,403) or e.code>=500
    return isinstance(e,(urllib.error.URLError,TimeoutError,ConnectionError))
STAGE=Path(os.environ.get('MKINDEX_STAGE','idx_stage'))   # per-stock files are written here and moved into idx/ only after a full run without a block
TV='https://scanner.tradingview.com/egypt/scan'
import full_pages
PAGES=full_pages.codes()   # the rows with a full analysis page: the only rows the gated scan and the patch touch
if not PAGES:print('full_pages.json names no codes: nothing is refreshed this run')
FULL_PAGES=set(PAGES)   # the same fact drives the flag: one list, one meaning
def post(body):
    req=urllib.request.Request(TV,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req,timeout=req_timeout()).read())
def cols(lang,symset=None,tickers=None):
    b={'symbols':{'query':{'types':[]},'tickers':tickers or []},'columns':['name','description','close','change','volume'],'range':[0,400],'options':{'lang':lang}}
    if symset:b['symbols']={'symbolset':[symset]}
    return {x['d'][0]:x['d'] for x in post(b)['data']}
e30=[] if _gate else list(cols('en','SYML:EGX;EGX30'))   # gate on: no whole-market scan, only the 6 full-page tickers below
e70=[] if _gate else json.loads(Path('index70.json').read_text())['codes']
# One company, two lines: VLMR is Valmore's USD line, VLMRA its EGP line (https://ir.valmore.com/en/share-and-corporate-information).
# The feed lists both in EGX30, so the list had 31. Keep the EGP line (the app's prices and turnover are in pounds).
NAME_AR=json.loads(Path('names_ar.json').read_text(encoding='utf-8'))  # official Arabic names where the feed's Arabic field is English (see names_ar.json)
TWIN={'VLMR':'VLMRA'}
e30=[c for c in e30 if not (c in TWIN and TWIN[c] in e30)]
e70=[c for c in e70 if not (c in TWIN and TWIN[c] in e70)]
allc=list(PAGES) if _gate else list(dict.fromkeys(e30+e70))
tick=['EGX:'+c for c in allc]
if _gate and tick:en=cols('en',tickers=tick);ar=en   # one TradingView scanner request for the full-page tickers
elif _gate:en={};ar={}   # no codes in full_pages.json: no request at all, because an empty tickers list is not a request for the whole market
else:ar=cols('ar',tickers=tick);en=cols('en',tickers=tick)
BACKOFF_S=(2,8,20)
def fetch_json(url,opener=None,sleep=time.sleep):
    # Retry 429 and connection errors (HTTP 5xx too) with backoff, like scripts/fetch_flow_hist.py. Other errors raise at once.
    opener=opener or (lambda u:urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=req_timeout()).read())
    last=None
    for attempt in range(1+len(BACKOFF_S)):
        if attempt:sleep(min(BACKOFF_S[attempt-1],max(0,remaining()-2)))
        try:return json.loads(opener(url))
        except urllib.error.HTTPError as e:
            last=e
            if e.code in (429,403):raise   # blocked: no retry
            if e.code<500:raise
        except SourceBlocked:raise
        except (urllib.error.URLError,TimeoutError,ConnectionError) as e:last=e
    raise last
def hist(k):
    raw=fetch_json('https://startamarkets.com/api/v1/egx/history/'+k)
    now=datetime.datetime.now(ZoneInfo('Africa/Cairo'))
    rows=[]
    for r in raw:
        d=r['date']
        if not(d<now.date().isoformat() or (d==now.date().isoformat() and now.time()>=datetime.time(15,0))):continue
        o,h,l,c,v=[float(r[n]) for n in ['open','high','low','close','volume']]
        if not(0<l<=min(o,c)<=max(o,c)<=h) or v<0:continue
        rows.append([d,o,h,l,c,v])
    df=pd.DataFrame(rows,columns=['date','open','high','low','close','volume']);df.index=pd.to_datetime(df.pop('date'));df=df.sort_index()
    return df[df.index>=pd.Timestamp(now.date())-pd.DateOffset(years=3)]
def mkplan(df,votes,P,atr,res,sup):
    # Same rules as mkdata.py (no new logic): entry/stop/target/trail from ATR, EMA20 and 20d range.
    ema20=float(df.close.ewm(span=20,adjust=False).mean().iloc[-1])
    fire=[r for r in RULES if bool(RULES[r](df).iloc[-1])]
    w={'trend':25,'mid':20,'macd':20,'rsi':15,'vol':10}
    strength=int(sum(w[a]*int(b) for a,b in votes.items())+(10 if fire else 0))
    if P>ema20*1.005: mode='pullback';entry=ema20
    else: mode='breakout';entry=res
    stop=entry-2.5*atr;target=entry+3*atr
    hh=float(df.close.tail(22).max());trail=hh-3*atr
    z=df.close*df.volume;tv=float(z.tail(60).median())
    ext=float((P-float(df.close.iloc[-21]))/atr)
    sizepct=round(min(25.0,1.0/abs(stop/entry-1)),1)
    plan=dict(trail=round(trail,4),tv=round(tv/1e6,1),ext=round(ext,1),sizepct=sizepct,mode=mode,entry=round(entry,4),stop=round(stop,4),target=round(target,4),atr=round(atr,4),atrpct=round(atr/P*100,1),
      entry_pct=round((entry/P-1)*100,1),stop_pct=round((stop/entry-1)*100,1),target_pct=round((target/entry-1)*100,1),res=round(res,4),sup=round(sup,4),ema20=round(ema20,4),strength=strength)
    return plan,fire
def session_date(now):
    # Session a TradingView price belongs to, or None when it is not a close: during the session (10:00 to 15:00 on a trading day) the price is intraday.
    # After 15:00 on a trading day it is today's close; before 10:00 or on a day off it is the last trading day's close.
    try:hol=set((json.loads((Path(__file__).resolve().parent/'egx_holidays.json').read_text()) or {}).get('dates',[]))
    except Exception as _e:
        hol=set();print('WARNING: egx_holidays.json unreadable (%s), session_date assumes no holidays'%type(_e).__name__)
    def off(d):return d.weekday() in (4,5) or d.isoformat() in hol
    d=now.date();t=now.time()
    if not off(d) and datetime.time(10,0)<=t<datetime.time(15,0):return None
    if off(d) or t<datetime.time(10,0):
        d-=datetime.timedelta(1)
        while off(d):d-=datetime.timedelta(1)
    return d.isoformat()
def stamp_row(k,row,RS,PAGES,DJL,errors):
    # One date source for the rows this function stamps: the run's session date RS (computed once before the loop, so a run cannot cross 15:00 mid-way).
    # A row is stamped only when its price is that session's close.
    if RS is None or row.get('price') is None:return
    if k in PAGES:
        b=DJL.get(k)
        # full-page rows: the data.json bar must be the RS bar and agree with the TradingView price (within 0.5%); otherwise the row stays undated
        if b and b[0]==RS and abs(b[1]/row['price']-1)<0.005:row['date']=b[0];row['close']=b[1]
    elif not row.get('ok'):
        e=errors.get(k,'')
        # no usable history (short history or a jump): TradingView price only, flagged single-source, no confirmed close. Other errors (429, network) leave the row untouched.
        if e.startswith('ValueError:short history') or e.startswith('ValueError:jump'):row['single_source']=True;row['date']=RS
def close_check_applies(bar_date,now):
    # TradingView's price equals the final close only when the market is closed: same day after 15:00, or the next morning before 10:00.
    d=now.date().isoformat();t=now.time()
    if bar_date==d and t>=datetime.time(15,0):return True
    if t<datetime.time(10,0):
        p=now.date()-datetime.timedelta(1)
        while p.weekday() in (4,5):p-=datetime.timedelta(1)
        return bar_date==p.isoformat()
    return False
def close_mismatch(P,tv_price):
    # After the close TradingView equals the close exactly: compare at the quoted precision (2 decimals, 3 below 1).
    if tv_price is None or tv_price<=0:return False
    d=3 if tv_price<1 else 2
    return round(P,d)!=round(tv_price,d)
Path('idx').mkdir(exist_ok=True)
import shutil
shutil.rmtree(STAGE,ignore_errors=True);STAGE.mkdir(parents=True)
def write_atomic(path,text):
    # temp file in the same folder, then rename: a failed run never leaves a half-written file
    import os
    t=Path(str(path)+'.tmp');t.write_text(text);os.replace(t,path)
summary=[];errors={};warnings={};FETCHED_AT=datetime.datetime.now(ZoneInfo('Africa/Cairo')).isoformat(timespec='seconds')
RUN_NOW=datetime.datetime.fromisoformat(FETCHED_AT);RS=session_date(RUN_NOW)   # one clock reading and one session date for the whole run
# Full-page rows: record how many sessions data.json holds inside the 3-year window the stock page uses.
try:
    _dj=json.loads(Path('data.json').read_text())
    # data.json is built by mkdata.py with the same 3-year window the stock page shows, so its historyCount is the page's session count
    if str(_dj['asof'])[:10]<'2000':raise ValueError('bad asof')
    DJ={c:v['historyCount'] for c,v in _dj['stocks'].items() if v.get('historyCount')}
    # last bar of each full-page stock (date, close): those rows are not built from idx/CODE.json, so they get their date and close here
    DJL={c:(str(v['bars'][-1][0])[:10],float(v['bars'][-1][4])) for c,v in _dj['stocks'].items() if isinstance(v.get('bars'),list) and v['bars']}
except Exception as _e:
    DJL={}
    DJ={};print('WARNING: data.json session counts unavailable, full-page rows get no historyCount:',_e)
# Sanity log (does not fail the job): after the twin drop EGX30 must have 30 codes.
if not _gate and len(e30)!=30:errors['_egx30_count']='expected 30 got %d'%len(e30)
def build(k,row,final=False):
    raw=hist(k);df,q=quality(raw)
    _now=datetime.datetime.now(ZoneInfo('Africa/Cairo'))
    if len(df) and close_check_applies(str(df.index[-1].date()),_now) and close_mismatch(float(df.close.iloc[-1]),row['price']):
        if not final:flagged.append((k,row))  # re-fetched together after one pause, see below
        else:warnings[k]='closeMismatch: Starta %s vs TradingView %s'%(round(float(df.close.iloc[-1]),3),row['price'])
    if len(df)<260:raise ValueError('short history %d'%len(df))
    if q['jumps']:raise ValueError('jump')
    df=ind(df.copy());last=df.iloc[-1];P=float(last.close)
    pc_=df.close.shift();tr=pd.concat([df.high-df.low,(df.high-pc_).abs(),(df.low-pc_).abs()],axis=1).max(axis=1);atr=float(tr.ewm(alpha=1/14,adjust=False).mean().iloc[-1])
    votes=dict(trend=int(last.close>last.sma200),mid=int(last.close>last.sma50),macd=int(last.macd>last.sig),rsi=int(40<=last.rsi<=70),vol=int(last.volume>last.vavg and last.close>df.close.iloc[-2]))
    chg=lambda n:round(float(df.close.iloc[-1]/df.close.iloc[-1-n]-1)*100,1)
    res=float(df.high.tail(20).max());sup=float(df.low.tail(20).min())
    plan,fire=mkplan(df,votes,P,atr,res,sup)
    s=dict(name=row['name'],ok=True,close=round(P,3),date=str(df.index[-1].date()),chg5=chg(5),chg20=chg(20),chg60=chg(60),rsi=round(float(last.rsi),0),votes=votes,volx=round(float(last.volume/last.vavg),2),
      plan=plan,fire=fire,
      bars=[[str(i.date()),round(r.open,4),round(r.high,4),round(r.low,4),round(r.close,4),int(r.volume)] for i,r in df.tail(420).iterrows()],
      hi52=round(float(df.close.tail(250).max()),3),lo52=round(float(df.close.tail(250).min()),3),historyCount=len(df),historyWindowYears=3,fetchedAt=FETCHED_AT,source='https://startamarkets.com/symbol/'+k+'/history',sourceName='Starta Markets',qualityChecked=True,auto=True)
    write_atomic(STAGE/(k+'.json'),json.dumps(s,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    row.update(ok=True,date=s['date'],votes=votes,close=s['close'],chg5=s['chg5'],atr_pct=round(atr/P*100,2))
    if row['price'] is None:row['price']=s['close']

flagged=[];blocked=('gate, no Starta request: '+_gate) if _gate else None;net_streak=0
for k in allc:
    t=ar.get(k) or en.get(k)
    row=dict(code=k,name={'MASR':'مدينة مصر للإسكان والتعمير'}.get(k) or NAME_AR.get(k) or (ar.get(k) or ['',k])[1],price=(ar.get(k) or [0,0,None])[2],chg=(ar.get(k) or [0,0,0,None])[3],vol=(ar.get(k) or [0,0,0,0,None])[4],lists=[x for x,l in (('egx30',e30),('egx70',e70)) if k in l],full=k in FULL_PAGES,ok=False)
    if row['price'] is not None and row['vol'] is not None:row['val']=row['price']*row['vol']
    if k not in PAGES and blocked is None:
        try:
            build(k,row);net_streak=0
        except Exception as e:
            errors[k]=type(e).__name__+':'+str(e)[:60]
            net_streak=net_streak+1 if is_net_error(e) else 0
            if isinstance(e,SourceBlocked) or net_streak>=BREAKER_N or (isinstance(e,urllib.error.HTTPError) and e.code in (429,403)):
                blocked='%s after %s symbols (%s)'%('time cap' if isinstance(e,SourceBlocked) else ('HTTP %s, no retry'%e.code if isinstance(e,urllib.error.HTTPError) and e.code in (429,403) else '%d network failures in a row'%net_streak),len(summary)+1,errors[k]);print('STARTA BLOCKED:',blocked)
    elif k not in PAGES:errors[k]='SourceBlocked:skipped'
    row['historyWindowYears']=3
    if k in PAGES and k in DJ:row['historyCount']=DJ[k]
    stamp_row(k,row,RS,PAGES,DJL,errors)
    summary.append(row);time.sleep(0.15)
def patch_pages():
    # Starta blocked: replace ONLY the 6 full-page rows of the committed idx/index.json, and only rows stamped with a date by stamp_row
    # (data.json bar = the run's session and within 0.5% of the TradingView price; data.json holds Starta bars plus TradingView after the last one).
    # asof, lists and every other row stay as committed. Marked in 'refresh_patch'.
    try:old=json.loads(Path('idx/index.json').read_text())
    except Exception:return
    try:DJS=json.loads(Path('data.json').read_text())['stocks']
    except Exception:DJS={}
    got=[]
    for r in summary:
        if RS is not None and r['code'] in PAGES and r.get('date')==RS and r.get('close') is not None:   # explicit guard: RS is None 10:00-15:00 on a trading day (no final close), so nothing is patched mid-session
            for i,o in enumerate(old.get('rows',[])):
                if o.get('code')==r['code'] and str(r['date'])>=str(o.get('date') or ''):
                    n=dict(o,**{f:r[f] for f in ('price','chg','vol','val','date','close','historyCount') if f in r})   # committed row kept, only these fields replaced
                    ds=DJS.get(r['code']) or {}
                    # fields computed from the bars must never keep the old date's numbers: refresh from data.json (same last bar), None when it has no value
                    if 'votes' in n:n['votes']=ds.get('votes') if ds.get('date')==r['date'] else None
                    if 'chg5' in n:n['chg5']=ds.get('chg5') if ds.get('date')==r['date'] else None
                    if 'atr_pct' in n:n['atr_pct']=(ds.get('plan') or {}).get('atrpct') if ds.get('date')==r['date'] else None
                    old['rows'][i]=n;got.append(r['code'])
    if got:
        # A count and a time tell a reader that some rows were refreshed; a list of codes tells them whose they are.
        old['refresh_patch']=dict(count=len(got),generated_at=FETCHED_AT,reason='starta_blocked',source='TradingView scanner price, bar from data.json (Starta to its last date, TradingView after)',scope='rows with a full page refreshed; asof and all other rows unchanged')
        write_atomic(Path('idx/index.json'),json.dumps(old,ensure_ascii=False,separators=(',',':'),allow_nan=False))
        print('full-page rows patched:',got)
def finish_blocked():
    # Starta did not answer: idx/ is untouched (the fresh per-stock files only exist in the stage folder, which is deleted here), write only the status file.
    shutil.rmtree(STAGE,ignore_errors=True)
    # The app reads idx/source_status.json and shows the index part dated with last_ok.
    prev=None
    try:prev=json.loads(Path('idx/index.json').read_text()).get('asof')
    except Exception:pass
    prevst=None
    try:prevst=json.loads(Path('idx/source_status.json').read_text())
    except Exception:pass
    last_ok=(prevst or {}).get('last_ok') if (prevst or {}).get('status')=='blocked' else prev
    if not _gate:write_atomic(Path('idx/source_status.json'),json.dumps(dict(source='Starta Markets',status='blocked',checked_at=FETCHED_AT,last_ok=last_ok,reason=blocked,seconds=round(time.monotonic()-T0)),ensure_ascii=False))
    patch_pages()
    print('index refresh skipped, source blocked; last good data:',last_ok);sys.exit(3)
if blocked or (flagged and remaining()<45):
    if not blocked:blocked='time cap before the close re-check'
    finish_blocked()
if flagged:
    # Starta may still be finalising these closes: ONE pause of 30 s, then re-fetch the flagged symbols together (at most 10).
    time.sleep(30)
    for k,row in flagged[:10]:
        try:
            build(k,row,final=True)
            row.pop('single_source',None);errors.pop(k,None)   # the re-fetch worked: drop the flag and the error from the first pass
        except Exception as e:errors[k]=type(e).__name__+':'+str(e)[:60]
    for k,row in flagged[10:]:warnings[k]='closeMismatch (not re-fetched: more than 10 flagged); TradingView %s'%row['price']
for _f in sorted(STAGE.glob('*.json')):os.replace(_f,Path('idx')/_f.name)   # full run without a block: all stock files move together, then the status and the index file
shutil.rmtree(STAGE,ignore_errors=True)
write_atomic(Path('idx/source_status.json'),json.dumps(dict(source='Starta Markets',status='ok',checked_at=FETCHED_AT,last_ok=RUN_NOW.isoformat(),seconds=round(time.monotonic()-T0)),ensure_ascii=False))
write_atomic(Path('idx/index.json'),json.dumps(dict(asof=RUN_NOW.isoformat(),egx30=e30,egx70=e70,listsEffective='2026-09-01',listsNextReview='2027-03-01',listsVerified='2026-11-28',listsSource='بيان البورصة المصرية للمراجعة الدورية سبتمبر 2026 كما نشرته masrtimes.com/739069 وmubasher.info/news/4659538، ومقارنة مع TradingView. موقع البورصة نفسه مش بيفتح للقراءة الآلية، فالتحقق من البيان المنشور.',rows=summary,errors=errors,warnings=warnings,note70=json.loads(Path('index70.json').read_text())['source']),ensure_ascii=False,separators=(',',':'),allow_nan=False))
real={c:e for c,e in errors.items() if not c.startswith('_')}
print(len(summary),'rows',len(real),'errors',real)
if '_egx30_count' in errors:print('NOTE egx30 count:',errors['_egx30_count'])

if real:print('FAILED symbols (kept their old idx file): '+', '.join(sorted(real)))
if warnings:print('closeMismatch warnings: '+json.dumps(warnings,ensure_ascii=False))
