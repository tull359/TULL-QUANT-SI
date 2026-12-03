# TULL QUANT SI - brain.py V9 - M30 SIGNAL + SNIPER + FOOTPRINT PROXY
# VICKY MODE: D1/H4 Bias > H1 Sweep/Tap > M30 ChoCH + FVG > Enter
# MAJOR: D1 > H4 Sweep > H1 OB > M15 Entry
# M30 SIGNAL (MAIN): H4 > H1 Sweep/Tap > M30 ChoCH > Enter - VICKY
# MINOR: H4 > H1 Sweep > M15 OB > M5 Entry
# SCALP: H1 > M15 Sweep > M5 ChoCH > M1 Entry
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
    range_map = {"1d": "1mo", "4h": "5d", "1h": "5d", "30m": "5d", "15m": "1d", "5m": "1d", "1m": "1d"}
    interval_map = {"1d": "1d", "4h": "60m", "1h": "60m", "30m": "30m", "15m": "15m", "5m": "5m", "1m": "1m"}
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
    last, prev = candles[-1], candles[-2]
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
    return None, "Consolidation"

def detect_sweep(candles, lookback=20, remember=10):
    if len(candles) < lookback + 2:
        return None
    for idx in range(len(candles)-1, max(len(candles)-remember-1, lookback), -1):
        prev_high = max(c["high"] for c in candles[idx-lookback:idx])
        prev_low = min(c["low"] for c in candles[idx-lookback:idx])
        c = candles[idx]
        if c["high"] > prev_high and c["close"] < prev_high:
            return {"type": "SWEEP_HIGH", "direction": -1, "swept_level": prev_high, "age": len(candles)-1-idx, "sweep_candle": c}
        if c["low"] < prev_low and c["close"] > prev_low:
            return {"type": "SWEEP_LOW", "direction": 1, "swept_level": prev_low, "age": len(candles)-1-idx, "sweep_candle": c}
    return None

def detect_tap_absorption(candles, direction):
    if len(candles) < 5:
        return False, 0, "No tap"
    last = candles[-1]
    prev_high = max(c["high"] for c in candles[-21:-1])
    prev_low = min(c["low"] for c in candles[-21:-1])
    if direction == -1:
        dist = abs(last["high"] - prev_high) / max(prev_high, 1) * 100
        wick = last["high"] - max(last["open"], last["close"])
        rng = max(last["high"] - last["low"], 0.00001)
        wick_ratio = wick / rng
        if (dist < 0.20 or last["high"] > prev_high) and last["close"] < prev_high and wick_ratio > 0.45:
            return True, prev_high, f"TAP+ABSORPTION at {prev_high:.2f} Wick {wick_ratio*100:.0f}% - Sellers absorbed buyers"
        if (dist < 0.20 or last["high"] > prev_high) and last["close"] < prev_high:
            return True, prev_high, f"TAP of Old High {prev_high:.2f} - Rejected"
    if direction == 1:
        dist = abs(last["low"] - prev_low) / max(prev_low, 1) * 100
        wick = min(last["open"], last["close"]) - last["low"]
        rng = max(last["high"] - last["low"], 0.00001)
        wick_ratio = wick / rng
        if (dist < 0.20 or last["low"] < prev_low) and last["close"] > prev_low and wick_ratio > 0.45:
            return True, prev_low, f"TAP+ABSORPTION at {prev_low:.2f} Wick {wick_ratio*100:.0f}% - Buyers absorbed sellers"
        if (dist < 0.20 or last["low"] < prev_low) and last["close"] > prev_low:
            return True, prev_low, f"TAP of Old Low {prev_low:.2f} - Rejected"
    return False, 0, "No tap yet"

def detect_choch(candles, direction):
    if len(candles) < 5:
        return False, "No ChoCH"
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
        return {"fvg_low": c1["high"], "fvg_high": c3["low"], "fvg_50": (c1["high"]+c3["low"])/2, "note": f"FVG Bullish {c1['high']:.2f}-{c3['low']:.2f}"}
    if direction == -1 and c1["low"] > c3["high"]:
        return {"fvg_low": c3["high"], "fvg_high": c1["low"], "fvg_50": (c3["high"]+c1["low"])/2, "note": f"FVG Bearish {c3['high']:.2f}-{c1['low']:.2f}"}
    return None

