# Tull SI - brain.py V12.8 FINAL TESTED - V12.7 LIVE + ALCHEMIST SMC MERGED
# MAJOR: D > H4 > H1 > M15 > M5 - SMA HARD BLOCK - SL 4 TP 12 (1:3)
# MINOR: H4 > H1 > M15 > M5 > M1 - SMA WARNING ONLY - SL 2 TP 4 (1:2)
# ALCHEMIST: SBR/RBS + OCL + 3rd Tap Trendline + Strong OB + HTF BOS Bias
# PRICE: GOLD GoldPrice.org, BTC 【entity-Binance¦canonical_name=Binance】 - NO 【entity-Yahoo¦canonical_name=Yahoo】 for price
import urllib.request
import json
import yfinance as yf
import pandas as pd
import requests
import time
from datetime import datetime, timedelta, timezone
from trigger_tables import PAIRS, YF_TICKERS, MAX_ENTRY_DISTANCE

CONFIG = {
    "XAUUSD": {"sl_major": 4.0, "tp_major": 12.0, "sl_minor": 2.0, "tp_minor": 4.0, "decimals": 2, "tv": "OANDA:XAUUSD"},
    "BTCUSD": {"sl_major": 80.0, "tp_major": 240.0, "sl_minor": 40.0, "tp_minor": 80.0, "decimals": 2, "tv": "【entity-BINANCE¦canonical_name=Binance】:BTCUSD"},
}
LONDON_START = (10, 0); LONDON_END = (13, 0)
NY_START = (15, 30); NY_END = (18, 0)
NEWS_TIMES = ["2026-12-04T13:30:00Z", "2026-12-04T15:00:00Z", "2026-12-10T13:30:00Z"]
TICKER_LIST = {"XAUUSD": ["XAUUSD=X", "GC=F", "GOLD"], "BTCUSD": ["BTC-USD", "BTCUSD=X"]}
_cache_tv = {}

def tv_price(pair="XAUUSD"):
    cfg = CONFIG.get(pair, CONFIG["XAUUSD"]); symbol = cfg["tv"]
    if symbol in _cache_tv and time.time() - _cache_tv[symbol]["time"] < 5:
        return _cache_tv[symbol]["price"]
    try:
        r = requests.post("https://scanner.tradingview.com/symbol", json={"symbol": symbol, "fields": ["close", "change"]}, timeout=5)
        d = r.json(); price = float(d.get("close", 0))
        if price > 0:
            _cache_tv[symbol] = {"time": time.time(), "price": price}; return price
    except Exception as e:
        print(f"TV price error {symbol}: {e}")
    if symbol in _cache_tv: return _cache_tv[symbol]["price"]
    return 0

def get_gold_spot():
    try:
        r = requests.get("https://data-asg.goldprice.org/dbXRates/USD", timeout=8, headers={"User-Agent": "Mozilla/5.0"})
        d = r.json(); price = float(d["items"][0].get("curr", 0))
        if 1000 < price < 10000: return price, "GoldPrice.org Spot ✅"
    except Exception as e: print(f"GoldPrice fail: {e}")
    try:
        r = requests.get("https://api.gold-api.com/price/XAU", timeout=8, headers={"User-Agent": "Mozilla/5.0"})
        d = r.json(); price = float(d.get("price", 0))
        if 1000 < price < 10000: return price, "Gold-API Spot ✅"
    except Exception as e: print(f"Gold-API fail: {e}")
    return 0, "Gold Spot Fail"

def get_btc_spot():
    try:
        r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT", timeout=8)
        d = r.json(); price = float(d.get("price", 0))
        if price > 1000: return price, "【entity-Binance¦canonical_name=Binance】 BTCUSDT Spot ✅"
    except Exception as e: print(f"【entity-Binance¦canonical_name=Binance】 fail: {e}")
    try:
        r = requests.get("https://api.coinbase.com/v2/prices/BTC-USD/spot", timeout=8)
        d = r.json(); price = float(d["data"]["amount"])
        if price > 1000: return price, "【entity-Coinbase¦canonical_name=Coinbase】 BTC Spot ✅"
    except Exception as e: print(f"【entity-Coinbase¦canonical_name=Coinbase】 fail: {e}")
    return 0, "BTC Spot Fail"

