# Tull SI - brain.py V13.6.3 - ALCHEMIST ONLY - FIXED CANDLES - NO 【entity-YAHOO¦canonical_name=Yahoo】 - NO BLOCKED UDF
# FIX: 【entity-TradingView¦canonical_name=TradingView】 UDF https://udf-proxy.tradingview.com is BLOCKED on Render -> returned 0 candles -> "No 【entity-TradingView¦canonical_name=TradingView】 data"
# NEW:
#   XAUUSD candles -> 【entity-Binance¦canonical_name=Binance】 PAXGUSDT (1 PAXG = 1oz real gold, price ~3637 same as OANDA:XAUUSD within $1-3)
#                    + fallback XAUTUSDT (Tether Gold, also 1oz gold)
#   BTCUSD candles -> 【entity-Binance¦canonical_name=Binance】 BTCUSDT (same as 【entity-TradingView¦canonical_name=TradingView】 【entity-BINANCE¦canonical_name=Binance】:BTCUSD)
#   XAUUSD price -> GoldPrice.org Spot + Gold-API (NOT 【entity-TradingView¦canonical_name=TradingView】 scanner, scanner also blocked)
#   BTCUSD price -> 【entity-Binance¦canonical_name=Binance】 BTCUSDT Spot
#   Chart still = 【entity-TradingView¦canonical_name=TradingView】 widget in main.py (that one works, it's iframe)
# KEPT: SBR/RBS + OCL + 3rd Tap + Strong OB + BOS + Hammer/Shooting/Doji + HTF BOS Bias
# REMOVED: 【entity-Yahoo¦canonical_name=Yahoo】, yfinance, 【entity-TradingView¦canonical_name=TradingView】 UDF, 【entity-TradingView¦canonical_name=TradingView】 scanner
# NEWS: 30 mins BEFORE only + News Power +10%
import requests
import time
from datetime import datetime, timedelta, timezone
from trigger_tables import PAIRS, MAX_ENTRY_DISTANCE

CONFIG = {
    "XAUUSD": {"sl_major": 4.0, "tp_major": 8.0, "sl_minor": 2.0, "tp_minor": 4.0, "tv": "OANDA:XAUUSD"},
    "BTCUSD": {"sl_major": 80.0, "tp_major": 160.0, "sl_minor": 40.0, "tp_minor": 80.0, "tv": "BINANCE:BTCUSD"},
}
LONDON_START = (10, 0); LONDON_END = (13, 0)
NY_START = (15, 30); NY_END = (18, 0)
NEWS_TIMES = [
    ("2026-12-04T13:30:00Z", "NFP / Jobs", "VOLATILE - Expect Big Move"),
    ("2026-12-04T15:00:00Z", "ISM Services", "VOLATILE - Expect Move"),
    ("2026-12-10T13:30:00Z", "CPI Inflation", "VOLATILE - Expect Big Move"),
    ("2026-12-11T13:30:00Z", "PPI Inflation", "VOLATILE - Expect Move"),
    ("2026-12-16T13:30:00Z", "Retail Sales", "VOLATILE - Expect Move"),
    ("2026-12-17T19:00:00Z", "FOMC / Fed Rate", "VOLATILE - Expect Big Move"),
]

# ============ LIVE PRICE - NO 【entity-TRADINGVIEW¦canonical_name=TradingView】 SCANNER ============
def get_gold_spot():
    # GoldPrice.org - free, not blocked
    try:
        r = requests.get("https://data-asg.goldprice.org/dbXRates/USD", timeout=6, headers={"User-Agent": "Mozilla/5.0"})
        d = r.json(); price = float(d["items"][0].get("curr", 0))
        if 1000 < price < 10000: return price, "GoldPrice.org Spot ✅"
    except Exception as e: print(f"GoldPrice fail: {e}")
    # Gold-API - backup
    try:
        r = requests.get("https://api.gold-api.com/price/XAU", timeout=6, headers={"User-Agent": "Mozilla/5.0"})
        d = r.json(); price = float(d.get("price", 0))
        if 1000 < price < 10000: return price, "Gold-API Spot ✅"
    except Exception as e: print(f"Gold-API fail: {e}")
    # Binance PAXG - backup, 1 PAXG = 1oz gold, tracks XAUUSD
    try:
        r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=PAXGUSDT", timeout=6)
        d = r.json(); price = float(d.get("price", 0))
        if 1000 < price < 10000: return price, "Binance PAXG Spot ✅ (Gold)"
    except Exception as e: print(f"PAXG spot fail: {e}")
    return 0, "Gold Spot Fail"

