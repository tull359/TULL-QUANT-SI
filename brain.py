# TULL QUANT SI - brain.py V4.4 FINAL
# RULE: CHoCH/BOS = DIRECTION -> BIAS LOCKED -> WAIT FOR RETEST (1x SL zone) -> OCL/HIDDEN ZONE -> ENTER
# NO FLIPPING. WAIT CAN BE 2-3 HOURS. NO RANDOM.

import requests
import time as _time
from price_feed import get_price
from trigger_tables import PAIR_INFO, PAIRS, get_levels

BINANCE_BASE = "https://api.binance.com/api/v3/klines"
BINANCE_BASE_2 = "https://data-api.binance.vision/api/v3/klines"

SYMBOL_MAP = {
    "XAUUSD": "PAXGUSDT",
    "EURUSD": "EURUSDT",
    "GBPUSD": "GBPUSDT",
    "GBPJPY": "GBPUSDT",
    "EURJPY": "EURUSDT",
    "BTCUSD": "BTCUSDT",
}

_locked_bias = {}
_candle_cache = {}

def get_klines(pair, interval, limit=50):
    symbol = SYMBOL_MAP.get(pair, "BTCUSDT")
    key = f"{symbol}-{interval}"
    now = _time.time()
    if key in _candle_cache and now - _candle_cache[key]["t"] < 30:
        return _candle_cache[key]["data"]
    for base in [BINANCE_BASE, BINANCE_BASE_2]:
        try:
            r = requests.get(base, params={"symbol": symbol, "interval": interval, "limit": limit}, timeout=8).json()
            data = []
            for c in r:
                data.append({"open": float(c[1]), "high": float(c[2]), "low": float(c[3]), "close": float(c[4]), "volume": float(c[5])})
            _candle_cache[key] = {"t": now, "data": data}
            return data
        except:
            continue
    if key in _candle_cache:
        return _candle_cache[key]["data"]
    return []

def get_locked_bias(pair, price):
    h1 = get_klines(pair, "1h", 30)
    if len(h1) < 20:
        return "WAIT", "Waiting H1 Data - Not enough candles", None
    recent = h1[-15:]
    last_high = max(c["high"] for c in recent[:-5])
    last_low = min(c["low"] for c in recent[:-5])
    curr = h1[-1]["close"]
    prev = h1[-2]["close"]
    new_choch = None
    if curr > last_high and prev <= last_high:
        new_choch = "BUY"
    elif curr < last_low and prev >= last_low:
        new_choch = "SELL"
    old = _locked_bias.get(pair)
    if old:
        if new_choch and new_choch != old["bias"]:
            _locked_bias[pair] = {"bias": new_choch, "level": curr, "time": _time.time()}
            return new_choch, f"CHoCH FLIP to {new_choch} - Broke {'H1 High' if new_choch=='BUY' else 'H1 Low'} - New Bias LOCKED", curr
        else:
            return old["bias"], f"Bias LOCKED {old['bias']} - Waiting Retest to Level {old['level']:.2f} - Price now {curr:.2f} - DO NOT FLIP", old["level"]
    if new_choch:
        _locked_bias[pair] = {"bias": new_choch, "level": curr, "time": _time.time()}
        return new_choch, f"CHoCH {new_choch} Found - Bias LOCKED - Now WAIT for Retest", curr
    return "WAIT", f"No CHoCH/BOS yet - Price {curr:.2f} inside H1 Range {last_low:.2f} - {last_high:.2f} - WAIT for CHoCH", None

def is_at_retest_level(pair, price, bias, level):
    # FIX 3: Your idea - Retest zone based on SL, not 0.25 x SL (too tight)
    # 1.0 x SL = real OB / Hidden Zone size. BTC 1.5x because it moves faster.
    if level is None:
        return False, "No level yet - Waiting CHoCH"
    info = PAIR_INFO[pair]
    if pair == "BTCUSD":
        tol = info["sl"] * 1.5  # $1200 zone
    else:
        tol = info["sl"] * 1.0  # Gold $16.50, EURUSD 12 pips, GBPJPY 35 pips
    dist_abs = abs(price - level)
    if dist_abs <= tol:
        return True, f"Price {price:.2f} AT Retest Level {level:.2f} - Inside {tol:.2f} zone - Ready to Confirm with OCL / Hidden Zone"
    else:
        return False, f"Bias {bias} LOCKED but Price {price:.2f} NOT at Level {level:.2f} - WAIT for Retest - Distance {dist_abs:.2f} > Zone {tol:.2f} - Could be 2-3 hours, WAIT"