def get_spot_price(pair="XAUUSD"):
    p = tv_price(pair)
    if p > 0:
        if pair == "XAUUSD" and 1000 < p < 10000: return p, "【entity-TradingView¦canonical_name=TradingView】 OANDA Spot ✅"
        if pair == "BTCUSD" and 10000 < p < 500000: return p, "【entity-TradingView¦canonical_name=TradingView】 【entity-Binance¦canonical_name=Binance】 Spot ✅"
    if pair == "XAUUSD":
        price, src = get_gold_spot()
        if price > 0: return price, src
    else:
        price, src = get_btc_spot()
        if price > 0: return price, src
    try:
        m5 = fetch_candles(pair, "5m", 5)
        if m5 and m5[-1]["close"] > 0:
            c = m5[-1]["close"]
            if pair == "BTCUSD" and c < 20000: return 0, "⚠️ 【entity-Yahoo¦canonical_name=Yahoo】 BTC Bad Data - Rejected"
            return c, "⚠️ 【entity-Yahoo¦canonical_name=Yahoo】 M5 Candle - Check Chart"
    except Exception as e: print(f"M5 spot fail: {e}")
    return 0, "No Price - Check Chart"

def _now_kampala(): return datetime.now(timezone.utc) + timedelta(hours=3)
def _in_session():
    now = _now_kampala(); mins = now.hour*60 + now.minute
    london = LONDON_START[0]*60+LONDON_START[1]; london_e = LONDON_END[0]*60+LONDON_END[1]
    ny = NY_START[0]*60+NY_START[1]; ny_e = NY_END[0]*60+NY_END[1]
    if london <= mins <= london_e: return True, "London"
    if ny <= mins <= ny_e: return True, "New York"
    return False, "Off-Session"
def _in_news():
    now = datetime.now(timezone.utc)
    for t in NEWS_TIMES:
        dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
        if abs((now-dt).total_seconds())/60 <= 30: return True, t
    return False, None

def fetch_from_yahoo_chart(ticker, interval="15m", range_days="5d"):
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range={range_days}&interval={interval}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
        result = data["chart"]["result"][0]; timestamps = result["timestamp"]; quote = result["indicators"]["quote"][0]
        candles = []
        for i in range(len(timestamps)):
            o=quote["open"][i]; h=quote["high"][i]; l=quote["low"][i]; c=quote["close"][i]; v=quote["volume"][i]
            if o is None or h is None or l is None or c is None: continue
            candles.append({"time": datetime.fromtimestamp(timestamps[i]), "open": float(o), "high": float(h), "low": float(l), "close": float(c), "volume": float(v) if v is not None else 0.0})
        return candles
    except Exception as e:
        print(f"【entity-Yahoo¦canonical_name=Yahoo】 Chart fail {ticker}: {e}"); return []

def fetch_from_yfinance(ticker, interval="15m", days=5):
    try:
        end = datetime.now(); start = end - timedelta(days=days)
        data = yf.download(ticker, start=start, end=end, interval=interval, auto_adjust=True, progress=False)
        if isinstance(data.columns, pd.MultiIndex): data.columns = data.columns.get_level_values(0)
        if data.empty: return []
        df = data[['Open','High','Low','Close','Volume']].copy(); df.dropna(inplace=True)
        candles = []
        for idx, row in df.iterrows():
            candles.append({"time": idx, "open": float(row['Open']), "high": float(row['High']), "low": float(row['Low']), "close": float(row['Close']), "volume": float(row['Volume'])})
        return candles
    except Exception as e:
        print(f"yfinance fail {ticker}: {e}"); return []

def fetch_candles(pair, interval="15m", days=5):
    tickers = TICKER_LIST.get(pair, [YF_TICKERS.get(pair, "XAUUSD=X")])
    rng = "5d" if interval in ["15m","30m","5m","1m"] else ("60d" if interval in ["1h","60m"] else "1y")
    yahoo_interval = "60m" if interval == "4h" else interval
    for ticker in tickers:
        candles = fetch_from_yahoo_chart(ticker, yahoo_interval, rng)
        if candles: return candles
    for ticker in tickers:
        candles = fetch_from_yfinance(ticker, yahoo_interval, days)
        if candles: return candles
    return []

# ============ ALCHEMIST SMC - MERGED ============
def find_swings_list(candles, n=2):
    highs = []; lows = []
    for i in range(n, len(candles)-n):
        h = candles[i]["high"]; l = candles[i]["low"]
        if h == max(c["high"] for c in candles[i-n:i+n+1]): highs.append((i, h))
        if l == min(c["low"] for c in candles[i-n:i+n+1]): lows.append((i, l))
    return highs, lows