def get_btc_spot():
    try:
        r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT", timeout=6)
        d = r.json(); price = float(d.get("price", 0))
        if price > 1000: return price, "Binance BTCUSDT Spot ✅"
    except Exception as e: print(f"Binance BTC fail: {e}")
    try:
        r = requests.get("https://api.coinbase.com/v2/prices/BTC-USD/spot", timeout=6)
        d = r.json(); price = float(d["data"]["amount"])
        if price > 1000: return price, "【entity-Coinbase¦canonical_name=Coinbase】 BTC Spot ✅"
    except Exception as e: print(f"【entity-Coinbase¦canonical_name=Coinbase】 fail: {e}")
    return 0, "BTC Spot Fail"

def get_spot_price(pair="XAUUSD"):
    if pair == "XAUUSD":
        price, src = get_gold_spot()
        if price > 0: return price, src
    else:
        price, src = get_btc_spot()
        if price > 0: return price, src
    # Fallback = last candle close from 【entity-Binance¦canonical_name=Binance】 (PAXG / BTC) - NOT 【entity-Yahoo¦canonical_name=Yahoo】, NOT 【entity-TradingView¦canonical_name=TradingView】 UDF
    try:
        m5 = fetch_candles(pair, "5m", 5)
        if m5 and m5[-1]["close"] > 0:
            return m5[-1]["close"], "Binance Candle Last Close ✅"
    except Exception as e: print(f"Candle spot fail: {e}")
    return 0, "No Price - Check Chart"

def _now_kampala(): return datetime.now(timezone.utc) + timedelta(hours=3)

def _in_session():
    now = _now_kampala(); mins = now.hour*60 + now.minute
    london = LONDON_START[0]*60+LONDON_START[1]; london_e = LONDON_END[0]*60+LONDON_END[1]
    ny = NY_START[0]*60+NY_START[1]; ny_e = NY_END[0]*60+NY_END[1]
    if london <= mins <= london_e: return True, "London"
    if ny <= mins <= ny_e: return True, "New York"
    return True, "Anytime - Off-Session Removed"

def _in_news():
    now = datetime.now(timezone.utc)
    for t, name, bias in NEWS_TIMES:
        dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
        diff = (dt - now).total_seconds() / 60
        if 0 <= diff <= 30:
            mins_left = int(diff)
            return True, f"📰 NEWS IN {mins_left} MINS: {name} - {bias} - ENTER EARLY", bias
    return False, None, "No News"

# ============ CANDLES - BINANCE ONLY - NO YAHOO - NO UDF ============
def fetch_from_binance_symbol(symbol, interval="5m", limit=200):
    # Binance klines - free, never blocked on Render
    try:
        m = {"1m":"1m","5m":"5m","15m":"15m","1h":"1h","4h":"4h"}.get(interval,"5m")
        r = requests.get("https://api.binance.com/api/v3/klines", params={"symbol":symbol,"interval":m,"limit":limit}, timeout=10)
        data = r.json()
        if not isinstance(data, list) or len(data) == 0:
            print(f"Binance {symbol} empty: {data}")
            return []
        candles=[]
        for row in data:
            candles.append({"time": datetime.fromtimestamp(row[0]/1000), "open": float(row[1]), "high": float(row[2]), "low": float(row[3]), "close": float(row[4]), "volume": float(row[5])})
        return candles
    except Exception as e:
        print(f"Binance {symbol} klines fail: {e}"); return []

