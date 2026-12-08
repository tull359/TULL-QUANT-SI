# brain.py - Tull SI V16.2 - SIDE FILTER FIX - SELL ABOVE PRICE, BUY BELOW PRICE
import requests
from datetime import datetime, timezone
from contextlib import suppress
try:
    from trigger_tables import PAIRS
except:
    PAIRS=["XAUUSD","BTCUSD"]
CONFIG={"XAUUSD":{"sl":4.0,"tp":8.0,"tol":6.0},"BTCUSD":{"sl":80.0,"tp":160.0,"tol":150.0}}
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
    if pair=="XAUUSD":
        with suppress(Exception):
            r=requests.get("https://api.gold-api.com/price/XAU",timeout=6); p=float(r.json().get("price",0))
            if 1000<p<10000: return p,"Gold-API"
        c=fetch_candles(pair,"5m")
        if c: return c[-1]["close"],"Binance PAXG"
    else:
        with suppress(Exception):
            r=requests.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT",timeout=6); p=float(r.json().get("price",0))
            if p>1000: return p,"Binance BTCUSDT"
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
def mitigated(c,level,d,after=0):
    for x in c[after+1:-1]:
        if d==1 and x["close"]<level: return True
        if d==-1 and x["close"]>level: return True
    return False
def bias_of(candles):
    closes=[c["close"] for c in candles]; e50,e200=_ema(closes,50),_ema(closes,200)
    hi,lo=swings(candles); struct=0
    if len(hi)>=2 and len(lo)>=2:
        if hi[-1][1]>hi[-2][1] and lo[-1][1]>lo[-2][1]: struct=1
        if hi[-1][1]<hi[-2][1] and lo[-1][1]<lo[-2][1]: struct=-1
    return struct or (1 if e50 and e200 and e50>e200 else -1)
def key_levels(candles,tf,d):
    out=[]; hi,lo=swings(candles)
    if d==1:
        for idx,lv in lo[-8:]:
            if not mitigated(candles,lv,1,idx): out.append({"price":lv,"type":f"{tf} Classic V UNMITIGATED","idx":idx})
        for idx,lv in hi[-8:]:
            if any(c["close"]>lv for c in candles[idx+2:]) and not mitigated(candles,lv,1,idx):
                out.append({"price":lv,"type":f"{tf} RBS UNMITIGATED","idx":idx})
        if len(lo)>=2 and len(hi)>=1 and lo[-1][1]<lo[-2][1] and candles[-1]["close"]>hi[-1][1]:
            out.append({"price":lo[-2][1],"type":f"{tf} QML UNMITIGATED","idx":lo[-1][0]})
    else:
        for idx,lv in hi[-8:]:
            if not mitigated(candles,lv,-1,idx): out.append({"price":lv,"type":f"{tf} Classic A UNMITIGATED","idx":idx})
        for idx,lv in lo[-8:]:
            if any(c["close"]<lv for c in candles[idx+2:]) and not mitigated(candles,lv,-1,idx):
                out.append({"price":lv,"type":f"{tf} SBR UNMITIGATED","idx":idx})
        if len(hi)>=2 and len(lo)>=1 and hi[-1][1]>hi[-2][1] and candles[-1]["close"]<lo[-1][1]:
            out.append({"price":hi[-2][1],"type":f"{tf} QML UNMITIGATED","idx":hi[-1][0]})
    if len(candles)>20:
        big=max(candles[-20:-1],key=lambda c:abs(c["close"]-c["open"])); idx=candles.index(big)
        lv=min(big["open"],big["close"]) if d==1 else max(big["open"],big["close"])
        if not mitigated(candles,lv,d,idx): out.append({"price":lv,"type":f"{tf} OCL UNMITIGATED","idx":idx})
    for i in range(max(1,len(candles)-30),len(candles)-1):
        p,c=candles[i-1],candles[i]
        if d==1 and p["close"]<p["open"] and c["close"]>c["open"] and c["close"]>=p["open"]:
            if not mitigated(candles,p["low"],1,i): out.append({"price":p["low"],"type":f"{tf} {'Strong OB Sweep' if c['low']<p['low'] else 'Engulfing OB'} UNMITIGATED","idx":i})
        if d==-1 and p["close"]>p["open"] and c["close"]<c["open"] and c["close"]<=p["open"]:
            if not mitigated(candles,p["high"],-1,i): out.append({"price":p["high"],"type":f"{tf} {'Strong OB Sweep' if c['high']>p['high'] else 'Engulfing OB'} UNMITIGATED","idx":i})
    return out
def valid_side(level,price,d,tol):
    # BUY zone below/at price, SELL zone above/at price. Small tol for at-zone.
    return level<=price+tol*0.3 if d==1 else level>=price-tol*0.3
def fib_confluence(candles,level,d,tol):
    hi,lo=swings(candles)
    if not hi or not lo: return False,"No Fib"
    sh,sl=max(x[1] for x in hi[-5:]),min(x[1] for x in lo[-5:]); rng=sh-sl
    for f in (0.618,0.786,0.822):
        fib=sh-rng*f if d==1 else sl+rng*f
        if abs(level-fib)<=tol: return True,f"Fib {f} {fib:.2f}"
    return False,"No Fib"