def detect_sbr_rbs(candles):
    if len(candles) < 10: return None
    highs, lows = find_swings_list(candles, 2)
    for idx, sh in reversed(highs[-6:]):
        if len(candles)-1 - idx >= 2:
            for j in range(idx+2, len(candles)):
                if candles[j]["close"] > sh:
                    return {"price": sh, "kind": "RBS", "dir": 1, "age": len(candles)-1-j, "txt": f"RBS Support {sh:.2f}"}
    for idx, sl in reversed(lows[-6:]):
        if len(candles)-1 - idx >= 2:
            for j in range(idx+2, len(candles)):
                if candles[j]["close"] < sl:
                    return {"price": sl, "kind": "SBR", "dir": -1, "age": len(candles)-1-j, "txt": f"SBR Resistance {sl:.2f}"}
    return None

def detect_ocl(candles):
    if len(candles) < 20: return None
    window = candles[-50:]
    max_vol = max(c["volume"] for c in window)
    if max_vol == 0: return None
    for c in reversed(window):
        if c["volume"] >= max_vol*0.95:
            return {"price": c["close"], "txt": f"OCL {c['close']:.2f} (High Vol)"}
    return None

def detect_third_tap(candles, direction):
    if len(candles) < 20: return False, "No Trendline"
    highs, lows = find_swings_list(candles, 2)
    pts = lows if direction == 1 else highs
    if len(pts) < 3: return False, "Less than 3 swings"
    (i1, y1), (i2, y2), (i3, y3) = pts[-3], pts[-2], pts[-1]
    if i2 == i1 or i3 == i2: return False, "No Trendline"
    slope = (y2 - y1) / (i2 - i1)
    projected = y2 + slope * (i3 - i2)
    if abs(y3 - projected) / max(abs(projected), 1) < 0.0015:
        return True, f"3rd Tap ✅ Trendline {projected:.2f} touched"
    return False, "No 3rd Tap"

def detect_strong_ob(candles, direction):
    if len(candles) < 12: return False, "No Strong OB"
    prev = candles[-2]; curr = candles[-1]
    is_eng = False
    if direction == 1:
        is_eng = prev["close"] < prev["open"] and curr["close"] > curr["open"] and curr["open"] <= prev["close"] and curr["close"] >= prev["open"]
    else:
        is_eng = prev["close"] > prev["open"] and curr["close"] < curr["open"] and curr["open"] >= prev["close"] and curr["close"] <= prev["open"]
    if not is_eng: return False, "No Engulfing OB"
    recent_low = min(c["low"] for c in candles[-11:-1])
    recent_high = max(c["high"] for c in candles[-11:-1])
    swept = (curr["low"] < recent_low) if direction == 1 else (curr["high"] > recent_high)
    avg_vol = sum(c["volume"] for c in candles[-20:])/20 if len(candles) >= 20 else curr["volume"]
    vol_ok = curr["volume"] > avg_vol
    if swept:
        return True, f"STRONG OB ✅ Engulf + Sweep {'+ Vol' if vol_ok else ''}"
    return False, "Weak OB - No Sweep"

def get_sma_filter(candles, short=20, long=50):
    if len(candles) < long+2: return 0, "SMA: Not enough data"
    closes = [c["close"] for c in candles]
    sma_short = sum(closes[-short:])/short; sma_long = sum(closes[-long:])/long
    if sma_short > sma_long: return 1, f"SMA Bullish {sma_short:.2f} > {sma_long:.2f}"
    if sma_short < sma_long: return -1, f"SMA Bearish {sma_short:.2f} < {sma_long:.2f}"
    return 0, "SMA Flat"

def get_daily_bias(pair):
    candles = fetch_candles(pair, "1d", 30)
    if len(candles) < 3: return 0, "Daily: No data - allow all"
    last = candles[-1]; prev = candles[-2]
    body = abs(last["close"]-last["open"]); rng = last["high"]-last["low"]
    bullish_reversal = prev["close"] < prev["open"] and last["close"] > last["open"] and last["close"] >= prev["open"]
    bearish_reversal = prev["close"] > prev["open"] and last["close"] < last["open"] and last["close"] <= prev["open"]
    if body < rng*0.3: return 0, "Daily: Consolidation - No bias"
    if (last["close"] > last["open"] and body > rng*0.5) or bullish_reversal: return 1, f"Daily: BULLISH Only BUYs - Close {last['close']:.2f}"
    if (last["close"] < last["open"] and body > rng*0.5) or bearish_reversal: return -1, f"Daily: BEARISH Only SELLs - Close {last['close']:.2f}"
    if last["close"] > prev["close"]: return 1, "Daily: Bullish (higher close)"
    if last["close"] < prev["close"]: return -1, "Daily: Bearish (lower close)"
    return 0, "Daily: Neutral"