def fetch_candles(pair, interval="15m", days=5):
    # V13.6.3 - NO Yahoo, NO TradingView UDF
    limit = 200 if interval in ["1m","5m","15m"] else 100
    if pair == "BTCUSD":
        c = fetch_from_binance_symbol("BTCUSDT", interval, limit)
        if c: return c
        # Fallback: Coinbase BTC candles
        try:
            gran = {"1m":60,"5m":300,"15m":900,"1h":3600,"4h":14400}.get(interval,300)
            r = requests.get("https://api.exchange.coinbase.com/products/BTC-USD/candles", params={"granularity":gran}, timeout=10)
            data = r.json()
            candles=[]
            for row in reversed(data):
                candles.append({"time": datetime.fromtimestamp(row[0]), "open": float(row[3]), "high": float(row[2]), "low": float(row[1]), "close": float(row[4]), "volume": float(row[5])})
            if candles: return candles
        except Exception as e: print(f"Coinbase candles fail: {e}")
        return []
    else:
        # XAUUSD -> PAXGUSDT = 1oz gold, mirrors OANDA:XAUUSD chart you see
        c = fetch_from_binance_symbol("PAXGUSDT", interval, limit)
        if c: return c
        # Fallback 2: XAUTUSDT = Tether Gold, also 1oz gold
        c2 = fetch_from_binance_symbol("XAUTUSDT", interval, limit)
        if c2: return c2
        # Fallback 3: Coinbase PAXG
        try:
            gran = {"1m":60,"5m":300,"15m":900,"1h":3600,"4h":14400}.get(interval,300)
            r = requests.get("https://api.exchange.coinbase.com/products/PAXG-USD/candles", params={"granularity":gran}, timeout=10)
            data = r.json()
            candles=[]
            for row in reversed(data):
                candles.append({"time": datetime.fromtimestamp(row[0]), "open": float(row[3]), "high": float(row[2]), "low": float(row[1]), "close": float(row[4]), "volume": float(row[5])})
            if candles: return candles
        except Exception as e: print(f"【entity-Coinbase¦canonical_name=Coinbase】 PAXG fail: {e}")
        print("PAXG + XAUT failed - returning empty")
        return []

# ============ ALCHEMIST ONLY ============
def find_swings(candles, n=2):
    highs=[]; lows=[]
    for i in range(n, len(candles)-n):
        h=candles[i]["high"]; l=candles[i]["low"]
        if h==max(c["high"] for c in candles[i-n:i+n+1]): highs.append((i,h))
        if l==min(c["low"] for c in candles[i-n:i+n+1]): lows.append((i,l))
    return highs,lows

def detect_sbr_rbs(candles):
    if len(candles)<10: return None
    highs,lows=find_swings(candles,2)
    for idx,sh in reversed(highs[-6:]):
        for j in range(idx+2,len(candles)):
            if candles[j]["close"]>sh:
                return {"price":sh,"kind":"RBS","dir":1,"age":len(candles)-1-j,"txt":f"RBS Support {sh:.2f} - Old Resistance now Support"}
    for idx,sl in reversed(lows[-6:]):
        for j in range(idx+2,len(candles)):
            if candles[j]["close"]<sl:
                return {"price":sl,"kind":"SBR","dir":-1,"age":len(candles)-1-j,"txt":f"SBR Resistance {sl:.2f} - Old Support now Resistance"}
    return None

def detect_ocl(candles):
    if len(candles)<20: return None
    window=candles[-50:]
    max_vol=max(c["volume"] for c in window)
    if max_vol==0: return None
    for c in reversed(window):
        if c["volume"]>=max_vol*0.95:
            return {"price":c["close"],"txt":f"OCL {c['close']:.2f} - Highest Volume Candle Close"}
    return None

def detect_bos(candles):
    if len(candles)<10: return 0,None,"No BOS"
    highs,lows=find_swings(candles,2)
    if not highs or not lows: return 0,None,"No BOS"
    last=candles[-1]
    prev_high=highs[-1][1]; prev_low=lows[-1][1]
    if last["close"]>prev_high: return 1,prev_high,f"BOS UP ✅ Broke {prev_high:.2f}"
    if last["close"]<prev_low: return -1,prev_low,f"BOS DOWN ✅ Broke {prev_low:.2f}"
    return 0,None,"No BOS"

def detect_htf_bias(candles):
    bos_dir,_,bos_txt=detect_bos(candles)
    if bos_dir==1: return 1,f"HTF BOS Bullish - {bos_txt}"
    if bos_dir==-1: return -1,f"HTF BOS Bearish - {bos_txt}"
    if len(candles)>=10:
        if candles[-1]["close"]>candles[-10]["close"]: return 1,"HTF Bias Bullish - Higher close"
        if candles[-1]["close"]<candles[-10]["close"]: return -1,"HTF Bias Bearish - Lower close"
    return 0,"HTF Bias Neutral"