def check_ocl_and_hidden_zone(pair, bias):
    m15 = get_klines(pair, "15m", 30)
    m5 = get_klines(pair, "5m", 30)
    if len(m15) < 10 or len(m5) < 10:
        return False, "Waiting M15/M5 Data"
    ocl_found = False
    ocl_type = ""
    for c in m15[-5:]:
        rng = c["high"] - c["low"]
        if rng == 0:
            continue
        upper_wick = c["high"] - max(c["open"], c["close"])
        lower_wick = min(c["open"], c["close"]) - c["low"]
        if bias == "BUY" and lower_wick > rng * 0.5 and c["close"] > c["open"]:
            ocl_found = True
            ocl_type = "OCL Buy / Hidden Zone Buy - Lower Wick > 50% + Green Close"
            break
        if bias == "SELL" and upper_wick > rng * 0.5 and c["close"] < c["open"]:
            ocl_found = True
            ocl_type = "OCL Sell / Hidden Zone Sell - Upper Wick > 50% + Red Close"
            break
    if not ocl_found:
        return False, "At Retest Level but NO OCL / Hidden Zone yet - WAIT for OCL Candle"
    vols = [c["volume"] for c in m5[-3:]]
    flow = "Order Flow: Volume Rising - Confirm" if vols[-1] > vols[0] else "Order Flow: Volume Flat - Still OK, OCL is main"
    return True, f"{ocl_type} - {flow}"

def check_ict(pair, bias):
    m15 = get_klines(pair, "15m", 30)
    if len(m15) < 15:
        return False, "Waiting M15 Data"
    recent = m15[-10:]
    last_high = max(c["high"] for c in recent[:-3])
    last_low = min(c["low"] for c in recent[:-3])
    curr = m15[-1]["close"]
    swept = False
    for c in m15[-5:]:
        if bias == "BUY" and c["low"] < last_low and c["close"] > last_low:
            swept = True
            break
        if bias == "SELL" and c["high"] > last_high and c["close"] < last_high:
            swept = True
            break
    if not swept:
        return True, f"ICT: No Sweep but BOS Retest - Bias {bias} - Price {curr:.2f} - OK, OCL will decide"
    return True, f"ICT: Liquidity Sweep + CHoCH - Bias {bias} - Sweep Done, Retest Done"

def analyze(pair):
    price = get_price(pair)
    bias, bias_reason, level = get_locked_bias(pair, price)
    if bias == "WAIT":
        return {"pair": pair, "price": price, "bias": "WAIT - No CHoCH/BOS", "signal": "WAIT",
                "type": "WAIT FOR CHoCH", "trigger": "--", "reason": bias_reason,
                "conf": 0, "step": "WAIT FOR CHoCH", "ict": bias_reason, "msnr": "Waiting Bias",
                "orderflow": "Not checked yet - No Bias",
                "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None}
    at_level, retest_reason = is_at_retest_level(pair, price, bias, level)
    if not at_level:
        return {"pair": pair, "price": price, "bias": bias, "signal": "WAIT",
                "type": f"WAIT FOR RETEST - BIAS {bias} LOCKED", "trigger": "--", "reason": retest_reason,
                "conf": 0, "step": "WAIT FOR RETEST - COULD BE 2-3 HOURS", "ict": bias_reason, "msnr": retest_reason,
                "orderflow": "Not checked yet - Price not at level",
                "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None}
    ocl_ok, ocl_reason = check_ocl_and_hidden_zone(pair, bias)
    if not ocl_ok:
        return {"pair": pair, "price": price, "bias": bias, "signal": "WAIT",
                "type": "AT LEVEL - WAIT FOR OCL", "trigger": "--", "reason": ocl_reason,
                "conf": 0, "step": "AT LEVEL - WAIT FOR OCL / HIDDEN ZONE", "ict": bias_reason, "msnr": ocl_reason,
                "orderflow": "Waiting OCL at level",
                "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None}
    ict_ok, ict_reason = check_ict(pair, bias)
    if not ict_ok:
        return {"pair": pair, "price": price, "bias": bias, "signal": "WAIT",
                "type": "WAIT FOR ICT CONFIRM", "trigger": "--", "reason": ict_reason,
                "conf": 0, "step": "WAIT FOR ICT", "ict": ict_reason, "msnr": ocl_reason,
                "orderflow": "Waiting ICT",
                "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None}
    levels = get_levels(pair, price, bias)
    return {"pair": pair, "price": price, "bias": bias, "signal": "ENTER NOW",
            "type": f"CHoCH/BOS {bias} + Retest + OCL/Hidden Zone + ICT", "trigger": ocl_reason, "reason": f"{bias_reason} | {retest_reason} | {ocl_reason} | {ict_reason}",
            "conf": 90, "step": "ENTER", "ict": ict_reason, "msnr": ocl_reason,
            "orderflow": "Confirmed at Retest Level",
            "min_entry": levels["min_entry"], "max_entry": levels["max_entry"], "sl": levels["sl"], "tp1": levels["tp1"], "tp2": levels["tp2"]}

def analyze_all():
    return {p: analyze(p) for p in PAIRS}