def get_4h_bias(pair):
    candles = fetch_candles(pair, "1h", 10)
    if len(candles) < 8: return 0, None, "H4: No data"
    last_block = candles[-4:]; prev_block = candles[-8:-4]
    last_low = min(c["low"] for c in last_block); last_high = max(c["high"] for c in last_block)
    prev_low = min(c["low"] for c in prev_block); prev_high = max(c["high"] for c in prev_block)
    last_close = last_block[-1]["close"]
    if last_low < prev_low and last_close > prev_low: return 1, prev_low, f"H4: Low Sweep {prev_low:.2f} - Bullish"
    if last_high > prev_high and last_close < prev_high: return -1, prev_high, f"H4: High Sweep {prev_high:.2f} - Bearish"
    sma_dir, sma_txt = get_sma_filter(candles, 20, 50)
    return sma_dir, None, f"H4: No Sweep - {sma_txt}"

def detect_sweep(candles):
    if len(candles) < 5: return 0, None
    last = candles[-1]; prev = candles[-2]
    if last["low"] < prev["low"] and last["close"] > prev["low"]: return 1, prev["low"]
    if last["high"] > prev["high"] and last["close"] < prev["high"]: return -1, prev["high"]
    return 0, None

def detect_tap(candles, direction, level):
    if len(candles) < 3 or level is None: return False, "No Tap"
    last = candles[-1]
    avg_vol = sum(c["volume"] for c in candles[-20:])/20 if len(candles) >= 20 else last["volume"]
    vol_spike = last["volume"] > avg_vol*1.2
    if direction == 1:
        tapped = last["low"] <= level+2 and last["close"] > level
        wick = (min(last["open"], last["close"])-last["low"]) > (last["high"]-last["low"])*0.4
        if tapped and wick: return True, f"TAP Low {level:.2f} {'+ Vol' if vol_spike else ''}"
    if direction == -1:
        tapped = last["high"] >= level-2 and last["close"] < level
        wick = (last["high"]-max(last["open"], last["close"])) > (last["high"]-last["low"])*0.4
        if tapped and wick: return True, f"TAP High {level:.2f} {'+ Vol' if vol_spike else ''}"
    return False, "No Tap"

def detect_choch(candles, direction):
    if len(candles) < 10: return False
    last = candles[-1]
    if direction == 1: return last["close"] > max(c["high"] for c in candles[-10:-1])
    if direction == -1: return last["close"] < min(c["low"] for c in candles[-10:-1])
    return False

def detect_fvg(candles):
    if len(candles) < 10: return None
    for i in range(len(candles)-1, max(0, len(candles)-15), -1):
        if i < 2: continue
        c0 = candles[i-2]; c2 = candles[i]
        if c0["high"] < c2["low"]:
            top=c2["low"]; bottom=c0["high"]; return {"dir":1, "top":top, "bottom":bottom, "mid":(top+bottom)/2, "age":len(candles)-1-i, "type":"FVG"}
        if c0["low"] > c2["high"]:
            top=c0["low"]; bottom=c2["high"]; return {"dir":-1, "top":top, "bottom":bottom, "mid":(top+bottom)/2, "age":len(candles)-1-i, "type":"FVG"}
    return None

def detect_ob(candles, direction):
    if len(candles) < 10: return None
    for i in range(len(candles)-3, max(0, len(candles)-20), -1):
        c = candles[i]; nxt = candles[i+1]
        if direction == 1 and c["close"] < c["open"] and nxt["close"] > c["high"]:
            top=c["high"]; bottom=c["low"]; return {"dir":1, "top":top, "bottom":bottom, "mid":(top+bottom)/2, "age":len(candles)-1-i, "type":"OB"}
        if direction == -1 and c["close"] > c["open"] and nxt["close"] < c["low"]:
            top=c["high"]; bottom=c["low"]; return {"dir":-1, "top":top, "bottom":bottom, "mid":(top+bottom)/2, "age":len(candles)-1-i, "type":"OB"}
    return None

def detect_engulfing(candles):
    if len(candles) < 2: return 0, "No Engulfing"
    prev=candles[-2]; curr=candles[-1]
    if prev["close"] < prev["open"] and curr["close"] > curr["open"] and curr["open"] <= prev["close"] and curr["close"] >= prev["open"]: return 1, "Bullish Engulfing ✅"
    if prev["close"] > prev["open"] and curr["close"] < curr["open"] and curr["open"] >= prev["close"] and curr["close"] <= prev["open"]: return -1, "Bearish Engulfing ✅"
    return 0, "No Engulfing"

