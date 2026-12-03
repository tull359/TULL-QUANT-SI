# TULL QUANT SI - brain.py V10 - ICT + M30 SNIPER + SMA FILTER + GOLD + BTC
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
from trigger_tables import PAIRS, YF_TICKERS

# Config per pair
CONFIG = {
    "XAUUSD": {"sl_buffer": 8.0, "tp_min": 12.0, "decimals": 2},
    "BTCUSD": {"sl_buffer": 150.0, "tp_min": 300.0, "decimals": 2},
}

def fetch_candles(pair, interval="30m", days=5):
    ticker = YF_TICKERS.get(pair, "GC=F")
    end = datetime.now()
    start = end - timedelta(days=days)
    try:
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
        print(f"Fetch error {pair}: {e}")
        return []

# ===== YOUR SMA CODE - AS FILTER ONLY =====
def get_sma_filter(candles, short=20, long=50):
    """From your ENB code: SMA 20/50 crossover. Used as FILTER, not entry."""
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
    """Sweep Low = BUY, Sweep High = SELL. Both directions."""
    if len(candles) < 5:
        return 0, None
    last = candles[-1]
    prev = candles[-2]
    # Sweep Low: wick below prev low, close back above
    if last["low"] < prev["low"] and last["close"] > prev["low"]:
        return 1, prev["low"]
    # Sweep High: wick above prev high, close back below
    if last["high"] > prev["high"] and last["close"] < prev["high"]:
        return -1, prev["high"]
    return 0, None

def detect_tap_absorption(candles, direction, level):
    """TAP = price taps old high/low. ABSORPTION = wick + close back inside + volume spike"""
    if len(candles) < 3 or level is None:
        return False, "No Tap"
    last = candles[-1]
    prev = candles[-2]
    avg_vol = sum(c["volume"] for c in candles[-20:]) / 20 if len(candles) >= 20 else last["volume"]
    vol_spike = last["volume"] > avg_vol * 1.2
    if direction == 1:  # BUY - tapped old low
        tapped = last["low"] <= level + 2 and last["close"] > level
        wick = (min(last["open"], last["close"]) - last["low"]) > (last["high"] - last["low"]) * 0.4
        if tapped and wick:
            return True, f"TAP Low {level:.2f} + Absorption {'+ Vol Spike' if vol_spike else ''}"
    if direction == -1:  # SELL - tapped old high
        tapped = last["high"] >= level - 2 and last["close"] < level
        wick = (last["high"] - max(last["open"], last["close"])) > (last["high"] - last["low"]) * 0.4
        if tapped and wick:
            return True, f"TAP High {level:.2f} + Absorption {'+ Vol Spike' if vol_spike else ''}"
    return False, "No Tap"

def detect_choch(candles, direction):
    """ChoCH confirmation"""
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
    candles = fetch_candles(pair, "30m", 5)
    if not candles:
        return {"pair": pair, "price": 0, "bias": "WAIT", "signal": "WAIT", "type": "--", "trigger": "--",
                "reason": "No data - check yfinance / internet", "conf": 0, "step": "GET READY",
                "ict": "No data", "msnr": "No data", "orderflow": "No data",
                "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None, "tp3": None,
                "m30_signal": "WAIT", "m30_entry": None, "m30_sl": None, "m30_tp1": None, "m30_tp2": None, "m30_tp3": None,
                "entry_level": None}

    price = candles[-1]["close"]
    # 1. SMA FILTER (from your code)
    sma_dir, sma_note = get_sma_filter(candles, 20, 50)
    # 2. SWEEP (both directions)
    sweep_dir, sweep_level = detect_sweep(candles)
    # 3. TAP + ABSORPTION
    tap_ok, tap_note = detect_tap_absorption(candles, sweep_dir, sweep_level) if sweep_dir != 0 else (False, "No Sweep")
    # 4. ChoCH
    choch_ok = detect_choch(candles, sweep_dir) if sweep_dir != 0 else False

    # Default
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

    # ===== SNIPER LOGIC + SMA FILTER =====
    if sweep_dir != 0 and tap_ok:
        # SMA FILTER CHECK: If SMA says opposite, BLOCK SNIPER
        if sma_dir != 0 and sma_dir != sweep_dir:
            signal = "WAIT"
            trigger = "SMA FILTER BLOCK"
            reason = f"Sweep {'Low' if sweep_dir==1 else 'High'} + TAP found BUT SMA blocks it. {sma_note} | TAP: {tap_note} | Waiting for SMA to align."
            conf = 55
            step = "SMA BLOCKS - WAIT"
            ict = f"Sweep {'Low' if sweep_dir==1 else 'High'} at {sweep_level:.2f} | BLOCKED by SMA"
        else:
            # SMA ALLOWS -> SNIPER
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
        # Sweep + ChoCH but no TAP = ENTER NOW (slightly lower conf)
        if sma_dir == 0 or sma_dir == sweep_dir:
            signal = "ENTER NOW"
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

    return {
        "pair": pair, "price": round(price, 2), "bias": bias, "signal": signal,
        "type": "SNIPER" if "SNIPER" in signal else ("M30" if "ENTER" in signal else "WAIT"),
        "trigger": trigger, "reason": reason, "conf": conf, "step": step,
        "ict": ict, "msnr": msnr, "orderflow": orderflow,
        "min_entry": entry, "max_entry": entry, "entry_level": entry,
        "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3,
        "m30_signal": signal, "m30_entry": entry, "m30_sl": sl, "m30_tp1": tp1, "m30_tp2": tp2, "m30_tp3": tp3,
    }
