# TULL QUANT SI - brain.py V10.2 - ICT + M30 SNIPER + SMA FILTER + PRICE FIX
import urllib.request
import json
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
from trigger_tables import PAIRS, YF_TICKERS, MAX_ENTRY_DISTANCE

CONFIG = {
    "XAUUSD": {"sl_buffer": 8.0, "tp_min": 12.0, "decimals": 2},
    "BTCUSD": {"sl_buffer": 150.0, "tp_min": 300.0, "decimals": 2},
}

# Backup tickers - if one fails, try the next
TICKER_LIST = {
    "XAUUSD": ["GC=F", "XAUUSD=X", "GOLD"],
    "BTCUSD": ["BTC-USD", "BTCUSD=X"],
}

def fetch_from_yahoo_chart(ticker, interval="30m", range_days="5d"):
    """Direct Yahoo Chart API - works on Render when yfinance is blocked"""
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
        print(f"Yahoo Chart fail {ticker}: {e}")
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
    # 1. Try 【entity-Yahoo¦canonical_name=Yahoo】 Chart API first - most reliable on Render
    for ticker in tickers:
        candles = fetch_from_yahoo_chart(ticker, interval, "5d")
        if candles:
            print(f"OK {pair} via 【entity-Yahoo¦canonical_name=Yahoo】 Chart {ticker} - {len(candles)} candles")
            return candles
    # 2. Fallback to yfinance
    for ticker in tickers:
        candles = fetch_from_yfinance(ticker, interval, days)
        if candles:
            print(f"OK {pair} via yfinance {ticker} - {len(candles)} candles")
            return candles
    print(f"ALL FAILED for {pair}")
    return []

def get_sma_filter(candles, short=20, long=50):
    """SMA 20/50 FILTER only, not entry."""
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