def detect_third_tap(candles, direction):
    if len(candles)<20: return False,"No Trendline"
    highs,lows=find_swings(candles,2)
    pts=lows if direction==1 else highs
    if len(pts)<3: return False,"Less than 3 swings"
    (i1,y1),(i2,y2),(i3,y3)=pts[-3],pts[-2],pts[-1]
    if i2==i1 or i3==i2: return False,"No Trendline"
    slope=(y2-y1)/(i2-i1)
    projected=y2+slope*(i3-i2)
    if abs(y3-projected)/max(abs(projected),1)<0.0015:
        return True,f"3rd Tap ✅ Trendline {projected:.2f} touched"
    return False,"No 3rd Tap"

def detect_candle_trigger(candles):
    if len(candles)<2: return 0,"No Candle"
    prev=candles[-2]; curr=candles[-1]
    body=abs(curr["close"]-curr["open"]); rng=curr["high"]-curr["low"]
    if rng==0: return 0,"No Candle"
    lower_wick=min(curr["open"],curr["close"])-curr["low"]
    upper_wick=curr["high"]-max(curr["open"],curr["close"])
    if prev["close"]<prev["open"] and curr["close"]>curr["open"] and curr["open"]<=prev["close"] and curr["close"]>=prev["open"]:
        return 1,"Bullish Engulfing ✅"
    if prev["close"]>prev["open"] and curr["close"]<curr["open"] and curr["open"]>=prev["close"] and curr["close"]<=prev["open"]:
        return -1,"Bearish Engulfing ✅"
    if lower_wick>rng*0.6 and body<rng*0.3:
        return 1,"Hammer ✅ - Bullish Reversal"
    if upper_wick>rng*0.6 and body<rng*0.3:
        return -1,"Shooting Star ✅ - Bearish Reversal"
    if body<rng*0.1:
        return 0,"Doji - Indecision, Wait"
    return 0,"No Trigger Candle"

def detect_strong_ob(candles, direction):
    if len(candles)<12: return False,"No Strong OB"
    prev=candles[-2]; curr=candles[-1]
    is_eng=False
    if direction==1:
        is_eng=prev["close"]<prev["open"] and curr["close"]>curr["open"] and curr["open"]<=prev["close"] and curr["close"]>=prev["open"]
    else:
        is_eng=prev["close"]>prev["open"] and curr["close"]<curr["open"] and curr["open"]>=prev["close"] and curr["close"]<=prev["open"]
    if not is_eng: return False,"No Engulfing OB"
    recent_low=min(c["low"] for c in candles[-11:-1])
    recent_high=max(c["high"] for c in candles[-11:-1])
    swept=(curr["low"]<recent_low) if direction==1 else (curr["high"]>recent_high)
    avg_vol=sum(c["volume"] for c in candles[-20:])/20 if len(candles)>=20 else curr["volume"]
    vol_ok=curr["volume"]>avg_vol
    if swept:
        return True,f"STRONG OB ✅ Engulf + Sweep {'+ Vol' if vol_ok else ''}"
    return False,"Weak OB - No Sweep"

def pick_zone(candles, direction):
    sbr=detect_sbr_rbs(candles)
    if sbr and sbr["dir"]==direction:
        return {"dir":direction,"mid":sbr["price"],"top":sbr["price"]+1,"bottom":sbr["price"]-1,"age":sbr["age"],"type":sbr["kind"]}, sbr["txt"]
    strong_ok,_=detect_strong_ob(candles,direction)
    if strong_ok:
        c=candles[-1]
        return {"dir":direction,"mid":(c["high"]+c["low"])/2,"top":c["high"],"bottom":c["low"],"age":0,"type":"STRONG OB"}, "Strong OB Zone"
    ocl=detect_ocl(candles)
    if ocl:
        return {"dir":direction,"mid":ocl["price"],"top":ocl["price"]+1,"bottom":ocl["price"]-1,"age":0,"type":"OCL"}, ocl["txt"]
    return None,"No Alchemist Zone"

