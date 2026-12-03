# Tull SI - brain.py V12.1 - BEST + 【entity-TradingView¦canonical_name=TradingView】 Price
# Sweep + ChoCH + FVG 50% + SMA 20/50 + TAP + Session + News Filter
import urllib.request
import json
import yfinance as yf
import pandas as pd
import requests
import time
from datetime import datetime, timedelta, timezone
from trigger_tables import PAIRS, YF_TICKERS, MAX_ENTRY_DISTANCE

CONFIG = {
    "XAUUSD": {"sl_buffer": 8.0, "tp_min": 12.0, "decimals": 2, "tv": "OANDA:XAUUSD"},
    "BTCUSD": {"sl_buffer": 150.0, "tp_min": 300.0, "decimals": 2, "tv": "【entity-BINANCE¦canonical_name=BINANCE】:BTCUSD"},
}

# Session in Kampala time (UTC+3)
LONDON_START = (10, 0)
LONDON_END = (13, 0)
NY_START = (15, 30)
NY_END = (18, 0)

NEWS_TIMES = ["2026-12-04T13:30:00Z", "2026-12-04T15:00:00Z", "2026-12-10T13:30:00Z"]

TICKER_LIST = {
    "XAUUSD": ["GC=F", "XAUUSD=X", "GOLD"],
    "BTCUSD": ["BTC-USD", "BTCUSD=X"],
}

_cache_tv = {}

# ===== TRADINGVIEW PRICE - ONLY PRICE SOURCE - GOLD + BTC =====
def tv_price(pair="XAUUSD"):
    cfg = CONFIG.get(pair, CONFIG["XAUUSD"])
    symbol = cfg["tv"]
    if symbol in _cache_tv and time.time() - _cache_tv[symbol]["time"] < 5:
        return _cache_tv[symbol]["price"]
    try:
        r = requests.post(
            "https://scanner.tradingview.com/symbol",
            json={"symbol": symbol, "fields": ["close", "change"]},
            timeout=5
        )
        d = r.json()
        price = float(d.get("close", 0))
        if price > 0:
            _cache_tv[symbol] = {"time": time.time(), "price": price}
            return price
    except Exception as e:
        print(f"TV price error {symbol}: {e}")
    if symbol in _cache_tv:
        return _cache_tv[symbol]["price"]
    return 0

def _now_kampala():
    return datetime.now(timezone.utc) + timedelta(hours=3)

def _in_session():
    now = _now_kampala()
    mins = now.hour * 60 + now.minute
    london = LONDON_START[0]*60 + LONDON_START[1]
    london_e = LONDON_END[0]*60 + LONDON_END[1]
    ny = NY_START[0]*60 + NY_START[1]
    ny_e = NY_END[0]*60 + NY_END[1]
    if london <= mins <= london_e:
        return True, "London"
    if ny <= mins <= ny_e:
        return True, "New York"
    return False, "Off-Session"

def _in_news():
    now = datetime.now(timezone.utc)
    for t in NEWS_TIMES:
        dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
        diff = abs((now - dt).total_seconds()) / 60
        if diff <= 30:
            return True, t
    return False, None

def fetch_from_yahoo_chart(ticker, interval="30m", range_days="5d"):
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range={range_days}&interval={interval}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
        result = data["chart"]["result"][0]
        timestamps = result["timestamp"]
        quote = result["indicators"]["quote"][0]
        candles = []
        for i in range(len(timestamps)):
            o = quote["open"][i]
            h = quote["high"][i]
            l = quote["low"][i]
            c = quote["close"][i]
            v = quote["volume"][i]
            if o is None or h is None or l is None or c is None:
                continue
            candles.append({
                "time": datetime.fromtimestamp(timestamps[i]),
                "open": float(o),
                "high": float(h),
                "low": float(l),
                "close": float(c),
                "volume": float(v) if v is not None else 0.0,
            })
        return candles
    except Exception as e:
        print(f"【entity-Yahoo¦canonical_name=Yahoo】 Chart fail {ticker}: {e}")
        return []

