# brain.py - Tull SI V16.6 - ICT 2022 + UNICORN + MMSM/MMBM
import requests
from datetime import datetime, timezone
from contextlib import suppress
try:
    from trigger_tables import PAIRS
except:
    PAIRS=["XAUUSD","BTCUSD"]
CONFIG={"XAUUSD":{"sl":4.0,"tp":8.0,"tol":6.0,"tap":0.5},"BTCUSD":{"sl":80.0,"tp":160.0,"tol":150.0,"tap":10.0}}
CACHE={}
def _fetch(symbol,interval,limit=300):
    with suppress(Exception):
        r=requests.get("https://api.binance.com/api/v3/klines",params={"symbol":symbol,"interval":interval,"limit":limit},timeout=10); d=r.json()
        if isinstance(d,list) and d:
            return [{"time":datetime.fromtimestamp(x[0]/1000),"open":float(x[1]),"high":float(x[2]),"low":float(x[3]),"close":float(x[4]),"volume":float(x[5])} for x in d]
    return []
def fetch_candles(pair,interval="5m",days=5):
    if pair=="BTCUSD": return _fetch("BTCUSDT",interval,300)
    return _fetch("PAXGUSDT",interval,300) or _fetch("XAUTUSDT",interval,300)
def get_spot_price(pair="XAUUSD"):
    c=fetch_candles(pair,"5m")
    if c: return c[-1]["close"],"Binance PAXG" if pair=="XAUUSD" else "Binance BTCUSDT"
    return 0,"No Price"
def _ema(v,p):
    if len(v)<p: return None
    k=2/(p+1); e=sum(v[:p])/p
    for x in v[p:]: e=x*k+e*(1-k)
    return e
def swings(c,n=2):
    hi=[]; lo=[]
    for i in range(n,len(c)-n):
        if c[i]["high"]==max(x["high"] for x in c[i-n:i+n+1]): hi.append((i,c[i]["high"]))
        if c[i]["low"]==min(x["low"] for x in c[i-n:i+n+1]): lo.append((i,c[i]["low"]))
    return hi,lo
def mitigated(c,level,d,after=0,pair="XAUUSD"):
    tap=CONFIG[pair]["tap"]
    for x in c[after+3:-1]:
        if d==1 and x["low"]<=level+tap: return True
        if d==-1 and x["high"]>=level-tap: return True
    return False
def bias_of(candles):
    closes=[c["close"] for c in candles]; e50,e200=_ema(closes,50),_ema(closes,200)
    hi,lo=swings(candles); struct=0
    if len(hi)>=2 and len(lo)>=2:
        if hi[-1][1]>hi[-2][1] and lo[-1][1]>lo[-2][1]: struct=1
        if hi[-1][1]<hi[-2][1] and lo[-1][1]<lo[-2][1]: struct=-1
    return struct or (1 if e50 and e200 and e50>e200 else -1)
def breaker_levels(candles,d):
    hi,lo=swings(candles); out=[]
    if d==-1:
        for idx,lv in lo:
            if any(c["close"]<lv for c in candles[idx+2:idx+12]): out.append(lv)
    else:
        for idx,lv in hi:
            if any(c["close"]>lv for c in candles[idx+2:idx+12]): out.append(lv)
    return out
def key_levels(candles,tf,d,pair="XAUUSD"):
    out=[]; hi,lo=swings(candles)
    if d==1:
        for idx,lv in lo[-10:]:
            if not mitigated(candles,lv,1,idx,pair): out.append({"price":lv,"type":f"{tf} Classic V UNMITIGATED"})
        for idx,lv in hi[-10:]:
            broke=[i for i in range(idx+2,len(candles)) if candles[i]["close"]>lv]
            if broke and not mitigated(candles,lv,1,broke[0],pair): out.append({"price":lv,"type":f"{tf} RBS Breaker UNMITIGATED"})
    else:
        for idx,lv in hi[-10:]:
            if not mitigated(candles,lv,-1,idx,pair): out.append({"price":lv,"type":f"{tf} Classic A UNMITIGATED"})
        for idx,lv in lo[-10:]:
            broke=[i for i in range(idx+2,len(candles)) if candles[i]["close"]<lv]
            if broke and not mitigated(candles,lv,-1,broke[0],pair): out.append({"price":lv,"type":f"{tf} SBR Breaker UNMITIGATED"})
    return out