def get_pd(candles, price):
    if len(candles) < 20: return "Neutral", "No PD"
    window = candles[-96:]
    hi = max(c["high"] for c in window); lo = min(c["low"] for c in window); mid=(hi+lo)/2
    if price < mid: return "Discount", f"Discount - Price {price:.2f} < Mid {mid:.2f} - BUY zone ✅"
    if price > mid: return "Premium", f"Premium - Price {price:.2f} > Mid {mid:.2f} - SELL zone ✅"
    return "Equilibrium", f"At Mid {mid:.2f}"

def pick_entry_zone(candles, direction):
    ob = detect_ob(candles, direction) if direction != 0 else None
    fvg = detect_fvg(candles)
    sbr_rbs = detect_sbr_rbs(candles)
    sbr_zone = None
    if sbr_rbs and sbr_rbs["dir"] == direction:
        sbr_zone = {"dir": direction, "top": sbr_rbs["price"]+1, "bottom": sbr_rbs["price"]-1, "mid": sbr_rbs["price"], "age": sbr_rbs["age"], "type": sbr_rbs["kind"]}
    if ob and fvg and ob["dir"]==direction and fvg["dir"]==direction:
        return ob, f"OB + FVG both - OB {ob['mid']:.2f} / FVG {fvg['mid']:.2f}"
    if ob and ob["dir"]==direction:
        return ob, f"OB Top {ob['top']:.2f} Bottom {ob['bottom']:.2f} 50% {ob['mid']:.2f} Age {ob['age']}"
    if fvg and fvg["dir"]==direction:
        return fvg, f"FVG Top {fvg['top']:.2f} Bottom {fvg['bottom']:.2f} 50% {fvg['mid']:.2f} Age {fvg['age']}"
    if sbr_zone:
        return sbr_zone, f"{sbr_zone['type']} {sbr_zone['mid']:.2f} - Alchemist Flip Zone"
    return None, "No OB / FVG / SBR-RBS"

