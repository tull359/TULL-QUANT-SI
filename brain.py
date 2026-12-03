# TULL QUANT SI - brain.py - ICT + SMC V6 - MAJOR + MINOR + SCOUT IN ONE BOX
# MAJOR: D1 Bias > H4 Sweep > H1 OB / M15 Entry
# MINOR: H4 Bias > H1 Sweep > M15 OB / M5 Entry
# SCOUT: H1 Bias > M15 Sweep > M5 ChoCH / M1 Entry - FAST SCALP
# SMC ENTER: ChoCH (close) + FVG 50% + OB Score (BOS xxx, Momentum xxx, Liquidity xxx, Imbalance xx, Sweep xx, Inducement x)
import requests
from price_feed import get_price

PAIR_INFO = {
    "XAUUSD": {"pip": 0.1, "decimals": 2},
    "GBPUSD": {"pip": 0.0001, "decimals": 5},
    "EURUSD": {"pip": 0.0001, "decimals": 5},
    "GBPJPY": {"pip": 0.01, "decimals": 3},
    "EURJPY": {"pip": 0.01, "decimals": 3},
    "USDJPY": {"pip": 0.01, "decimals": 3},
    "BTCUSD": {"pip": 1.0, "decimals": 2},
}
YAHOO_MAP = {"XAUUSD": "GC=F", "GBPUSD": "GBPUSD=X", "EURUSD": "EURUSD=X", "GBPJPY": "GBPJPY=X", "EURJPY": "EURJPY=X", "USDJPY": "USDJPY=X", "BTCUSD": "BTC-USD"}
YAHOO_FALLBACK = {"XAUUSD": ["GC=F", "XAUUSD=X", "PAXG-USD"], "BTCUSD": ["BTC-USD"], "GBPUSD": ["GBPUSD=X"], "EURUSD": ["EURUSD=X"], "GBPJPY": ["GBPJPY=X"], "EURJPY": ["EURJPY=X"], "USDJPY": ["USDJPY=X"]}