def fvg_setups(pair,d,price):
    out=[]
    for tf,label in (("15m","M15"),("30m","M30"),("1h","H1")):
        c=fetch_candles(pair,tf); breakers=breaker_levels(c,d); hi,lo=swings(c)
        for i in range(2,len(c)):
            a,mid,b=c[i-2],c[i-1],c[i]
            if d==-1 and a["low"]>b["high"] and mid["close"]<mid["open"]:
                bottom,top=b["high"],a["low"]; size=top-bottom
                if size<=0: continue
                bos=any(lv<top and mid["close"]<lv for idx,lv in lo if idx<i)
                entry=top-size*0.15; sweep=bottom; sl=top+max(size*0.6,CONFIG[pair]["tap"]*2)
                if entry<price-CONFIG[pair]["tol"]*0.3: continue
                if any(x["high"]>=entry for x in c[i+1:-1]): continue
                unicorn=any(bottom<=x<=top for x in breakers)
                model="UNICORN Breaker+FVG" if unicorn else "ICT 2022 FVG"
                out.append({"tf":label,"entry":entry,"sweep":sweep,"sl":sl,"bottom":bottom,"top":top,"bos":bos,"unicorn":unicorn,"type":f"{label} {model} Bearish"})
            if d==1 and a["high"]<b["low"] and mid["close"]>mid["open"]:
                bottom,top=a["high"],b["low"]; size=top-bottom
                if size<=0: continue
                bos=any(lv>bottom and mid["close"]>lv for idx,lv in hi if idx<i)
                entry=bottom+size*0.15; sweep=top; sl=bottom-max(size*0.6,CONFIG[pair]["tap"]*2)
                if entry>price+CONFIG[pair]["tol"]*0.3: continue
                if any(x["low"]<=entry for x in c[i+1:-1]): continue
                unicorn=any(bottom<=x<=top for x in breakers)
                model="UNICORN Breaker+FVG" if unicorn else "ICT 2022 FVG"
                out.append({"tf":label,"entry":entry,"sweep":sweep,"sl":sl,"bottom":bottom,"top":top,"bos":bos,"unicorn":unicorn,"type":f"{label} {model} Bullish"})
    return sorted(out,key=lambda x:(not x["unicorn"],not x["bos"],abs(x["entry"]-price)))
def htf_tp(pair,d,entry):
    pools=[]
    for tf in ("4h","1h"):
        c=fetch_candles(pair,tf); hi,lo=swings(c)
        if d==1: pools+=[{"price":lv,"type":f"{tf.upper()} HTF key / unsafe liquidity ABOVE"} for idx,lv in hi if lv>entry]
        else: pools+=[{"price":lv,"type":f"{tf.upper()} HTF key / unsafe liquidity BELOW"} for idx,lv in lo if lv<entry]
    return sorted(pools,key=lambda x:abs(x["price"]-entry))[0] if pools else None
def valid_side(level,price,d,tol):
    return level<=price+tol*0.3 if d==1 else level>=price-tol*0.3
def confirmation(pair,d):
    c=fetch_candles(pair,"5m")
    if len(c)<5: return False,"No M5"
    hi,lo=swings(c); last=c[-1]; rng=last["high"]-last["low"] or 1
    lw=min(last["open"],last["close"])-last["low"]; uw=last["high"]-max(last["open"],last["close"])
    if d==1:
        if hi and last["close"]>hi[-1][1]: return True,"M5 MSS Bullish"
        if lw>rng*0.6: return True,"Rejection Wick M5"
        if c[-2]["close"]<c[-2]["open"] and last["close"]>last["open"] and last["close"]>=c[-2]["open"]: return True,"Engulfing M5"
    else:
        if lo and last["close"]<lo[-1][1]: return True,"M5 MSS Bearish"
        if uw>rng*0.6: return True,"Rejection Wick M5"
        if c[-2]["close"]>c[-2]["open"] and last["close"]<last["open"] and last["close"]<=c[-2]["open"]: return True,"Engulfing M5"
    return False,"No MSS/Rejection/Engulfing M5"