def build_signal(pair, mode, price, price_source, in_sess, sess_name, in_news, news_t):
    cfg = CONFIG[pair]
    if mode == "MAJOR":
        sl_buf = cfg["sl_major"]; tp_min = cfg["tp_major"]; max_dist = MAX_ENTRY_DISTANCE.get(pair, 8.0)
        daily_dir, daily_txt = get_daily_bias(pair)
        h4_dir, h4_level, h4_txt = get_4h_bias(pair)
        m15_candles = fetch_candles(pair, "15m", 5)
        m5_candles = fetch_candles(pair, "5m", 5)
        entry_candles = m5_candles
        confirm_candles = m15_candles
        chain_txt = f"MAJOR D>H4>H1>M15>M5 | {daily_txt} | {h4_txt}"
        bias_dir = daily_dir
    else:
        sl_buf = cfg["sl_minor"]; tp_min = cfg["tp_minor"]; max_dist = MAX_ENTRY_DISTANCE.get(pair, 4.0) / 2
        daily_dir = 0; daily_txt = "MINOR: Daily IGNORED - H4 is boss"
        h4_dir, h4_level, h4_txt = get_4h_bias(pair)
        m15_candles = fetch_candles(pair, "15m", 5)
        m5_candles = fetch_candles(pair, "5m", 5)
        entry_candles = fetch_candles(pair, "1m", 5)
        confirm_candles = m5_candles
        chain_txt = f"MINOR H4>H1>M15>M5>M1 | {h4_txt}"
        bias_dir = h4_dir

    if not entry_candles or not confirm_candles:
        return {"signal":"WAIT", "conf":0, "reason":"No data", "entry":None, "sl":None, "tp1":None, "tp2":None, "tp3":None, "trigger":"No data", "step":"GET READY", "ict":chain_txt, "msnr":"No data", "orderflow":"No data", "entry_type":"--", "bias":"NEUTRAL", "daily_bias":daily_txt, "h4_sweep":h4_txt, "pd":"No data"}

    sma_dir, sma_note = get_sma_filter(entry_candles, 20, 50)
    sweep_confirm, sweep_level_confirm = detect_sweep(confirm_candles)
    sweep_entry, sweep_level_entry = detect_sweep(entry_candles)
    sweep_dir = sweep_entry if sweep_entry != 0 else sweep_confirm
    sweep_level = sweep_level_entry if sweep_entry != 0 else sweep_level_confirm
    tap_ok, tap_note = detect_tap(entry_candles, sweep_dir, sweep_level) if sweep_dir != 0 else (False, "No Sweep")
    choch_ok = detect_choch(entry_candles, sweep_dir) if sweep_dir != 0 else False
    choch_confirm = detect_choch(confirm_candles, sweep_dir) if sweep_dir != 0 else False
    entry_zone, zone_txt = pick_entry_zone(entry_candles, sweep_dir) if sweep_dir != 0 else (None, "No OB/FVG")
    eng_dir, eng_txt = detect_engulfing(entry_candles)
    pd_zone, pd_txt = get_pd(entry_candles, price)
    entry_fvg = entry_zone["mid"] if entry_zone else None
    entry_type = entry_zone["type"] if entry_zone else "--"

    sbr_rbs = detect_sbr_rbs(entry_candles)
    sbr_txt = sbr_rbs["txt"] if sbr_rbs else "No SBR/RBS"
    ocl = detect_ocl(entry_candles)
    ocl_txt = ocl["txt"] if ocl else "No OCL"
    ocl_near = False
    if ocl and abs(price - ocl["price"]) / max(ocl["price"],1) < 0.002:
        ocl_near = True
    third_tap_ok, third_tap_txt = detect_third_tap(entry_candles, sweep_dir) if sweep_dir != 0 else (False, "No Trendline")
    strong_ob_ok, strong_ob_txt = detect_strong_ob(entry_candles, sweep_dir) if sweep_dir != 0 else (False, "No Strong OB")
    confluence = 0
    if entry_zone: confluence += 1
    if sbr_rbs and sbr_rbs["dir"] == sweep_dir: confluence += 1
    if third_tap_ok: confluence += 1
    if ocl_near: confluence += 1
    if strong_ob_ok: confluence += 1

    bias = "BULLISH" if sweep_dir==1 else ("BEARISH" if sweep_dir==-1 else "NEUTRAL")
    if bias_dir==1: bias = "BULLISH"
    if bias_dir==-1: bias = "BEARISH"

    sma_blocks = (sweep_dir!=0 and sma_dir!=0 and sma_dir!=sweep_dir)
    sma_warning_txt = ""
    if sma_blocks and mode=="MINOR":
        sma_warning_txt = f" | ⚠️ SMA WARNING: {sma_note} - Scalp only, small size"

    missing = []
    if in_news: missing.append(f"NEWS - {news_t} - WAIT 30 mins")
    if not in_sess: missing.append(f"OFF-SESSION - {sess_name}")
    if mode=="MAJOR" and daily_dir!=0 and sweep_dir!=0 and daily_dir!=sweep_dir: missing.append(f"DAILY BLOCKS - {daily_txt}")
    if h4_dir!=0 and sweep_dir!=0 and h4_dir!=sweep_dir: missing.append(f"H4 BLOCKS - {h4_txt}")
    if sweep_dir==0: missing.append(f"No {'M5' if mode=='MAJOR' else 'M1'} Sweep yet")
    if sweep_confirm!=0 and sweep_dir!=0 and sweep_confirm!=sweep_dir: missing.append(f"Confirm TF Sweep opposite - {sweep_confirm}")
    if not (choch_ok or choch_confirm) and sweep_dir!=0: missing.append("No ChoCH / MSS yet")
    if not entry_zone: missing.append("No OB / FVG / SBR-RBS yet")
    if not tap_ok and sweep_dir!=0: missing.append("No TAP yet")
    if mode=="MAJOR" and sma_blocks: missing.append(f"SMA BLOCKS - {sma_note}")
    if sweep_dir==1 and pd_zone=="Premium": missing.append(f"PREMIUM BLOCKS BUY - {pd_txt}")
    if sweep_dir==-1 and pd_zone=="Discount": missing.append(f"DISCOUNT BLOCKS SELL - {pd_txt}")
    if entry_fvg is not None:
        if abs(price-entry_fvg) > sl_buf*0.6: missing.append(f"Price {price:.2f} far from {entry_type} 50% {entry_fvg:.2f} - Wait pullback")

    eng_bonus = (sweep_dir!=0 and eng_dir==sweep_dir)
    signal="WAIT"; trigger="Waiting Sweep"; reason="Waiting"; conf=40; step="GET READY"
    entry=sl=tp1=tp2=tp3=None
    ict=f"{chain_txt} | Sweep {sweep_level} | {zone_txt} | {sma_note} | {eng_txt} | ALCHEMIST: {sbr_txt} | {third_tap_txt} | {ocl_txt} | {strong_ob_txt} | Conf={confluence}"
    msnr=f"{entry_type} 50% {round(entry_fvg,2) if entry_fvg else '--'} | {pd_txt} | {tap_note} | Alchemist Conf {confluence}/5"
    orderflow=f"{tap_note} | {eng_txt} | {strong_ob_txt} | Price {price_source}"

    if sweep_dir!=0 and not missing and entry_zone is not None:
        signal = "SNIPER BUY" if sweep_dir==1 else "SNIPER SELL"
        trigger = f"{'M5' if mode=='MAJOR' else 'M1'} Sweep + MSS + {entry_type} 50% + TAP + Alchemist Conf {confluence}" + (" + 3rd Tap ✅" if third_tap_ok else "") + (" + Strong OB ✅" if strong_ob_ok else "") + (" + Engulfing ✅" if eng_bonus else "") + (sma_warning_txt if mode=="MINOR" else "")
        entry = round(entry_fvg,2)
        if sweep_dir==1:
            sl=round(entry-sl_buf,2); tp1=round(entry+tp_min,2); tp2=round(entry+tp_min*2,2); tp3=round(entry+tp_min*3,2)
            reason=f"{mode} BUY: {daily_txt} | {h4_txt} | Swept {sweep_level:.2f} + MSS + {zone_txt} + {tap_note} | {pd_txt} | {sma_note} | {eng_txt} | ALCHEMIST: {sbr_txt} | {third_tap_txt} | {ocl_txt} | {strong_ob_txt} | Conf {confluence} | {sess_name}{sma_warning_txt}"
        else:
            sl=round(entry+sl_buf,2); tp1=round(entry-tp_min,2); tp2=round(entry-tp_min*2,2); tp3=round(entry-tp_min*3,2)
            reason=f"{mode} SELL: {daily_txt} | {h4_txt} | Swept {sweep_level:.2f} + MSS + {zone_txt} + {tap_note} | {pd_txt} | {sma_note} | {eng_txt} | ALCHEMIST: {sbr_txt} | {third_tap_txt} | {ocl_txt} | {strong_ob_txt} | Conf {confluence} | {sess_name}{sma_warning_txt}"
        conf=92 if (choch_ok or choch_confirm) else 85
        if entry_zone["age"]<=2: conf=min(96, conf+3)
        if eng_bonus: conf=min(98, conf+4)
        if daily_dir==sweep_dir and h4_dir==sweep_dir and mode=="MAJOR": conf=min(98, conf+2)
        if third_tap_ok: conf=min(98, conf+5)
        if strong_ob_ok: conf=min(98, conf+5)
        if ocl_near: conf=min(98, conf+3)
        if confluence >= 3: conf=min(99, conf+2)
        if mode=="MINOR" and sma_blocks: conf=max(65, conf-12)
        step=f"ENTER NOW - {entry_type} 50% - Alchemist Conf {confluence}" + (" + 3rd Tap ✅" if third_tap_ok else "") + (" + Strong OB ✅" if strong_ob_ok else "") + (" | SMA WARNING - Small Size" if mode=="MINOR" and sma_blocks else "")
    elif sweep_dir!=0:
        reason=f"{mode} waiting: " + " | ".join(missing)
        conf=60; step=f"WATCH - WAIT FOR {entry_type if entry_type!='--' else 'OB/FVG/SBR'} 50% - Alchemist Conf {confluence}"
    else:
        reason=f"{mode} waiting: " + " | ".join(missing)
        conf=40; step="GET READY"

    if entry is not None and "SNIPER" in signal:
        dist = abs(price-entry)
        if dist > max_dist:
            signal="WAIT"; trigger="SIGNAL EXPIRED - DO NOT CHASE"; reason=f"Entry {entry:.2f} but price {price:.2f} ({price_source}) moved {dist:.2f} (max {max_dist:.2f}). WAIT next sweep."; conf=30; step="WAIT - EXPIRED"; entry=sl=tp1=tp2=tp3=None

    return {"signal":signal, "conf":conf, "reason":reason, "entry":entry, "sl":sl, "tp1":tp1, "tp2":tp2, "tp3":tp3, "trigger":trigger, "step":step, "ict":ict, "msnr":msnr, "orderflow":orderflow, "entry_type":entry_type, "bias":bias, "daily_bias":daily_txt, "h4_sweep":h4_txt, "pd":pd_txt, "engulfing":eng_txt, "engulfing_dir":eng_dir, "alchemist_conf":confluence, "sbr_rbs":sbr_txt, "third_tap":third_tap_txt, "ocl":ocl_txt, "strong_ob":strong_ob_txt}