def find_order_block(candles, direction):
    if len(candles) < 5:
        return None
    for i in range(len(candles)-1, 1, -1):
        c = candles[i]
        body = abs(c["close"] - c["open"])
        rng = max(c["high"] - c["low"], 0.00001)
        if direction == 1 and c["close"] > c["open"] and body/rng > 0.6:
            ob = candles[i-1]
            return {"ob_low": min(ob["low"], c["low"]), "ob_high": max(ob["high"], c["high"]), "has_momentum": True}
        if direction == -1 and c["close"] < c["open"] and body/rng > 0.6:
            ob = candles[i-1]
            return {"ob_low": min(ob["low"], c["low"]), "ob_high": max(ob["high"], c["high"]), "has_momentum": True}
    last3 = candles[-3:]
    return {"ob_low": min(c["low"] for c in last3), "ob_high": max(c["high"] for c in last3), "has_momentum": False}

def score_ob(ob, fvg, choch_ok, sweep):
    score, details = 0, []
    if choch_ok:
        score += 3; details.append("ChoCH +3")
    if ob.get("has_momentum"):
        score += 3; details.append("Momentum +3")
    if sweep:
        score += 3; details.append("Sweep +3")
    if fvg:
        score += 2; details.append("FVG +2")
    if sweep and choch_ok:
        score += 1; details.append("Inducement +1")
    return score, " | ".join(details)