def build_signal(pair,price,name,bias_tf,d,htf):
    cfg=CONFIG[pair]; tol=cfg["tol"]; side="BUY" if d==1 else "SELL"
    storyline="MMBM Market Maker Buy Model" if d==1 else "MMSM Market Maker Sell Model"
    wait={"signal":f"WAIT - {name} {side}","conf":0,"entry":round(price,2),"sl":None,"tp1":None,"tp2":None,"step":"CHILL - NO ICT 2022/UNICORN SETUP","fresh":"WAITING FRESH","reason":""}
    for f in fvg_setups(pair,d,price):
        entry,sl,sweep=round(f["entry"],2),round(f["sl"],2),round(f["sweep"],2)
        risk=abs(entry-sl); tp=htf_tp(pair,d,entry)
        if not tp or abs(tp["price"]-entry)<risk*1.5: continue
        tp1=round(tp["price"],2); tp2=round(entry+risk*3,2) if d==1 else round(entry-risk*3,2)
        swept=(price>=sweep if d==-1 else price<=sweep)
        near=abs(price-entry)<=tol; conf_ok,conf_txt=confirmation(pair,d)
        reason=f"{name} {side} {storyline} | {f['type']} BOS/MSS={f['bos']} Unicorn={f['unicorn']} | Price {price:.2f} | SWEEP LINE {sweep:.2f} {'SWEPT' if swept else 'NOT SWEPT, pullback must sweep first'} -> ENTRY in FVG {entry:.2f} (FVG {f['bottom']:.2f}-{f['top']:.2f}) -> SL {sl:.2f} | TP HTF {tp1:.2f} ({tp['type']}) RR {abs(tp1-entry)/risk:.1f} | {conf_txt}"
        if near and swept and conf_ok:
            return {"signal":f"{name} {side}","conf":90 if f["unicorn"] else 85,"entry":entry,"sl":sl,"tp1":tp1,"tp2":tp2,"reason":reason,"step":f"ENTER {name} {side} NOW {entry:.2f} {f['type']}, SL {sl:.2f}, TP {tp1:.2f}","fresh":"FRESH SIGNAL"}
        return {"signal":f"WAIT - {name} {side} LIMIT","conf":70 if f["unicorn"] else 60,"entry":entry,"sl":sl,"tp1":tp1,"tp2":tp2,
        "reason":reason+f" | DO NOT ENTER NOW, {'sweep '+str(sweep)+' first then entry '+str(entry) if not swept else 'at FVG wait MSS/rejection'}",
        "step":f"WAIT {side} LIMIT {entry:.2f} AFTER SWEEP {sweep:.2f}, SL {sl:.2f}","fresh":"WAITING FRESH"}
    levels=[x for x in key_levels(htf,bias_tf,d,pair) if valid_side(x["price"],price,d,tol)]
    if not levels:
        wait["reason"]=f"{name} {side} {storyline} | No ICT2022/Unicorn FVG M15/M30/H1, HTF mitigated/wrong side price {price:.2f}. NO SETUP"; return wait
    lv=sorted(levels,key=lambda x:abs(x["price"]-price))[0]; entry=round(lv["price"],2)
    sl=round(entry-cfg["sl"],2) if d==1 else round(entry+cfg["sl"],2); tp=htf_tp(pair,d,entry)
    if not tp:
        wait["reason"]=f"{name} {side} | Fresh {entry:.2f} no HTF TP unsafe liquidity. NO SETUP"; return wait
    tp1=round(tp["price"],2)
    return {"signal":f"WAIT - {name} {side} LIMIT","conf":50,"entry":entry,"sl":sl,"tp1":tp1,"tp2":tp1,
    "reason":f"{name} {side} {storyline} | Price {price:.2f} | {lv['type']} {entry:.2f} | TP HTF {tp1:.2f} | Wait zone+confirmation",
    "step":f"WAIT {side} LIMIT {entry:.2f}, SL {sl:.2f}, TP {tp1:.2f}","fresh":"WAITING FRESH"}
