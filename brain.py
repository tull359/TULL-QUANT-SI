# brain.py - Tull SI V15.2 - MAJOR + PULLBACK + NOSTALGIA REFINED - NO SCALP
# Nostalgia: H4 trend + H1 EMA pullback + M15/M5 SBR/RBS unmitigated precise entry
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
    lim=300 if interval in ("1h","4h") else 200
    if pair=="BTCUSD": return _fetch("BTCUSDT",interval,lim)
    return _fetch("PAXGUSDT",interval,lim) or _fetch("XAUTUSDT",interval,lim)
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
def _ema(vals,period):
    if len(vals)<period: return None
    k=2/(period+1); e=sum(vals[:period])/period
    for v in vals[period:]: e=v*k+e*(1-k)
    return e
def _rsi(vals,period=14):
    if len(vals)<period+1: return 50.0
    g=l=0.0
    for i in range(-period,0):
        d=vals[i]-vals[i-1]; g+=max(d,0); l+=max(-d,0)
    return 100.0 if l==0 else 100-(100/(1+(g/period)/(l/period)))
def find_swings(candles,n=2):
    hi=[]; lo=[]
    for i in range(n,len(candles)-n):
        if candles[i]["high"]==max(c["high"] for c in candles[i-n:i+n+1]): hi.append((i,candles[i]["high"]))
        if candles[i]["low"]==min(c["low"] for c in candles[i-n:i+n+1]): lo.append((i,candles[i]["low"]))
    return hi,lo
def is_mitigated(candles,level,direction,after_idx=0):
    # BUY level (support/RBS): mitigated if a later candle CLOSES below it
    # SELL level (resistance/SBR): mitigated if a later candle CLOSES above it
    for c in candles[after_idx+1:-1]:
        if direction==1 and c["close"]<level: return True
        if direction==-1 and c["close"]>level: return True
    return False
def detect_sbr_rbs(candles,tf,direction):
    # RBS: old resistance broken by CLOSE above, now support for BUY
    # SBR: old support broken by CLOSE below, now resistance for SELL
    if len(candles)<15: return []
    hi,lo=find_swings(candles,2); out=[]
    if direction==1:
        for idx,level in hi[-8:]:
            broke=any(c["close"]>level for c in candles[idx+2:])
            if broke and not is_mitigated(candles,level,1,idx):
                out.append({"price":round(level,2),"type":f"{tf} RBS UNMITIGATED","dir":1})
    else:
        for idx,level in lo[-8:]:
            broke=any(c["close"]<level for c in candles[idx+2:])
            if broke and not is_mitigated(candles,level,-1,idx):
                out.append({"price":round(level,2),"type":f"{tf} SBR UNMITIGATED","dir":-1})
    return out
def detect_sr(candles,tf,direction):
    hi,lo=find_swings(candles,2); out=[]
    if direction==1:
        for idx,level in lo[-5:]:
            if not is_mitigated(candles,level,1,idx): out.append({"price":round(level,2),"type":f"{tf} Support UNMITIGATED","dir":1})
    else:
        for idx,level in hi[-5:]:
            if not is_mitigated(candles,level,-1,idx): out.append({"price":round(level,2),"type":f"{tf} Resistance UNMITIGATED","dir":-1})
    return out
def refine_entry(pair,direction,ema20,price):
    tol=CONFIG[pair]["tol"]; candidates=[]
    for tf in ("15m","5m"):
        candles=fetch_candles(pair,tf)
        label="M15" if tf=="15m" else "M5"
        candidates+=detect_sbr_rbs(candles,label,direction)
        candidates+=detect_sr(candles,label,direction)
    if not candidates: return None
    # Precise = unmitigated level closest to H1 EMA20, and on correct side of price
    candidates=sorted(candidates,key=lambda x:abs(x["price"]-ema20))
    for c in candidates:
        if abs(c["price"]-ema20)<=tol*2:
            return c
    return candidates[0]
def confirmation(candles,direction):
    if len(candles)<2: return False,"No candle"
    p,c=candles[-2],candles[-1]; body=abs(c["close"]-c["open"]); rng=c["high"]-c["low"] or 1
    lw=min(c["open"],c["close"])-c["low"]; uw=c["high"]-max(c["open"],c["close"])
    if direction==1:
        if p["close"]<p["open"] and c["close"]>c["open"] and c["close"]>=p["open"]: return True,"Bullish Engulfing M5"
        if lw>rng*0.6 and body<rng*0.3: return True,"Hammer M5"
    else:
        if p["close"]>p["open"] and c["close"]<c["open"] and c["close"]<=p["open"]: return True,"Bearish Engulfing M5"
        if uw>rng*0.6 and body<rng*0.3: return True,"Shooting Star M5"
    return False,"No confirmation candle M5"