def build_signal(pair, mode, price, price_source, in_sess, sess_name, in_news, news_t, news_bias):
    cfg=CONFIG[pair]
    if mode=="MAJOR":
        sl_buf=cfg["sl_major"]; tp_min=cfg["tp_major"]; max_dist=MAX_ENTRY_DISTANCE.get(pair,8.0)
        entry_candles=fetch_candles(pair,"5m",5)
        htf_candles=fetch_candles(pair,"1h",10)
        label="MAJOR M5"
    else:
        sl_buf=cfg["sl_minor"]; tp_min=cfg["tp_minor"]; max_dist=MAX_ENTRY_DISTANCE.get(pair,4.0)/2
        entry_candles=fetch_candles(pair,"1m",5)
        htf_candles=fetch_candles(pair,"15m",5)
        label="MINOR M1 SCALP"
    if not entry_candles:
        return {"signal":"WAIT","conf":0,"reason":"No Binance candles - Waiting for PAXG / BTC candles","entry":None,"sl":None,"tp1":None,"tp2":None,"tp3":None,"trigger":"No data","step":"GET READY","alchemist":"No Binance candles","entry_type":"--","bias":"NEUTRAL"}
    htf_dir,htf_txt=detect_htf_bias(htf_candles) if htf_candles else (0,"HTF: No data")
    bos_dir,bos_level,bos_txt=detect_bos(entry_candles)
    candle_dir,candle_txt=detect_candle_trigger(entry_candles)
    sbr=detect_sbr_rbs(entry_candles)
    sbr_txt=sbr["txt"] if sbr else "No SBR/RBS"
    ocl=detect_ocl(entry_candles)
    ocl_txt=ocl["txt"] if ocl else "No OCL"
    ocl_near=False
    if ocl and abs(price-ocl["price"])/max(ocl["price"],1)<0.002: ocl_near=True
    third_tap_ok,third_tap_txt=detect_third_tap(entry_candles,bos_dir) if bos_dir!=0 else (False,"No Trendline")
    strong_ob_ok,strong_ob_txt=detect_strong_ob(entry_candles,bos_dir) if bos_dir!=0 else (False,"No Strong OB")
    direction=0
    if bos_dir!=0 and candle_dir==bos_dir:
        direction=bos_dir
    elif bos_dir!=0 and candle_dir==0:
        direction=bos_dir
    zone,zone_txt=pick_zone(entry_candles,direction) if direction!=0 else (None,"No Zone")
    entry_val=zone["mid"] if zone else None
    entry_type=zone["type"] if zone else "--"
    confluence=0
    if zone: confluence+=1
    if sbr and sbr["dir"]==direction: confluence+=1
    if third_tap_ok: confluence+=1
    if ocl_near: confluence+=1
    if strong_ob_ok: confluence+=1
    if htf_dir==direction: confluence+=1
    if candle_dir==direction: confluence+=1
    bias="BULLISH" if direction==1 else ("BEARISH" if direction==-1 else "NEUTRAL")
    if htf_dir==1 and direction==0: bias="BULLISH"
    if htf_dir==-1 and direction==0: bias="BEARISH"
    alchemist_txt=f"ALCHEMIST {label} | Binance PAXG/BTC Candles (mirrors TradingView) | {htf_txt} | {bos_txt} | {zone_txt} | {candle_txt} | {sbr_txt} | {third_tap_txt} | {ocl_txt} | {strong_ob_txt} | Conf {confluence}/7"
    missing=[]
    if direction==0: missing.append(f"No BOS yet - Waiting BOS on {label}")
    if zone is None and direction!=0: missing.append("No SBR/RBS / Strong OB / OCL Zone yet")
    if entry_val is not None and abs(price-entry_val)>sl_buf*0.6:
        missing.append(f"Price {price:.2f} far from {entry_type} {entry_val:.2f} - Wait pullback")
    signal="WAIT"; trigger="Waiting BOS"; reason="Waiting"; conf=40; step="GET READY"
    entry=sl=tp1=tp2=tp3=None
    if direction!=0 and not missing and zone is not None:
        signal="SNIPER BUY" if direction==1 else "SNIPER SELL"
        trigger=f"{label} BOS + {entry_type} + {candle_txt}" + (" + 3rd Tap ✅" if third_tap_ok else "") + (" + Strong OB ✅" if strong_ob_ok else "") + (f" + OCL Near ✅" if ocl_near else "")
        entry=round(entry_val,2)
        if direction==1:
            sl=round(entry-sl_buf,2); tp1=round(entry+tp_min,2); tp2=round(entry+tp_min*2,2); tp3=round(entry+tp_min*3,2)
            reason=f"{label} BUY: {bos_txt} | {zone_txt} | {candle_txt} | {htf_txt} | {sbr_txt} | {third_tap_txt} | {ocl_txt} | {strong_ob_txt} | Alchemist Conf {confluence}/7 | {sess_name} | PAXG/BTC"
        else:
            sl=round(entry+sl_buf,2); tp1=round(entry-tp_min,2); tp2=round(entry-tp_min*2,2); tp3=round(entry-tp_min*3,2)
            reason=f"{label} SELL: {bos_txt} | {zone_txt} | {candle_txt} | {htf_txt} | {sbr_txt} | {third_tap_txt} | {ocl_txt} | {strong_ob_txt} | Alchemist Conf {confluence}/7 | {sess_name} | PAXG/BTC"
        conf=85
        if confluence>=5: conf=96
        elif confluence>=4: conf=92
        elif confluence>=3: conf=88
        if third_tap_ok: conf=min(98,conf+3)
        if strong_ob_ok: conf=min(98,conf+3)
        if candle_dir==direction: conf=min(98,conf+2)
        if in_news:
            conf=min(99,conf+10)
            trigger += f" | 📰 NEWS POWER +10% - {news_t}"
            reason += f" | 📰 NEWS POWER MODE +10% - {news_t} - Big Move Expected"
        step=f"ENTER NOW - {entry_type} - Alchemist Conf {confluence}/7" + (" + 3rd Tap ✅" if third_tap_ok else "") + (" + Strong OB ✅" if strong_ob_ok else "") + (" | 📰 NEWS POWER" if in_news else "")
    elif direction!=0:
        reason=f"{label} waiting: "+" | ".join(missing)+f" | {alchemist_txt}"
        if in_news: reason += f" | 📰 NEWS IN 30 MINS: {news_t} - Get Ready"
        conf=60; step=f"WATCH - WAIT FOR {entry_type} - Alchemist Conf {confluence}/7"
    else:
        reason=f"{label} waiting: "+" | ".join(missing)+f" | {alchemist_txt}"
        if in_news: reason += f" | 📰 NEWS IN 30 MINS: {news_t} - Get Ready"
        conf=40; step="GET READY"
    if entry is not None and "SNIPER" in signal:
        dist=abs(price-entry)
        if dist>max_dist:
            signal="WAIT"; trigger="SIGNAL EXPIRED - DO NOT CHASE"; reason=f"Entry {entry:.2f} but price {price:.2f} ({price_source}) moved {dist:.2f} (max {max_dist:.2f}). WAIT next BOS."; conf=30; step="WAIT - EXPIRED"; entry=sl=tp1=tp2=tp3=None
    return {"signal":signal,"conf":conf,"reason":reason,"entry":entry,"sl":sl,"tp1":tp1,"tp2":tp2,"tp3":tp3,"trigger":trigger,"step":step,"alchemist":alchemist_txt,"entry_type":entry_type,"bias":bias,"alchemist_conf":confluence,"bos":bos_txt,"candle":candle_txt,"htf":htf_txt}