def backtest_best(pair="XAUUSD", lookback=100):
    cfg = CONFIG.get(pair, CONFIG["XAUUSD"])
    candles = fetch_candles(pair, "5m", 5)
    if len(candles) < 60: return {"pair":pair, "total_trades":0, "wins":0, "losses":0, "win_rate":0, "note":"Not enough candles"}
    trades=[]
    for i in range(60, min(len(candles), 60+lookback)):
        window=candles[:i+1]
        sma_dir,_=get_sma_filter(window,20,50)
        sweep_dir,sweep_level=detect_sweep(window)
        if sweep_dir==0: continue
        if sma_dir!=0 and sma_dir!=sweep_dir: continue
        if not detect_choch(window, sweep_dir): continue
        zone,_=pick_entry_zone(window, sweep_dir)
        if not zone or zone["dir"]!=sweep_dir: continue
        if i+1>=len(candles): break
        entry_price=candles[i+1]["open"]
        if abs(entry_price-zone["mid"]) > cfg["sl_major"]*2: continue
        if sweep_dir==1: sl=entry_price-cfg["sl_major"]; tp=entry_price+cfg["tp_major"]
        else: sl=entry_price+cfg["sl_major"]; tp=entry_price-cfg["tp_major"]
        result="BE"
        for j in range(i+1, min(len(candles), i+7)):
            c=candles[j]
            if sweep_dir==1:
                if c["low"]<=sl: result="LOSS"; break
                if c["high"]>=tp: result="WIN"; break
            else:
                if c["high"]>=sl: result="LOSS"; break
                if c["low"]<=tp: result="WIN"; break
        trades.append({"entry":round(entry_price,2), "dir":"BUY" if sweep_dir==1 else "SELL", "result":result, "time":str(candles[i]["time"]), "zone":zone["type"]})
    wins=sum(1 for t in trades if t["result"]=="WIN"); losses=sum(1 for t in trades if t["result"]=="LOSS"); total=len(trades)
    return {"pair":pair, "total_trades":total, "wins":wins, "losses":losses, "win_rate":round((wins/total*100) if total else 0,1), "trades":trades[-10:], "note":f"BEST V12.8 Alchemist - OB/FVG/SBR - TP {cfg['tp_major']} / SL {cfg['sl_major']}"}