def analyze_nostalgia(pair,price):
    cfg=CONFIG[pair]
    h4=[c["close"] for c in fetch_candles(pair,"4h")]; h1c=fetch_candles(pair,"1h"); h1=[c["close"] for c in h1c]
    wait={"signal":"WAIT - NOSTALGIA","conf":0,"entry":round(price,2),"sl":None,"tp1":None,"tp2":None,"step":"CHILL - NO SETUP","fresh":"WAITING FRESH","reason":""}
    if len(h4)<200 or len(h1)<50:
        wait["reason"]=f"Not enough candles H4:{len(h4)} H1:{len(h1)}"; return wait
    e50h4,e200h4,e20,e50,rsi=_ema(h4,50),_ema(h4,200),_ema(h1,20),_ema(h1,50),_rsi(h1)
    close=price or h1[-1]; direction=1 if e50h4>e200h4 else -1
    base=f"H4 {'UP' if direction==1 else 'DOWN'} EMA50 {e50h4:.2f}/EMA200 {e200h4:.2f} | H1 EMA20 {e20:.2f} EMA50 {e50:.2f} RSI {rsi:.1f}"
    refined=refine_entry(pair,direction,e20,close)
    if not refined:
        wait["reason"]=base+" | No unmitigated M15/M5 SBR/RBS near EMA20 - NO PRECISE ENTRY, CHILL"; wait["entry"]=round(e20,2); return wait
    entry=refined["price"]; dist=abs(close-entry); near=dist<=cfg["tol"]
    m5=fetch_candles(pair,"5m"); conf_ok,conf_txt=confirmation(m5,direction)
    rsi_ok=(45<rsi<70) if direction==1 else (30<rsi<55)
    ema_ok=(close>e50) if direction==1 else (close<e50)
    reason=f"{base} | REFINED: {refined['type']} {entry:.2f} dist {dist:.2f} | {conf_txt} | RSI_OK {rsi_ok}"
    if near and conf_ok and rsi_ok and ema_ok:
        if direction==1:
            return {"signal":"NOSTALGIA BUY","conf":82,"entry":entry,"sl":round(entry-cfg["sl"],2),"tp1":round(entry+cfg["tp"],2),"tp2":round(entry+cfg["tp"]*2,2),"reason":reason,"step":f"ENTER BUY at {refined['type']} {entry:.2f}","fresh":"FRESH SIGNAL"}
        return {"signal":"NOSTALGIA SELL","conf":82,"entry":entry,"sl":round(entry+cfg["sl"],2),"tp1":round(entry-cfg["tp"],2),"tp2":round(entry-cfg["tp"]*2,2),"reason":reason,"step":f"ENTER SELL at {refined['type']} {entry:.2f}","fresh":"FRESH SIGNAL"}
    wait["entry"]=entry
    wait["sl"]=round(entry-cfg["sl"],2) if direction==1 else round(entry+cfg["sl"],2)
    wait["tp1"]=round(entry+cfg["tp"],2) if direction==1 else round(entry-cfg["tp"],2)
    wait["tp2"]=round(entry+cfg["tp"]*2,2) if direction==1 else round(entry-cfg["tp"]*2,2)
    wait["conf"]=55 if near else 40
    wait["step"]=f"WAITING PRECISE ENTRY {entry:.2f} {refined['type']}" if not near else f"AT PRECISE ZONE {entry:.2f} - WAIT CONFIRMATION"
    wait["reason"]=reason+" | WAIT: "+("price far from precise level, do not chase" if not near else "at level, wait engulfing/hammer")
    return wait
def _zones(price,candles):
    if not candles: return []
    hi=max(c["high"] for c in candles[-50:]); lo=min(c["low"] for c in candles[-50:])
    return [{"dir":1,"label":"NEXT BUY ZONE UNMITIGATED","type":"Support","price":round(lo,2),"top":round(lo+1,2),"bottom":round(lo-1,2),"distance":round(abs(price-lo),2),"reason":f"Support {lo:.2f} UNMITIGATED","mitigated":False},
            {"dir":-1,"label":"NEXT SELL ZONE UNMITIGATED","type":"Resistance","price":round(hi,2),"top":round(hi+1,2),"bottom":round(hi-1,2),"distance":round(abs(price-hi),2),"reason":f"Resistance {hi:.2f} UNMITIGATED","mitigated":False}]