def backtest_best(pair="XAUUSD", lookback=100):
    cfg=CONFIG.get(pair,CONFIG["XAUUSD"])
    candles=fetch_candles(pair,"5m",5)
    if len(candles)<60: return {"pair":pair,"total_trades":0,"wins":0,"losses":0,"win_rate":0,"note":"Not enough Binance candles"}
    trades=[]
    for i in range(60,min(len(candles),60+lookback)):
        window=candles[:i+1]
        bos_dir,_,_=detect_bos(window)
        if bos_dir==0: continue
        candle_dir,_=detect_candle_trigger(window)
        if candle_dir!=0 and candle_dir!=bos_dir: continue
        zone,_=pick_zone(window,bos_dir)
        if not zone or zone["dir"]!=bos_dir: continue
        if i+1>=len(candles): break
        entry_price=candles[i+1]["open"]
        if abs(entry_price-zone["mid"])>cfg["sl_major"]*2: continue
        if bos_dir==1: sl=entry_price-cfg["sl_major"]; tp=entry_price+cfg["tp_major"]
        else: sl=entry_price+cfg["sl_major"]; tp=entry_price-cfg["tp_major"]
        result="BE"
        for j in range(i+1,min(len(candles),i+7)):
            c=candles[j]
            if bos_dir==1:
                if c["low"]<=sl: result="LOSS"; break
                if c["high"]>=tp: result="WIN"; break
            else:
                if c["high"]>=sl: result="LOSS"; break
                if c["low"]<=tp: result="WIN"; break
        trades.append({"entry":round(entry_price,2),"dir":"BUY" if bos_dir==1 else "SELL","result":result,"time":str(candles[i]["time"]),"zone":zone["type"]})
    wins=sum(1 for t in trades if t["result"]=="WIN"); losses=sum(1 for t in trades if t["result"]=="LOSS"); total=len(trades)
    return {"pair":pair,"total_trades":total,"wins":wins,"losses":losses,"win_rate":round((wins/total*100) if total else 0,1),"trades":trades[-10:],"note":f"ALCHEMIST ONLY V13.6.3 Binance PAXG/BTC - SBR/RBS + BOS + Candle - TP {cfg['tp_major']} / SL {cfg['sl_major']}"}