def analyze(pair="XAUUSD"):
    if pair not in PAIRS:
        pair = "XAUUSD"
    cfg = CONFIG[pair]
    max_dist = MAX_ENTRY_DISTANCE.get(pair, 8.0)
    candles = fetch_candles(pair, "30m", 5)
    if not candles:
        return {"pair": pair, "price": 0, "bias": "WAIT", "signal": "WAIT", "type": "--", "trigger": "--",
                "reason": "No data - check yfinance / internet", "conf": 0, "step": "GET READY",
                "ict": "No data", "msnr": "No data", "orderflow": "No data",
                "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None, "tp3": None,
                "m30_signal": "WAIT", "m30_entry": None, "m30_sl": None, "m30_tp1": None, "m30_tp2": None, "m30_tp3": None,
                "entry_level": None}

    price = candles[-1]["close"]
    sma_dir, sma_note = get_sma_filter(candles, 20, 50)
    sweep_dir, sweep_level = detect_sweep(candles)
    tap_ok, tap_note = detect_tap_absorption(candles, sweep_dir, sweep_level) if sweep_dir != 0 else (False, "No Sweep")
    choch_ok = detect_choch(candles, sweep_dir) if sweep_dir != 0 else False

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

    # ===== SNIPER + SMA FILTER =====
    if sweep_dir != 0 and tap_ok:
        if sma_dir != 0 and sma_dir != sweep_dir:
            signal = "WAIT"
            trigger = "SMA FILTER BLOCK"
            reason = f"Sweep {'Low' if sweep_dir==1 else 'High'} + TAP found BUT SMA blocks it. {sma_note} | TAP: {tap_note} | Waiting for SMA to align."
            conf = 55
            step = "SMA BLOCKS - WAIT"
            ict = f"Sweep {'Low' if sweep_dir==1 else 'High'} at {sweep_level:.2f} | BLOCKED by SMA"
        else:
            signal = "SNIPER"
            if sweep_dir == 1:
                signal = "SNIPER BUY"
                trigger = "Sweep Low + TAP + Absorption"
                entry = round(sweep_level, 2)
                sl = round(entry - cfg["sl_buffer"], 2)
                tp1 = round(entry + cfg["tp_min"], 2)
                tp2 = round(entry + cfg["tp_min"] * 2, 2)
                tp3 = round(entry + cfg["tp_min"] * 3, 2)
                reason = f"SNIPER BUY: Swept Low {sweep_level:.2f} + {tap_note} | {sma_note} | ChoCH: {choch_ok}"
            else:
                signal = "SNIPER SELL"
                trigger = "Sweep High + TAP + Absorption"
                entry = round(sweep_level, 2)
                sl = round(entry + cfg["sl_buffer"], 2)
                tp1 = round(entry - cfg["tp_min"], 2)
                tp2 = round(entry - cfg["tp_min"] * 2, 2)
                tp3 = round(entry - cfg["tp_min"] * 3, 2)
                reason = f"SNIPER SELL: Swept High {sweep_level:.2f} + {tap_note} | {sma_note} | ChoCH: {choch_ok}"
            conf = 92 if choch_ok else 85
            step = "ENTER NOW"
            ict = f"M30 Sweep {'Low' if sweep_dir==1 else 'High'} {sweep_level:.2f} + TAP | {sma_note}"
            msnr = tap_note
            orderflow = f"{tap_note} | SMA Confirms: {sma_note}"
    elif sweep_dir != 0 and choch_ok:
        if sma_dir == 0 or sma_dir == sweep_dir:
            trigger = "Sweep + ChoCH"
            entry = round(sweep_level, 2)
            if sweep_dir == 1:
                signal = "ENTER NOW BUY"
                sl = round(entry - cfg["sl_buffer"], 2)
                tp1 = round(entry + cfg["tp_min"], 2)
                tp2 = round(entry + cfg["tp_min"] * 2, 2)
                tp3 = round(entry + cfg["tp_min"] * 3, 2)
                reason = f"Sweep Low + ChoCH | {sma_note}"
            else:
                signal = "ENTER NOW SELL"
                sl = round(entry + cfg["sl_buffer"], 2)
                tp1 = round(entry - cfg["tp_min"], 2)
                tp2 = round(entry - cfg["tp_min"] * 2, 2)
                tp3 = round(entry - cfg["tp_min"] * 3, 2)
                reason = f"Sweep High + ChoCH | {sma_note}"
            conf = 78
            step = "ENTER NOW"
            ict = f"Sweep + ChoCH | {sma_note}"
    elif sweep_dir != 0:
        signal = "WAIT"
        trigger = f"Sweep {'Low' if sweep_dir==1 else 'High'} - Waiting TAP"
        reason = f"Swept {'Low' if sweep_dir==1 else 'High'} {sweep_level:.2f} but no TAP yet. {sma_note} | {tap_note}"
        conf = 60
        step = "WATCH TAP"
        ict = f"Sweep {sweep_level:.2f} | {sma_note}"

    # ===== V10.1 NEW: SIGNAL EXPIRY CHECK =====
    if entry is not None and ("SNIPER" in signal or "ENTER NOW" in signal):
        distance = abs(price - entry)
        if distance > max_dist:
            signal = "WAIT"
            trigger = "SIGNAL EXPIRED - DO NOT CHASE"
            reason = f"Signal was Entry {entry:.2f} but live price is now {price:.2f} - moved {distance:.2f} away (max {max_dist:.2f}). Move already happened. WAIT for next sweep. Old signal: {trigger}"
            conf = 30
            step = "WAIT - EXPIRED"
            ict = f"EXPIRED: Entry {entry:.2f} vs Price {price:.2f} | {sma_note}"
            entry = sl = tp1 = tp2 = tp3 = None

    return {
        "pair": pair, "price": round(price, 2), "bias": bias, "signal": signal,
        "type": "SNIPER" if "SNIPER" in signal else ("M30" if "ENTER" in signal else "WAIT"),
        "trigger": trigger, "reason": reason, "conf": conf, "step": step,
        "ict": ict, "msnr": msnr, "orderflow": orderflow,
        "min_entry": entry, "max_entry": entry, "entry_level": entry,
        "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3,
        "m30_signal": signal, "m30_entry": entry, "m30_sl": sl, "m30_tp1": tp1, "m30_tp2": tp2, "m30_tp3": tp3,
    }