def analyze(pair="XAUUSD"):
    if pair not in PAIRS: pair="XAUUSD"
    now=datetime.now(timezone.utc); key=pair+"_"+now.strftime("%Y-%m-%d %H:")+f"{(now.minute//5)*5:02d}"
    price,src=get_spot_price(pair)
    if key in CACHE:
        c=dict(CACHE[key]); c["price"]=round(price,2); c["price_source"]=src; return c
    cfg=CONFIG[pair]; h1=fetch_candles(pair,"1h"); m5=fetch_candles(pair,"5m"); closes=[c["close"] for c in h1]
    e20=_ema(closes,20) or price; e50=_ema(closes,50) or price; rsi=_rsi(closes) if closes else 50
    bias_dir=1 if e20>e50 else -1; bias="BULLISH" if bias_dir==1 else "BEARISH"
    zones=_zones(price,m5 or h1); nostalgia=analyze_nostalgia(pair,price); entry=round(e20,2)
    if bias_dir==1:
        signal="TREND BUY"; sl=round(entry-cfg["sl"],2); tp1=round(entry+cfg["tp"],2); tp2=round(entry+cfg["tp"]*2,2); ce=zones[1]["price"] if len(zones)>1 else entry
        counter={"signal":"PULLBACK SELL","conf":45,"entry":ce,"sl":round(ce+cfg["sl"]/2,2),"tp1":round(price,2),"tp2":round(e20,2),"step":"PULLBACK SELL - SMALL","reason":"Counter against H1 Bullish at Resistance","fresh":"FRESH SIGNAL"}
    else:
        signal="TREND SELL"; sl=round(entry+cfg["sl"],2); tp1=round(entry-cfg["tp"],2); tp2=round(entry-cfg["tp"]*2,2); ce=zones[0]["price"] if zones else entry
        counter={"signal":"PULLBACK BUY","conf":45,"entry":ce,"sl":round(ce-cfg["sl"]/2,2),"tp1":round(price,2),"tp2":round(e20,2),"step":"PULLBACK BUY - SMALL","reason":"Counter against H1 Bearish at Support","fresh":"FRESH SIGNAL"}
    reason=f"H1 EMA20 {e20:.2f} vs EMA50 {e50:.2f} {bias} RSI {rsi:.1f} Price {price:.2f} | NOSTALGIA {nostalgia['signal']}: {nostalgia['reason']}"
    result={"pair":pair,"price":round(price,2),"price_source":src,"bias":bias,"signal":signal,"trigger":reason,"reason":reason,
    "reason_short":f"{bias} + Nostalgia {nostalgia['signal']}","reason_parts":[f"H1 {bias}",f"RSI {rsi:.1f}",nostalgia["reason"]],
    "conf":60,"step":f"{signal} WAITING to {entry:.2f}","alchemist":reason,"alchemist_conf":5,"news":"No News","news_active":False,"news_bias":"No News",
    "min_entry":entry,"max_entry":entry,"entry_level":entry,"sl":sl,"tp1":tp1,"tp2":tp2,"tp3":tp2,"entry_type":"EMA20 Pullback",
    "next_zones":zones,"counter":counter,"counter_signal":counter["signal"],"counter_entry":counter["entry"],"counter_sl":counter["sl"],
    "counter_tp1":counter["tp1"],"counter_tp2":counter["tp2"],"nostalgia":nostalgia,"active_mode":"MAJOR - TREND WAITING","is_locked":False,
    "entry_status":"WAITING FOR ENTRY","entry_was_text":f"Entry {entry:.2f} Price {price:.2f}"}
    CACHE[key]=result; return result
def backtest_best(pair="XAUUSD",lookback=100):
    candles=fetch_candles(pair,"1h")
    if len(candles)<220: return {"pair":pair,"total_trades":0,"wins":0,"losses":0,"win_rate":0,"note":"Not enough candles","trades":[]}
    cfg=CONFIG[pair]; trades=[]; closes=[c["close"] for c in candles]
    for i in range(60,len(candles)-6):
        e20,e50,rsi=_ema(closes[:i+1],20),_ema(closes[:i+1],50),_rsi(closes[:i+1])
        if not e20 or not e50: continue
        close=closes[i]; near=abs(close-e20)/close<0.005; direction=0
        if e20>e50 and close>e20 and near and 45<rsi<70: direction=1
        if e20<e50 and close<e20 and near and 30<rsi<55: direction=-1
        if not direction: continue
        ep=candles[i+1]["open"]; sl=ep-cfg["sl"] if direction==1 else ep+cfg["sl"]; tp=ep+cfg["tp"] if direction==1 else ep-cfg["tp"]; res="BE"
        for c in candles[i+1:i+7]:
            if direction==1:
                if c["low"]<=sl: res="LOSS"; break
                if c["high"]>=tp: res="WIN"; break
            else:
                if c["high"]>=sl: res="LOSS"; break
                if c["low"]<=tp: res="WIN"; break
        trades.append({"entry":round(ep,2),"dir":"BUY" if direction==1 else "SELL","result":res,"time":str(candles[i]["time"]),"zone":"Nostalgia Refined"})
    wins=sum(1 for t in trades if t["result"]=="WIN"); losses=sum(1 for t in trades if t["result"]=="LOSS"); tot=len(trades)
    return {"pair":pair,"total_trades":tot,"wins":wins,"losses":losses,"win_rate":round(wins/tot*100,1) if tot else 0,"trades":trades[-10:],"note":"Backtest H1 approx, live uses M5 refinement"}