def fetch_from_yfinance(ticker, interval="30m", days=5):
    try:
        end = datetime.now()
        start = end - timedelta(days=days)
        data = yf.download(ticker, start=start, end=end, interval=interval, auto_adjust=True, progress=False)
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)
        if data.empty:
            return []
        df = data[['Open','High','Low','Close','Volume']].copy()
        df.dropna(inplace=True)
        candles = []
        for idx, row in df.iterrows():
            candles.append({
                "time": idx,
                "open": float(row['Open']),
                "high": float(row['High']),
                "low": float(row['Low']),
                "close": float(row['Close']),
                "volume": float(row['Volume']),
            })
        return candles
    except Exception as e:
        print(f"yfinance fail {ticker}: {e}")
        return []

def fetch_candles(pair, interval="30m", days=5):
    tickers = TICKER_LIST.get(pair, [YF_TICKERS.get(pair, "XAUUSD=X")])
    for ticker in tickers:
        candles = fetch_from_yahoo_chart(ticker, interval, "5d")
        if candles:
            print(f"OK {pair} via 【entity-Yahoo¦canonical_name=Yahoo】 Chart {ticker} - {len(candles)} candles")
            return candles
    for ticker in tickers:
        candles = fetch_from_yfinance(ticker, interval, days)
        if candles:
            print(f"OK {pair} via yfinance {ticker} - {len(candles)} candles")
            return candles
    print(f"ALL FAILED for {pair}")
    return []

def get_sma_filter(candles, short=20, long=50):
    if len(candles) < long + 2:
        return 0, "SMA: Not enough data"
    closes = [c["close"] for c in candles]
    sma_short = sum(closes[-short:]) / short
    sma_long = sum(closes[-long:]) / long
    if sma_short > sma_long:
        return 1, f"SMA Bullish {sma_short:.2f} > {sma_long:.2f} - Only BUYs"
    if sma_short < sma_long:
        return -1, f"SMA Bearish {sma_short:.2f} < {sma_long:.2f} - Only SELLs"
    return 0, "SMA Flat"

def detect_sweep(candles):
    if len(candles) < 5:
        return 0, None
    last = candles[-1]
    prev = candles[-2]
    if last["low"] < prev["low"] and last["close"] > prev["low"]:
        return 1, prev["low"]
    if last["high"] > prev["high"] and last["close"] < prev["high"]:
        return -1, prev["high"]
    return 0, None

def detect_tap_absorption(candles, direction, level):
    if len(candles) < 3 or level is None:
        return False, "No Tap"
    last = candles[-1]
    avg_vol = sum(c["volume"] for c in candles[-20:]) / 20 if len(candles) >= 20 else last["volume"]
    vol_spike = last["volume"] > avg_vol * 1.2
    if direction == 1:
        tapped = last["low"] <= level + 2 and last["close"] > level
        wick = (min(last["open"], last["close"]) - last["low"]) > (last["high"] - last["low"]) * 0.4
        if tapped and wick:
            return True, f"TAP Low {level:.2f} + Absorption {'+ Vol Spike' if vol_spike else ''}"
    if direction == -1:
        tapped = last["high"] >= level - 2 and last["close"] < level
        wick = (last["high"] - max(last["open"], last["close"])) > (last["high"] - last["low"]) * 0.4
        if tapped and wick:
            return True, f"TAP High {level:.2f} + Absorption {'+ Vol Spike' if vol_spike else ''}"
    return False, "No Tap"

def detect_choch(candles, direction):
    if len(candles) < 10:
        return False
    last = candles[-1]
    if direction == 1:
        recent_high = max(c["high"] for c in candles[-10:-1])
        return last["close"] > recent_high
    if direction == -1:
        recent_low = min(c["low"] for c in candles[-10:-1])
        return last["close"] < recent_low
    return False

def detect_fvg(candles):
    if len(candles) < 10:
        return None
    for i in range(len(candles)-1, max(0, len(candles)-15), -1):
        if i < 2:
            continue
        c0 = candles[i-2]
        c2 = candles[i]
        if c0["high"] < c2["low"]:
            top = c2["low"]; bottom = c0["high"]; mid = (top + bottom) / 2
            return {"dir": 1, "top": top, "bottom": bottom, "mid": mid, "age": len(candles)-1-i}
        if c0["low"] > c2["high"]:
            top = c0["low"]; bottom = c2["high"]; mid = (top + bottom) / 2
            return {"dir": -1, "top": top, "bottom": bottom, "mid": mid, "age": len(candles)-1-i}
    return None