def analyze(pair):
    price = get_price(pair)
    info = PAIR_INFO.get(pair, {"pip": 0.0001, "decimals": 5})
    pip, decimals = info["pip"], info["decimals"]
    if pair == "XAUUSD":
        sl_buffer = 8.0; tp_min_dist = 12.0
    elif pair == "BTCUSD":
        sl_buffer = 150.0; tp_min_dist = 300.0
    elif "JPY" in pair:
        sl_buffer = 0.25; tp_min_dist = 0.40
    else:
        sl_buffer = 0.0015; tp_min_dist = 0.0025

    def empty_result(extra={}):
        base = {"pair": pair, "price": price, "bias": "WAIT", "signal": "WAIT", "type": "WAITING", "trigger": "--", "reason": "Waiting", "conf": 0, "step": "WAIT", "ict": "Waiting", "smc": "Waiting", "choch": "--", "fvg": "--", "ob_score": 0, "msnr": "--", "orderflow": "ICT+SMC", "min_entry": None, "max_entry": None, "entry_level": None, "sl": None, "tp1": None, "tp2": None, "tp3": None}
        base.update(extra)
        return base
    if not price or price == 0:
        return empty_result({"reason": "No price"})
    daily = get_klines(pair, "1d", 30)
    h4 = get_klines(pair, "4h", 30)
    h1 = get_klines(pair, "1h", 30)
    m30 = get_klines(pair, "30m", 50)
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
        choch_src = choch_candles if choch_candles is not None else exec_candles
        choch_ok, choch_note = detect_choch(choch_src, direction)
        fvg = detect_fvg(exec_candles, direction)
        fvg_note = fvg["note"] if fvg else "No FVG yet"
        tap_ok, tap_level, tap_note = detect_tap_absorption(ob_candles, direction)
        if tap_ok:
            entry = round(tap_level, decimals)
        elif fvg:
            entry = round(fvg["fvg_50"], decimals)
        else:
            entry = round((zone_low + zone_high) / 2, decimals)
        ob_score, ob_details = score_ob(ob, fvg, choch_ok, sweep)
        if tap_ok:
            ob_score += 2; ob_details += " | TAP+ABSORPTION +2"
        if direction == 1:
            sl = round(zone_low - sl_buffer, decimals)
            risk = max(entry - sl, tp_min_dist * 0.5)
            tp1 = round(entry + max(risk * 1.5, tp_min_dist), decimals)
            tp2 = round(entry + max(risk * 2.5, tp_min_dist * 2), decimals)
            tp3 = round(entry + max(risk * 4, tp_min_dist * 3), decimals)
        else:
            sweep_lvl = sweep["swept_level"] if sweep else zone_high
            sl_top = max(zone_high, sweep_lvl, tap_level if tap_ok else 0)
            sl = round(sl_top + sl_buffer, decimals)
            risk = max(sl - entry, tp_min_dist * 0.5)
            tp1 = round(entry - max(risk * 1.5, tp_min_dist), decimals)
            tp2 = round(entry - max(risk * 2.5, tp_min_dist * 2), decimals)
            tp3 = round(entry - max(risk * 4, tp_min_dist * 3), decimals)
        if choch_ok and ob_score >= 6:
            signal = "SMC ENTER"; conf = 82 if fvg else 76
            reason = f"{mode} {bias_label} | {sweep['type'] if sweep else 'TAP'} | {tap_note} | OB {zone_low}-{zone_high} Score {ob_score}/14 [{ob_details}] | {exec_label} {choch_note} | {fvg_note} | Entry {entry} SL {sl} TP1 {tp1} TP2 {tp2} TP3 {tp3}"
        elif tap_ok and sweep:
            signal = "SNIPER SELL" if direction == -1 else "SNIPER BUY"; conf = 70
            reason = f"SNIPER {mode} {bias_label} | {sweep['type']} Age {sweep.get('age',0)} | {tap_note} | OB {zone_low}-{zone_high} Score {ob_score}/14 | Waiting ChoCH for CONFIRM, but SNIPER entry valid NOW | Entry {entry} SL {sl} TP1 {tp1} TP2 {tp2} TP3 {tp3}"
        elif tap_ok:
            signal = "SNIPER SELL" if direction == -1 else "SNIPER BUY"; conf = 65
            reason = f"SNIPER {mode} | {tap_note} | Entry {entry} SL {sl} TP1 {tp1} TP2 {tp2} TP3 {tp3}"
        elif choch_ok:
            signal = "SMC ENTER"; conf = 68
            reason = f"{mode} {bias_label} | {sweep['type'] if sweep else ''} | OB {zone_low}-{zone_high} Score {ob_score}/14 | {choch_note} | {fvg_note} | Entry {entry} SL {sl} TP1 {tp1} TP2 {tp2} TP3 {tp3}"
        else:
            signal = "WAIT - ChoCH"; conf = 55
            reason = f"{mode} {bias_label} | {sweep['type'] if sweep else 'No Sweep'} | OB {zone_low}-{zone_high} Score {ob_score}/14 | Waiting {exec_label} ChoCH | {fvg_note} | {tap_note} | Entry {entry} SL {sl} TP1 {tp1} TP2 {tp2}"
        return {"pair": pair, "price": price, "bias": bias, "signal": signal, "type": f"{mode} ICT+SMC", "trigger": f"{'BUY' if direction==1 else 'SELL'} at {entry}", "reason": reason, "conf": conf, "step": signal, "ict": f"{mode} {bias_label} | {sweep['type'] if sweep else 'TAP'} | {tap_note}", "smc": f"Score {ob_score}/14 | {choch_note} | {fvg_note}", "choch": choch_note, "fvg": fvg_note, "ob_score": ob_score, "msnr": f"OB {zone_low}-{zone_high} | Entry {entry} | TAP {tap_level}", "orderflow": f"FOOTPRINT PROXY: {tap_note}", "min_entry": zone_low, "max_entry": zone_high, "entry_level": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3}

    # MAJOR
    long_setup = None
    if d1_bias is not None:
        s = detect_sweep(h4)
        if s and s["direction"] == d1_bias:
            long_setup = build("MAJOR D1>H4>H1>M15", d1_bias, f"D1 {d1_label}", s, h1, m15, "M15")

    # M30 SIGNAL - VICKY MODE - MAIN
    m30_setup = None
    if h1_bias is not None:
        s30 = detect_sweep(h1)
        if not s30:
            s30 = detect_sweep(m30)
        if s30:
            m30_setup = build("M30 SIGNAL H4>H1>M30", s30["direction"], f"H1 {h1_label} | M30 Signal", s30, h1, m30, "M30")
        else:
            tap_ok30, tap_lvl30, tap_note30 = detect_tap_absorption(h1, h1_bias)
            if tap_ok30:
                fake30 = {"type": "TAP_HIGH" if h1_bias == -1 else "TAP_LOW", "direction": h1_bias, "swept_level": tap_lvl30, "age": 0}
                m30_setup = build("M30 SIGNAL H4>H1>M30", h1_bias, f"H1 {h1_label} | M30 Signal", fake30, h1, m30, "M30")

    # MINOR
    minor_setup = None
    minor_bias_dir = h4_bias if h4_bias is not None else h1_bias
    minor_bias_label = f"H4 {h4_label}" if h4_bias is not None else f"H1 {h1_label}"
    if minor_bias_dir is not None:
        s = detect_sweep(h1)
        if s:
            minor_setup = build("MINOR H4>H1>M15>M5", s["direction"] if s["direction"] != minor_bias_dir else minor_bias_dir, minor_bias_label, s, m15, m5, "M5")
        else:
            tap_ok, tap_lvl, tap_note = detect_tap_absorption(h1, minor_bias_dir)
            if tap_ok:
                fake_sweep = {"type": "TAP_HIGH" if minor_bias_dir == -1 else "TAP_LOW", "direction": minor_bias_dir, "swept_level": tap_lvl, "age": 0}
                minor_setup = build("MINOR H4>H1>M15>M5", minor_bias_dir, minor_bias_label, fake_sweep, m15, m5, "M5")

    # SCALP
    scalp_setup = None
    if h1_bias is not None and m1:
        s = detect_sweep(m15)
        if s:
            scalp_setup = build("SCALP H1>M15>M5>M1", s["direction"], f"H1 {h1_label}", s, m5, m1, "M1", choch_candles=m5)
        else:
            tap_ok, tap_lvl, tap_note = detect_tap_absorption(m15, h1_bias)
            if tap_ok:
                fake = {"type": "TAP_HIGH" if h1_bias == -1 else "TAP_LOW", "direction": h1_bias, "swept_level": tap_lvl, "age": 0}
                scalp_setup = build("SCALP H1>M15>M5>M1", h1_bias, f"H1 {h1_label}", fake, m5, m1, "M1", choch_candles=m5)

    primary = m30_setup or long_setup or minor_setup or scalp_setup
    if not primary:
        for dir_try, lbl in [(h1_bias, f"H1 {h1_label}"), (h4_bias, f"H4 {h4_label}")]:
            if dir_try is None:
                continue
            tap_ok, tap_lvl, tap_note = detect_tap_absorption(h1, dir_try)
            if tap_ok:
                fake = {"type": "TAP", "direction": dir_try, "swept_level": tap_lvl, "age": 0}
                primary = build("TAP ONLY", dir_try, lbl, fake, h1, m15, "M15")
                break
    if not primary:
        h4_high = max(c['high'] for c in h4); h4_low = min(c['low'] for c in h4)
        base = empty_result({"bias": "WAIT - No Sweep", "reason": f"No sweep/tap yet. D1: {d1_label} | H4: {h4_label} | Price {price} | Need Sweep/Tap", "ict": f"D1 {d1_label} | H4 {h4_label}", "msnr": f"H4 High {h4_high:.2f} Low {h4_low:.2f}"})
        base["long"] = None; base["minor"] = None; base["scalp"] = None; base["m30"] = None
        base["long_signal"] = "WAIT"; base["minor_signal"] = "WAIT"; base["scalp_signal"] = "WAIT"; base["m30_signal"] = "WAIT"
        return base
    result = dict(primary)
    result["long"] = long_setup; result["minor"] = minor_setup; result["scalp"] = scalp_setup; result["m30"] = m30_setup
    result["long_signal"] = long_setup["signal"] if long_setup else "WAIT - No Sweep"
    result["long_entry"] = long_setup["entry_level"] if long_setup else None; result["long_sl"] = long_setup["sl"] if long_setup else None; result["long_tp1"] = long_setup["tp1"] if long_setup else None; result["long_tp2"] = long_setup["tp2"] if long_setup else None; result["long_tp3"] = long_setup.get("tp3") if long_setup else None
    result["m30_signal"] = m30_setup["signal"] if m30_setup else "WAIT - No M30 Sweep"
    result["m30_entry"] = m30_setup["entry_level"] if m30_setup else None; result["m30_sl"] = m30_setup["sl"] if m30_setup else None; result["m30_tp1"] = m30_setup["tp1"] if m30_setup else None; result["m30_tp2"] = m30_setup["tp2"] if m30_setup else None; result["m30_tp3"] = m30_setup.get("tp3") if m30_setup else None; result["m30_reason"] = m30_setup["reason"] if m30_setup else "No M30 signal yet"
    result["minor_signal"] = minor_setup["signal"] if minor_setup else "WAIT - No Sweep"
    result["minor_entry"] = minor_setup["entry_level"] if minor_setup else None; result["minor_sl"] = minor_setup["sl"] if minor_setup else None; result["minor_tp1"] = minor_setup["tp1"] if minor_setup else None; result["minor_tp2"] = minor_setup["tp2"] if minor_setup else None; result["minor_tp3"] = minor_setup.get("tp3") if minor_setup else None
    result["scalp_signal"] = scalp_setup["signal"] if scalp_setup else "WAIT - No Sweep"
    result["scalp_entry"] = scalp_setup["entry_level"] if scalp_setup else None; result["scalp_sl"] = scalp_setup["sl"] if scalp_setup else None; result["scalp_tp1"] = scalp_setup["tp1"] if scalp_setup else None; result["scalp_tp2"] = scalp_setup["tp2"] if scalp_setup else None; result["scalp_tp3"] = scalp_setup.get("tp3") if scalp_setup else None
    return result