def trendline_confluence(candles,level,d,tol):
    hi,lo=swings(candles); pts=lo[-3:] if d==1 else hi[-3:]
    if len(pts)<2: return False,"No Trendline"
    (x1,y1),(x2,y2)=pts[0],pts[-1]
    if x2==x1: return False,"No Trendline"
    proj=y2+(y2-y1)/(x2-x1)*(len(candles)-x2)
    return abs(level-proj)<=tol,f"Trendline {proj:.2f} taps {len(pts)}"
def refine(pair,d,htf_level,price):
    tol=CONFIG[pair]["tol"]; cand=[]
    for tf,label in (("15m","M15"),("5m","M5")):
        cand+=key_levels(fetch_candles(pair,tf),label,d)
    # Only refined inside HTF zone AND correct side of price
    cand=[x for x in cand if abs(x["price"]-htf_level)<=tol and valid_side(x["price"],price,d,tol)]
    if cand: return sorted(cand,key=lambda x:abs(x["price"]-htf_level))[0]
    # No valid refinement: use HTF level itself if correct side, else invalid
    if valid_side(htf_level,price,d,tol):
        return {"price":htf_level,"type":"HTF level (no valid M15/M5 refinement inside zone)"}
    return None
def confirmation(pair,d):
    c=fetch_candles(pair,"5m")
    if len(c)<5: return False,"No M5"
    hi,lo=swings(c); last=c[-1]; rng=last["high"]-last["low"] or 1
    lw=min(last["open"],last["close"])-last["low"]; uw=last["high"]-max(last["open"],last["close"])
    if d==1:
        if hi and last["close"]>hi[-1][1]: return True,"M5 BOS Bullish"
        if lw>rng*0.6: return True,"Rejection Wick M5"
        if c[-2]["close"]<c[-2]["open"] and last["close"]>last["open"] and last["close"]>=c[-2]["open"]: return True,"Engulfing OB M5"
    else:
        if lo and last["close"]<lo[-1][1]: return True,"M5 BOS Bearish"
        if uw>rng*0.6: return True,"Rejection Wick M5"
        if c[-2]["close"]>c[-2]["open"] and last["close"]<last["open"] and last["close"]<=c[-2]["open"]: return True,"Engulfing OB M5"
    return False,"No BOS/Rejection/Engulfing M5"
def next_liquidity(pair,d,entry):
    hi,lo=swings(fetch_candles(pair,"1h"))
    if d==1:
        a=sorted([x[1] for x in hi if x[1]>entry]); return a[0] if a else entry+CONFIG[pair]["tp"]
    b=sorted([x[1] for x in lo if x[1]<entry],reverse=True); return b[0] if b else entry-CONFIG[pair]["tp"]