def analyze(pair="XAUUSD"):
    if pair not in PAIRS: pair="XAUUSD"
    price, price_source=get_spot_price(pair)
    if price==0:
        m5=fetch_candles(pair,"5m",5)
        price=m5[-1]["close"] if m5 else 0
        price_source="Fallback Binance Candle"
    in_sess,sess_name=_in_session()
    in_news,news_t,news_bias=_in_news()
    major=build_signal(pair,"MAJOR",price,price_source,in_sess,sess_name,in_news,news_t,news_bias)
    minor=build_signal(pair,"MINOR",price,price_source,in_sess,sess_name,in_news,news_t,news_bias)
    main=major if "SNIPER" in major["signal"] else (minor if "SNIPER" in minor["signal"] else major)
    main_type="MAJOR" if main is major else ("MINOR SCALP" if main is minor else "WAIT")
    return {
        "pair":pair,"price":round(price,2),"price_source":price_source,"bias":main["bias"],"signal":main["signal"],
        "type":f"ALCHEMIST V13.6.3 {main_type}" if "SNIPER" in main["signal"] else "WAIT",
        "trigger":main["trigger"],"reason":main["reason"],"conf":main["conf"],"step":main["step"],
        "alchemist":main["alchemist"],"news":news_t if in_news else "No News - 30 min before next news",
        "news_active":in_news,
        "min_entry":main["entry"],"max_entry":main["entry"],"entry_level":main["entry"],
        "sl":main["sl"],"tp1":main["tp1"],"tp2":main["tp2"],"tp3":main["tp3"],
        "m30_signal":main["signal"],"m30_entry":main["entry"],"m30_sl":main["sl"],"m30_tp1":main["tp1"],"m30_tp2":main["tp2"],"m30_tp3":main["tp3"],
        "entry_type":major["entry_type"],
        "major":{"signal":major["signal"],"entry":major["entry"],"sl":major["sl"],"tp1":major["tp1"],"tp2":major["tp2"],"tp3":major["tp3"],"conf":major["conf"],"trigger":major["trigger"],"reason":major["reason"],"step":major["step"],"entry_type":major["entry_type"],"alchemist":major["alchemist"]},
        "minor":{"signal":minor["signal"],"entry":minor["entry"],"sl":minor["sl"],"tp1":minor["tp1"],"tp2":minor["tp2"],"tp3":minor["tp3"],"conf":minor["conf"],"trigger":minor["trigger"],"reason":minor["reason"],"step":minor["step"],"entry_type":minor["entry_type"],"alchemist":minor["alchemist"]},
        "active_mode":main_type,"alchemist_conf":main.get("alchemist_conf",0),
    }