def analyze(pair="XAUUSD"):
    if pair not in PAIRS: pair="XAUUSD"
    price, price_source = get_spot_price(pair)
    if price == 0:
        m5 = fetch_candles(pair, "5m", 5)
        price = m5[-1]["close"] if m5 else 0
        price_source = "Fallback M5 - Check Chart"
    in_sess, sess_name = _in_session()
    in_news, news_t = _in_news()
    major = build_signal(pair, "MAJOR", price, price_source, in_sess, sess_name, in_news, news_t)
    minor = build_signal(pair, "MINOR", price, price_source, in_sess, sess_name, in_news, news_t)
    main = major if "SNIPER" in major["signal"] else (minor if "SNIPER" in minor["signal"] else major)
    main_type = "MAJOR" if main is major else ("MINOR SCALP" if main is minor else "WAIT")
    return {
        "pair": pair, "price": round(price,2), "price_source": price_source, "bias": main["bias"], "signal": main["signal"],
        "type": f"BEST V12.8 Alchemist {main_type}" if "SNIPER" in main["signal"] else "WAIT",
        "trigger": main["trigger"], "reason": main["reason"], "conf": main["conf"], "step": main["step"],
        "ict": main["ict"], "msnr": main["msnr"], "orderflow": main["orderflow"],
        "min_entry": main["entry"], "max_entry": main["entry"], "entry_level": main["entry"],
        "sl": main["sl"], "tp1": main["tp1"], "tp2": main["tp2"], "tp3": main["tp3"],
        "m30_signal": main["signal"], "m30_entry": main["entry"], "m30_sl": main["sl"], "m30_tp1": main["tp1"], "m30_tp2": main["tp2"], "m30_tp3": main["tp3"],
        "engulfing": main["engulfing"], "engulfing_dir": main["engulfing_dir"],
        "daily_bias": major["daily_bias"], "h4_sweep": major["h4_sweep"], "pd": major["pd"], "entry_type": major["entry_type"],
        "major": {"signal": major["signal"], "entry": major["entry"], "sl": major["sl"], "tp1": major["tp1"], "tp2": major["tp2"], "tp3": major["tp3"], "conf": major["conf"], "trigger": major["trigger"], "reason": major["reason"], "step": major["step"], "entry_type": major["entry_type"], "ict": major["ict"], "msnr": major["msnr"], "orderflow": major["orderflow"]},
        "minor": {"signal": minor["signal"], "entry": minor["entry"], "sl": minor["sl"], "tp1": minor["tp1"], "tp2": minor["tp2"], "tp3": minor["tp3"], "conf": minor["conf"], "trigger": minor["trigger"], "reason": minor["reason"], "step": minor["step"], "entry_type": minor["entry_type"], "ict": minor["ict"], "msnr": minor["msnr"], "orderflow": minor["orderflow"]},
        "active_mode": main_type, "alchemist_conf": main.get("alchemist_conf", 0),
    }