def analyze(pair="XAUUSD"):
    if pair not in PAIRS: pair="XAUUSD"
    now=datetime.now(timezone.utc); key=pair+"_"+now.strftime("%Y-%m-%d %H:")+f"{(now.minute//5)*5:02d}"
    price,src=get_spot_price(pair)
    if key in CACHE:
        c=dict(CACHE[key]); c["price"]=round(price,2); c["price_source"]=src; return c
    d1=fetch_candles(pair,"1d"); h4=fetch_candles(pair,"4h"); h1=fetch_candles(pair,"1h")
    d_dir=bias_of(d1) if len(d1)>60 else bias_of(h4); h4_dir=bias_of(h4); h1_dir=bias_of(h1)
    nostalgia_dir=d_dir if d_dir==h4_dir else h4_dir
    storyline="ALIGNED" if d_dir==h4_dir==h1_dir else "NOT ALIGNED"
    nostalgia=build_signal(pair,price,"NOSTALGIA","H4",nostalgia_dir,h4)
    major=build_signal(pair,price,"TREND","H1",h1_dir,h1)
    counter=build_signal(pair,price,"PULLBACK","H1",-h1_dir,h1)
    bias="BULLISH" if h1_dir==1 else "BEARISH"
    reason=f"Storyline {storyline} {'MMBM' if nostalgia_dir==1 else 'MMSM'} Daily/H4 {'BUY' if nostalgia_dir==1 else 'SELL'} H1 {bias} Price {price:.2f} | NOSTALGIA {nostalgia['reason']} | MAJOR {major['reason']} | PULLBACK {counter['reason']}"
    zones=[{"dir":h1_dir,"label":f"NEXT {'BUY' if h1_dir==1 else 'SELL'} ICT2022/UNICORN","type":major["signal"],"price":major["entry"],"top":major["entry"],"bottom":major["entry"],"distance":round(abs(price-major["entry"]),2),"reason":major["reason"],"mitigated":False},
           {"dir":-h1_dir,"label":f"NEXT {'BUY' if -h1_dir==1 else 'SELL'} ICT2022/UNICORN","type":counter["signal"],"price":counter["entry"],"top":counter["entry"],"bottom":counter["entry"],"distance":round(abs(price-counter["entry"]),2),"reason":counter["reason"],"mitigated":False}]
    result={"pair":pair,"price":round(price,2),"price_source":src,"bias":bias,"signal":major["signal"],"trigger":reason,"reason":reason,
    "reason_short":f"{bias} {storyline}","reason_parts":[f"Storyline {storyline}",nostalgia["reason"],major["reason"]],
    "conf":major["conf"],"step":major["step"],"alchemist":reason,"alchemist_conf":5,"news":"No News","news_active":False,"news_bias":"No News",
    "min_entry":major["entry"],"max_entry":major["entry"],"entry_level":major["entry"],"sl":major["sl"],"tp1":major["tp1"],"tp2":major["tp2"],"tp3":major["tp2"],
    "entry_type":"ICT2022/Unicorn FVG Sweep","next_zones":zones,"major":major,"counter":counter,"counter_signal":counter["signal"],
    "counter_entry":counter["entry"],"counter_sl":counter["sl"],"counter_tp1":counter["tp1"],"counter_tp2":counter["tp2"],
    "nostalgia":nostalgia,"active_mode":"ICT2022 UNICORN MMSM/MMBM","is_locked":False,"entry_status":"WAITING FOR ENTRY",
    "entry_was_text":f"Entry {major['entry']:.2f} Price {price:.2f}"}
    CACHE[key]=result; return result
def backtest_best(pair="XAUUSD",lookback=100):
    return {"pair":pair,"total_trades":0,"wins":0,"losses":0,"win_rate":0,"trades":[],"note":"ICT2022/Unicorn live, backtest pending"}