def get_klines(pair, interval, limit=50):
    syms = YAHOO_FALLBACK.get(pair, [YAHOO_MAP[pair]])
    range_map = {"1d": "1mo", "4h": "5d", "1h": "5d", "15m": "1d", "5m": "1d", "1m": "1d"}
    interval_map = {"1d": "1d", "4h": "60m", "1h": "60m", "15m": "15m", "5m": "5m", "1m": "1m"}
    for sym in syms:
        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={range_map.get(interval,'5d')}&interval={interval_map.get(interval,'60m')}"
            r = requests.get(url, timeout=12, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200:
                d = r.json()["chart"]["result"][0]
                q = d["indicators"]["quote"][0]
                out = []
                for i in range(len(q["close"])):
                    if q["close"][i] is None:
                        continue
                    out.append({"open": float(q["open"][i]), "high": float(q["high"][i]), "low": float(q["low"][i]), "close": float(q["close"][i]), "volume": float(q["volume"][i] or 0)})
                if len(out) >= 10:
                    return out[-limit:]
        except Exception as e:
            print(f"KLINES FAIL {pair} {sym} {interval}: {e}", flush=True)
            continue
    return []

def get_bias(candles):
    if len(candles) < 3:
        return None, "No candles"
    last = candles[-1]
    prev = candles[-2]
    if last["close"] > last["open"] and last["close"] > prev["close"]:
        return 1, "Bullish Bias"
    if last["close"] < last["open"] and last["close"] < prev["close"]:
        return -1, "Bearish Bias"
    if prev["close"] < prev["open"] and last["close"] > last["open"] and last["close"] > prev["open"]:
        return 1, "Bullish Reversal"
    if prev["close"] > prev["open"] and last["close"] < last["open"] and last["close"] < prev["open"]:
        return -1, "Bearish Reversal"
    if candles[-1]["close"] > candles[-3]["close"] and candles[-1]["close"] > candles[-1]["open"]:
        return 1, "Bullish Bias (trend)"
    if candles[-1]["close"] < candles[-3]["close"] and candles[-1]["close"] < candles[-1]["open"]:
        return -1, "Bearish Bias (trend)"
    return None, "Consolidation - No clear bias"

def detect_sweep(candles, lookback=20):
    if len(candles) < lookback + 2:
        return None
    prev_high = max(c["high"] for c in candles[-lookback-1:-1])
    prev_low = min(c["low"] for c in candles[-lookback-1:-1])
    last = candles[-1]
    if last["high"] > prev_high and last["close"] < prev_high:
        return {"type": "SWEEP_HIGH", "direction": -1, "swept_level": prev_high}
    if last["low"] < prev_low and last["close"] > prev_low:
        return {"type": "SWEEP_LOW", "direction": 1, "swept_level": prev_low}
    return None

def detect_choch(candles, direction):
    if len(candles) < 5:
        return False, "No ChoCH - not enough candles"
    last = candles[-1]
    prev_high = max(c["high"] for c in candles[-5:-1])
    prev_low = min(c["low"] for c in candles[-5:-1])
    if direction == 1 and last["close"] > prev_high:
        return True, f"ChoCH Bullish - Close above {prev_high:.2f}"
    if direction == -1 and last["close"] < prev_low:
        return True, f"ChoCH Bearish - Close below {prev_low:.2f}"
    return False, f"No ChoCH yet - need close above {prev_high:.2f} / below {prev_low:.2f}"

def detect_fvg(candles, direction):
    if len(candles) < 3:
        return None
    c1, c2, c3 = candles[-3], candles[-2], candles[-1]
    if direction == 1 and c1["high"] < c3["low"]:
        gap_low, gap_high = c1["high"], c3["low"]
        mid = (gap_low + gap_high) / 2
        return {"fvg_low": gap_low, "fvg_high": gap_high, "fvg_50": mid, "note": f"FVG Bullish {gap_low:.2f}-{gap_high:.2f} 50% {mid:.2f}"}
    if direction == -1 and c1["low"] > c3["high"]:
        gap_high, gap_low = c1["low"], c3["high"]
        mid = (gap_low + gap_high) / 2
        return {"fvg_low": gap_low, "fvg_high": gap_high, "fvg_50": mid, "note": f"FVG Bearish {gap_low:.2f}-{gap_high:.2f} 50% {mid:.2f}"}
    return None

def find_order_block(candles, direction):
    if len(candles) < 5:
        return None
    for i in range(len(candles)-1, 1, -1):
        c = candles[i]
        body = abs(c["close"] - c["open"])
        rng = max(c["high"] - c["low"], 0.00001)
        is_disp = False
        if direction == 1 and c["close"] > c["open"] and body / rng > 0.6:
            is_disp = True
        if direction == -1 and c["close"] < c["open"] and body / rng > 0.6:
            is_disp = True
        if is_disp:
            ob = candles[i-1]
            return {"ob_low": min(ob["low"], c["low"]), "ob_high": max(ob["high"], c["high"]), "ob_candle": ob, "disp_candle": c, "has_momentum": True}
    last3 = candles[-3:]
    return {"ob_low": min(c["low"] for c in last3), "ob_high": max(c["high"] for c in last3), "ob_candle": last3[0], "disp_candle": last3[-1], "has_momentum": False}

def score_ob(ob, fvg, choch_ok, sweep):
    score = 0
    details = []
    if choch_ok:
        score += 3
        details.append("BOS/ChoCH +3")
    if ob.get("has_momentum"):
        score += 3
        details.append("Momentum +3")
    if sweep:
        score += 3
        details.append("Liquidity Sweep +3")
    if fvg:
        score += 2
        details.append("Imbalance/FVG +2")
    if sweep and choch_ok:
        score += 1
        details.append("Inducement +1")
    return score, " | ".join(details)

def analyze(pair):
    price = get_price(pair)
    info = PAIR_INFO.get(pair, {"pip": 0.0001, "decimals": 5})
    pip = info["pip"]
    decimals = info["decimals"]
    def empty_result(extra={}):
        base = {"pair": pair, "price": price, "bias": "WAIT", "bias_display": "Waiting", "signal": "WAIT", "signal_display": "WAIT", "type": "WAITING", "trigger": "--", "trigger_display": "--", "reason": "Waiting", "conf": 0, "step": "WAIT", "ict": "Waiting", "smc": "Waiting", "choch": "--", "fvg": "--", "ob_score": 0, "msnr": "--", "msnr_display": "--", "orderflow": "ICT+SMC", "orderflow_status": "WAIT", "delta": "0", "cvd": "0", "imb": "1.0", "footprint": {}, "min_entry": None, "max_entry": None, "entry_level": None, "sl": None, "tp1": None, "tp2": None}
        base.update(extra)
        return base
    if not price or price == 0:
        return empty_result({"reason": "No price"})
    daily = get_klines(pair, "1d", 30)
    h4 = get_klines(pair, "4h", 30)
    h1 = get_klines(pair, "1h", 30)
    m15 = get_klines(pair, "15m", 50)
    m5 = get_klines(pair, "5m", 50)
    m1 = get_klines(pair, "1m", 50)
    if not daily or not h4 or not m15:
        return empty_result({"reason": "Waiting Daily/H4/15m candles"})
    d1_bias, d1_label = get_bias(daily)
    h4_bias, h4_label = get_bias(h4)
    h1_bias, h1_label = get_bias(h1)

    def build(mode, bias_dir, bias_label, sweep, ob_candles, exec_candles, exec_label, choch_candles=None):
        direction = bias_dir
        bias = "BULLISH" if direction == 1 else "BEARISH"
        ob = find_order_block(ob_candles, direction)
        zone_low = round(ob["ob_low"], decimals)
        zone_high = round(ob["ob_high"], decimals)
        # For SCOUT: ChoCH on M5, Entry on M1. For others, ChoCH + Entry on same TF
        choch_src = choch_candles if choch_candles is not None else exec_candles
        choch_ok, choch_note = detect_choch(choch_src, direction)
        fvg = detect_fvg(exec_candles, direction)
        fvg_note = fvg["note"] if fvg else "No FVG yet"
        if fvg:
            entry = round(fvg["fvg_50"], decimals)
        else:
            entry = round((zone_low + zone_high) / 2, decimals)
        ob_score, ob_details = score_ob(ob, fvg, choch_ok, sweep)
        if direction == 1:
            sl = round(zone_low - 10 * pip, decimals)
            risk = max(entry - sl, pip)
            tp1 = round(entry + risk * 2, decimals)
            tp2 = round(entry + risk * 3, decimals)
        else:
            sl = round(zone_high + 10 * pip, decimals)
            risk = max(sl - entry, pip)
            tp1 = round(entry - risk * 2, decimals)
            tp2 = round(entry - risk * 3, decimals)
        if choch_ok and ob_score >= 6:
            signal = "SMC ENTER"
            conf = 82 if fvg else 76
            reason = f"{mode} {bias_label} | {sweep['type']} | OB {zone_low}-{zone_high} Score {ob_score}/12 [{ob_details}] | {exec_label} {choch_note} | {fvg_note} | Entry FVG 50% {entry}"
        elif choch_ok:
            signal = "SMC ENTER"
            conf = 68
            reason = f"{mode} {bias_label} | {sweep['type']} | OB {zone_low}-{zone_high} Score {ob_score}/12 | {choch_note} | {fvg_note}"
        else:
            signal = "WAIT - ChoCH"
            conf = 55
            reason = f"{mode} {bias_label} | {sweep['type']} | OB {zone_low}-{zone_high} Score {ob_score}/12 | Waiting {exec_label} ChoCH | {fvg_note}"
        return {"pair": pair, "price": price, "bias": bias, "bias_display": bias, "signal": signal, "signal_display": signal, "type": f"{mode} ICT+SMC", "trigger": f"{'BUY' if direction==1 else 'SELL'} at {entry}", "trigger_display": f"{'BUY' if direction==1 else 'SELL'} at {entry}", "reason": reason, "conf": conf, "step": signal, "ict": f"{mode} {bias_label} | {sweep['type']} | OB {zone_low}-{zone_high}", "smc": f"Score {ob_score}/12 | {choch_note} | {fvg_note}", "choch": choch_note, "fvg": fvg_note, "ob_score": ob_score, "msnr": f"OB {zone_low}-{zone_high} | Entry {entry}", "msnr_display": f"OB {zone_low}-{zone_high} | Entry {entry}", "orderflow": "ICT+SMC - No Orderflow", "orderflow_status": "BULLISH" if direction==1 else "BEARISH", "delta": "0", "cvd": "0", "imb": "1.0", "footprint": {}, "min_entry": zone_low, "max_entry": zone_high, "entry_level": entry, "sl": sl, "tp1": tp1, "tp2": tp2}

    # --- MAJOR: D1 > H4 Sweep > H1 OB > M15 Entry ---
    long_setup = None
    if d1_bias is not None:
        s = detect_sweep(h4)
        if s and s["direction"] == d1_bias:
            long_setup = build("MAJOR D1>H4>H1>M15", d1_bias, f"D1 {d1_label}", s, h1, m15, "M15")

    # --- MINOR: H4 > H1 Sweep > M15 OB > M5 Entry ---
    minor_setup = None
    minor_bias_dir = h4_bias
    minor_bias_label = f"H4 {h4_label}"
    if minor_bias_dir is None:
        minor_bias_dir = h1_bias
        minor_bias_label = f"H4 Consolidation -> H1 {h1_label} (Loose MINOR)"
    if minor_bias_dir is not None:
        s = detect_sweep(h1)
        if s and s["direction"] == minor_bias_dir:
            minor_setup = build("MINOR H4>H1>M15>M5", minor_bias_dir, minor_bias_label, s, m15, m5, "M5")
        elif s:
            minor_setup = build("MINOR H4>H1>M15>M5", s["direction"], f"H1 Sweep {s['type']}", s, m15, m5, "M5")

    # --- SCOUT: H1 Bias > M15 Sweep > M5 ChoCH > M1 Entry (FAST SCALP) ---
    scout_setup = None
    if h1_bias is not None and m1:
        s = detect_sweep(m15)
        if s and s["direction"] == h1_bias:
            # OB on M5, ChoCH on M5, Entry FVG on M1
            scout_setup = build("SCOUT H1>M15>M5>M1", h1_bias, f"H1 {h1_label}", s, m5, m1, "M1", choch_candles=m5)
        elif s:
            scout_setup = build("SCOUT H1>M15>M5>M1", s["direction"], f"M15 Sweep {s['type']}", s, m5, m1, "M1", choch_candles=m5)

    primary = long_setup or minor_setup or scout_setup
    if not primary:
        h4_high = max(c['high'] for c in h4)
        h4_low = min(c['low'] for c in h4)
        base = empty_result({"bias": "WAIT - No Sweep", "bias_display": f"D1 {d1_label}", "reason": f"No aligned sweep yet. D1: {d1_label} | H4: {h4_label} | Price {price} | Need Bias + Sweep same direction", "ict": f"D1 {d1_label} | H4 {h4_label}", "smc": "Waiting POI", "msnr": f"H4 High {h4_high:.2f} Low {h4_low:.2f}", "msnr_display": f"H4 High {h4_high:.2f} Low {h4_low:.2f}"})
        base["long"] = None
        base["minor"] = None
        base["scout"] = None
        base["long_signal"] = "WAIT"
        base["minor_signal"] = "WAIT"
        base["scout_signal"] = "WAIT"
        return base

    result = dict(primary)
    result["long"] = long_setup
    result["minor"] = minor_setup
    result["scout"] = scout_setup
    result["long_signal"] = long_setup["signal"] if long_setup else "WAIT - No Sweep"
    result["long_entry"] = long_setup["entry_level"] if long_setup else None
    result["long_bias"] = long_setup["bias"] if long_setup else f"D1 {d1_label}"
    result["long_conf"] = long_setup["conf"] if long_setup else 0
    result["long_reason"] = long_setup["reason"] if long_setup else "No MAJOR sweep yet"
    result["long_sl"] = long_setup["sl"] if long_setup else None
    result["long_tp1"] = long_setup["tp1"] if long_setup else None
    result["long_tp2"] = long_setup["tp2"] if long_setup else None
    result["long_min_entry"] = long_setup["min_entry"] if long_setup else None
    result["long_max_entry"] = long_setup["max_entry"] if long_setup else None
    result["minor_signal"] = minor_setup["signal"] if minor_setup else "WAIT - No Sweep"
    result["minor_entry"] = minor_setup["entry_level"] if minor_setup else None
    result["minor_bias"] = minor_setup["bias"] if minor_setup else f"H4 {h4_label}"
    result["minor_conf"] = minor_setup["conf"] if minor_setup else 0
    result["minor_reason"] = minor_setup["reason"] if minor_setup else "No MINOR sweep yet"
    result["minor_sl"] = minor_setup["sl"] if minor_setup else None
    result["minor_tp1"] = minor_setup["tp1"] if minor_setup else None
    result["minor_tp2"] = minor_setup["tp2"] if minor_setup else None
    result["minor_min_entry"] = minor_setup["min_entry"] if minor_setup else None
    result["minor_max_entry"] = minor_setup["max_entry"] if minor_setup else None
    result["scout_signal"] = scout_setup["signal"] if scout_setup else "WAIT - No Sweep"
    result["scout_entry"] = scout_setup["entry_level"] if scout_setup else None
    result["scout_bias"] = scout_setup["bias"] if scout_setup else f"H1 {h1_label}"
    result["scout_conf"] = scout_setup["conf"] if scout_setup else 0
    result["scout_reason"] = scout_setup["reason"] if scout_setup else "No SCOUT sweep yet"
    result["scout_sl"] = scout_setup["sl"] if scout_setup else None
    result["scout_tp1"] = scout_setup["tp1"] if scout_setup else None
    result["scout_tp2"] = scout_setup["tp2"] if scout_setup else None
    result["scout_min_entry"] = scout_setup["min_entry"] if scout_setup else None
    result["scout_max_entry"] = scout_setup["max_entry"] if scout_setup else None
    return result