def build_signal(pair,price,name,bias_tf,d,htf):
    cfg=CONFIG[pair]; tol=cfg["tol"]; side="BUY" if d==1 else "SELL"
    wait={"signal":f"WAIT - {name} {side}","conf":0,"entry":round(price,2),"sl":None,"tp1":None,"tp2":None,"step":"CHILL - NO SETUP","fresh":"WAITING FRESH","reason":""}
    levels=[x for x in key_levels(htf,bias_tf,d) if valid_side(x["price"],price,d,tol)]
    if not levels:
        wait["reason"]=f"{name} {bias_tf} {side} | No unmitigated HTF level {'below' if d==1 else 'above'} price {price:.2f}. DO NOT ENTER NOW"; return wait
    levels=sorted(levels,key=lambda x:abs(x["price"]-price))
    chosen=None
    for htf_lv in levels:
        refined=refine(pair,d,htf_lv["price"],price)
        if refined: chosen=(htf_lv,refined); break
    if not chosen:
        wait["reason"]=f"{name} {side} | HTF levels wrong side of price {price:.2f}, invalid. DO NOT ENTER NOW"; return wait
    htf_lv,refined=chosen
    entry=round(refined["price"],2); dist=abs(price-entry); near=dist<=tol
    fib_ok,fib_txt=fib_confluence(htf,entry,d,tol); tl_ok,tl_txt=trendline_confluence(htf,entry,d,tol)
    confluence=fib_ok or tl_ok or any(k in refined["type"] for k in ("SBR","RBS","QML","OCL","OB","HTF"))
    conf_ok,conf_txt=confirmation(pair,d)
    sl=round(entry-cfg["sl"],2) if d==1 else round(entry+cfg["sl"],2); risk=abs(entry-sl)
    liq=next_liquidity(pair,d,entry)
    tp1=round(liq,2) if abs(liq-entry)>=risk*2 else round(entry+risk*2,2) if d==1 else round(entry-risk*2,2)
    tp2=round(entry+risk*3,2) if d==1 else round(entry-risk*3,2)
    direction_to_zone="price must pull DOWN to zone" if d==1 else "price must rally UP to zone"
    reason=f"{name} {bias_tf} {side} | Price {price:.2f} | HTF {htf_lv['type']} {htf_lv['price']:.2f} -> REFINED {refined['type']} {entry:.2f} dist {dist:.2f}, {direction_to_zone} | Confluence {confluence} ({fib_txt}; {tl_txt}) | {conf_txt} | TP liquidity {liq:.2f}"
    if near and confluence and conf_ok:
        return {"signal":f"{name} {side}","conf":85,"entry":entry,"sl":sl,"tp1":tp1,"tp2":tp2,"reason":reason,"step":f"ENTER {name} {side} NOW at {entry:.2f} {refined['type']}","fresh":"FRESH SIGNAL"}
    wait.update({"entry":entry,"sl":sl,"tp1":tp1,"tp2":tp2,"conf":55 if near else 40,
    "reason":reason+" | DO NOT ENTER NOW: "+(f"{direction_to_zone} {entry:.2f} first" if not near else "at zone, wait BOS/rejection/engulfing"),
    "step":f"WAIT - {direction_to_zone.upper()} {entry:.2f}" if not near else f"AT REFINED ZONE {entry:.2f} - WAIT CONFIRMATION"})
    return wait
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
    reason=f"Storyline {storyline} Daily/H4 {'BUY' if nostalgia_dir==1 else 'SELL'} H1 {bias} Price {price:.2f} | NOSTALGIA {nostalgia['reason']} | MAJOR {major['reason']}"
    zones=[{"dir":h1_dir,"label":f"NEXT {'BUY' if h1_dir==1 else 'SELL'} ZONE UNMITIGATED","type":major["signal"],"price":major["entry"],"top":major["entry"],"bottom":major["entry"],"distance":round(abs(price-major["entry"]),2),"reason":major["reason"],"mitigated":False},
           {"dir":-h1_dir,"label":f"NEXT {'BUY' if -h1_dir==1 else 'SELL'} ZONE UNMITIGATED","type":counter["signal"],"price":counter["entry"],"top":counter["entry"],"bottom":counter["entry"],"distance":round(abs(price-counter["entry"]),2),"reason":counter["reason"],"mitigated":False}]
    result={"pair":pair,"price":round(price,2),"price_source":src,"bias":bias,"signal":major["signal"],"trigger":reason,"reason":reason,
    "reason_short":f"{bias} Storyline {storyline}","reason_parts":[f"Storyline {storyline}",nostalgia["reason"],major["reason"]],
    "conf":major["conf"],"step":major["step"],"alchemist":reason,"alchemist_conf":5,"news":"No News","news_active":False,"news_bias":"No News",
    "min_entry":major["entry"],"max_entry":major["entry"],"entry_level":major["entry"],"sl":major["sl"],"tp1":major["tp1"],"tp2":major["tp2"],"tp3":major["tp2"],
    "entry_type":"Refined Unmitigated","next_zones":zones,"major":major,"counter":counter,"counter_signal":counter["signal"],
    "counter_entry":counter["entry"],"counter_sl":counter["sl"],"counter_tp1":counter["tp1"],"counter_tp2":counter["tp2"],
    "nostalgia":nostalgia,"active_mode":"NOSTALGIA - REFINED UNMITIGATED","is_locked":False,"entry_status":"WAITING FOR ENTRY",
    "entry_was_text":f"Entry {major['entry']:.2f} Price {price:.2f}"}
    CACHE[key]=result; return result
def backtest_best(pair="XAUUSD",lookback=100):
    candles=fetch_candles(pair,"1h")
    if len(candles)<100: return {"pair":pair,"total_trades":0,"wins":0,"losses":0,"win_rate":0,"note":"Not enough candles","trades":[]}
    cfg=CONFIG[pair]; trades=[]
    for i in range(60,len(candles)-6):
        sub=candles[:i+1]; d=bias_of(sub); price=candles[i]["close"]
        levels=[x for x in key_levels(sub,"H1",d) if valid_side(x["price"],price,d,cfg["tol"])]
        if not levels: continue
        entry=sorted(levels,key=lambda x:abs(x["price"]-price))[0]["price"]
        if abs(price-entry)>cfg["tol"]: continue
        sl=entry-cfg["sl"] if d==1 else entry+cfg["sl"]; tp=entry+cfg["tp"] if d==1 else entry-cfg["tp"]; res="BE"
        for c in candles[i+1:i+7]:
            if d==1:
                if c["low"]<=sl: res="LOSS"; break
                if c["high"]>=tp: res="WIN"; break
            else:
                if c["high"]>=sl: res="LOSS"; break
                if c["low"]<=tp: res="WIN"; break
        trades.append({"entry":round(entry,2),"dir":"BUY" if d==1 else "SELL","result":res,"time":str(candles[i]["time"]),"zone":"Refined Unmitigated"})
    wins=sum(1 for t in trades if t["result"]=="WIN"); losses=sum(1 for t in trades if t["result"]=="LOSS"); tot=len(trades)
    return {"pair":pair,"total_trades":tot,"wins":wins,"losses":losses,"win_rate":round(wins/tot*100,1) if tot else 0,"trades":trades[-10:],"note":"Backtest approx H1, live refines M15/M5"}