def analyze(pair="XAUUSD"):
    if pair not in PAIRS:
        pair = "XAUUSD"
    cfg = CONFIG[pair]
    max_dist = MAX_ENTRY_DISTANCE.get(pair, 8.0)
    candles = fetch_candles(pair, "30m", 5)
    if not candles:
        return {"pair": pair, "price": tv_price(pair), "bias": "WAIT", "signal": "WAIT", "type": "--", "trigger": "--",
                "reason": "No data - check yfinance / internet", "conf": 0, "step": "GET READY",
                "ict": "No data", "msnr": "No data", "orderflow": "No data",
                "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None, "tp3": None,
                "m30_signal": "WAIT", "m30_entry": None, "m30_sl": None, "m30_tp1": None, "m30_tp2": None, "m30_tp3": None,
                "entry_level": None}

    # ===== PRICE FROM TRADINGVIEW ONLY - GOLD + BTC =====
    tv_p = tv_price(pair)
    candle_price = candles[-1]["close"]
    price = tv_p if tv_p > 0 else candle_price
    price_source = "TradingView" if tv_p > 0 else "Fallback Yahoo"

    sma_dir, sma_note = get_sma_filter(candles, 20, 50)
    sweep_dir, sweep_level = detect_sweep(candles)
    tap_ok, tap_note = detect_tap_absorption(candles, sweep_dir, sweep_level) if sweep_dir != 0 else (False, "No Sweep")
    choch_ok = detect_choch(candles, sweep_dir) if sweep_dir != 0 else False
    fvg = detect_fvg(candles)

    in_sess, sess_name = _in_session()
    in_news, news_t = _in_news()

    fvg_ok = False
    fvg_txt = "No FVG"
    entry_fvg = None
    if fvg:
        fvg_txt = f"FVG {'BUY' if fvg['dir']==1 else 'SELL'} Top {fvg['top']:.2f} Bottom {fvg['bottom']:.2f} 50% {fvg['mid']:.2f} Age {fvg['age']}"
        if sweep_dir != 0 and fvg["dir"] == sweep_dir:
            fvg_ok = True
            entry_fvg = fvg["mid"]
        elif sweep_dir == 0:
            fvg_txt += " - Need Sweep first"

    signal = "WAIT"
    bias = "NEUTRAL"
    trigger = "Waiting Sweep"
    reason = f"No sweep yet. {sma_note}"
    conf = 40
    step = "GET READY"
    ict = f"M30 Sweep: None | {sma_note}"
    msnr = tap_note
    orderflow = tap_note
    entry = sl = tp1 = tp2 = tp3 = None

    if sweep_dir == 1:
        bias = "BULLISH"
    elif sweep_dir == -1:
        bias = "BEARISH"

    missing = []
    if in_news:
        missing.append(f"NEWS - {news_t} - WAIT 30 mins")
    if not in_sess:
        missing.append(f"OFF-SESSION - {sess_name} - Wait London 10am-1pm / NY 3:30-6pm Kampala")
    if sweep_dir == 0:
        missing.append("No Sweep yet")
    if not choch_ok and sweep_dir != 0:
        missing.append("No ChoCH yet")
    if not fvg_ok:
        missing.append("No FVG 50% alignment yet")
    if not tap_ok and sweep_dir != 0:
        missing.append("No TAP yet")
    if sweep_dir != 0 and sma_dir != 0 and sma_dir != sweep_dir:
        missing.append(f"SMA blocks - {sma_note}")
    if entry_fvg is not None:
        dist_to_fvg = abs(price - entry_fvg)
        tolerance = cfg["sl_buffer"] * 0.6
        if dist_to_fvg > tolerance:
            missing.append(f"Price {price:.2f} (TradingView) far from FVG 50% {entry_fvg:.2f} - Wait pullback")

    if sweep_dir != 0 and not missing and entry_fvg is not None:
        signal = "SNIPER BUY" if sweep_dir == 1 else "SNIPER SELL"
        trigger = f"Sweep {'Low' if sweep_dir==1 else 'High'} + ChoCH + FVG 50% + TAP"
        entry = round(entry_fvg, 2)
        if sweep_dir == 1:
            sl = round(entry - cfg["sl_buffer"], 2)
            tp1 = round(entry + cfg["tp_min"], 2)
            tp2 = round(entry + cfg["tp_min"] * 2, 2)
            tp3 = round(entry + cfg["tp_min"] * 3, 2)
            reason = f"BEST BUY: Swept Low {sweep_level:.2f} + ChoCH + {fvg_txt} + {tap_note} | {sma_note} | Session {sess_name} | Price from {price_source}"
        else:
            sl = round(entry + cfg["sl_buffer"], 2)
            tp1 = round(entry - cfg["tp_min"], 2)
            tp2 = round(entry - cfg["tp_min"] * 2, 2)
            tp3 = round(entry - cfg["tp_min"] * 3, 2)
            reason = f"BEST SELL: Swept High {sweep_level:.2f} + ChoCH + {fvg_txt} + {tap_note} | {sma_note} | Session {sess_name} | Price from {price_source}"
        conf = 92 if choch_ok else 85
        if fvg and fvg["age"] <= 2:
            conf = min(96, conf + 3)
        step = "ENTER NOW - FVG 50% REACHED"
        ict = f"Sweep {'Low' if sweep_dir==1 else 'High'} {sweep_level:.2f} + ChoCH + {fvg_txt} | {sma_note}"
        msnr = f"FVG 50% {entry:.2f} | Session {sess_name} | {tap_note}"
        orderflow = f"{tap_note} | SMA: {sma_note} | Price: {price_source}"
    elif sweep_dir != 0:
        signal = "WAIT"
        trigger = f"Sweep {'Low' if sweep_dir==1 else 'High'} - Waiting BEST"
        reason = "BEST V12.1 waiting: " + " | ".join(missing) if missing else f"Sweep found, waiting confirm. {sma_note}"
        conf = 60
        step = "WATCH - WAIT FOR FVG 50%"
        ict = f"Sweep {sweep_level:.2f} | {fvg_txt} | ChoCH: {choch_ok} | {sma_note}"
        msnr = f"Entry if FVG 50% hits: {round(entry_fvg,2) if entry_fvg else '--'} | Session {sess_name} | {tap_note}"
        orderflow = tap_note
        entry = None
    else:
        signal = "WAIT"
        trigger = "Waiting Sweep"
        reason = "BEST V12.1 waiting: " + " | ".join(missing) if missing else f"No sweep yet. {sma_note}"
        conf = 40
        step = "GET READY"
        ict = f"M30 Sweep: None | {sma_note} | {fvg_txt}"
        msnr = tap_note
        orderflow = tap_note

    if entry is not None and ("SNIPER" in signal or "ENTER NOW" in signal):
        distance = abs(price - entry)
        if distance > max_dist:
            signal = "WAIT"
            trigger = "SIGNAL EXPIRED - DO NOT CHASE"
            reason = f"Signal was Entry {entry:.2f} but TradingView price is now {price:.2f} - moved {distance:.2f} away (max {max_dist:.2f}). Move already happened. WAIT for next sweep."
            conf = 30
            step = "WAIT - EXPIRED"
            ict = f"EXPIRED: Entry {entry:.2f} vs TV Price {price:.2f} | {sma_note}"
            entry = sl = tp1 = tp2 = tp3 = None

    return {
        "pair": pair, "price": round(price, 2), "bias": bias, "signal": signal,
        "type": "BEST V12.1" if "SNIPER" in signal else ("M30" if "ENTER" in signal else "WAIT"),
        "trigger": trigger, "reason": reason, "conf": conf, "step": step,
        "ict": ict, "msnr": msnr, "orderflow": orderflow,
        "min_entry": entry, "max_entry": entry, "entry_level": entry,
        "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3,
        "m30_signal": signal, "m30_entry": entry, "m30_sl": sl, "m30_tp1": tp1, "m30_tp2": tp2, "m30_tp3": tp3,
    }
