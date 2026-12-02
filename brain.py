# TULL QUANT SI - brain.py - FIXED V2 - SIGNALS WITHOUT FOOTPRINT
# RULE: Sweep + OB = SIGNAL ALWAYS. Footprint only boosts confidence, never blocks.
import requests
from price_feed import get_price
from orderflow import get_wall_and_footprint_level, get_orderflow_summary

PAIR_INFO = {
    "XAUUSD": {"pip": 0.1, "decimals": 2},
    "GBPUSD": {"pip": 0.0001, "decimals": 5},
    "EURUSD": {"pip": 0.0001, "decimals": 5},
    "GBPJPY": {"pip": 0.01, "decimals": 3},
    "EURJPY": {"pip": 0.01, "decimals": 3},
    "USDJPY": {"pip": 0.01, "decimals": 3},
    "BTCUSD": {"pip": 1.0, "decimals": 2},
}

YAHOO_MAP = {
    "XAUUSD": "GC=F",
    "GBPUSD": "GBPUSD=X",
    "EURUSD": "EURUSD=X",
    "GBPJPY": "GBPJPY=X",
    "EURJPY": "EURJPY=X",
    "USDJPY": "USDJPY=X",
    "BTCUSD": "BTC-USD",
}

YAHOO_FALLBACK = {
    "XAUUSD": ["GC=F", "XAUUSD=X", "PAXG-USD"],
    "BTCUSD": ["BTC-USD"],
    "GBPUSD": ["GBPUSD=X"],
    "EURUSD": ["EURUSD=X"],
    "GBPJPY": ["GBPJPY=X"],
    "EURJPY": ["EURJPY=X"],
    "USDJPY": ["USDJPY=X"],
}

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

def detect_sweep(candles, lookback=20):
    if len(candles) < lookback + 2:
        return None
    prev_high = max(c["high"] for c in candles[-lookback-1:-1])
    prev_low = min(c["low"] for c in candles[-lookback-1:-1])
    last = candles[-1]
    if last["high"] > prev_high and last["close"] < prev_high:
        return {"type": "SWEEP_HIGH", "direction": -1, "swept_level": prev_high, "sweep_high": last["high"]}
    if last["low"] < prev_low and last["close"] > prev_low:
        return {"type": "SWEEP_LOW", "direction": 1, "swept_level": prev_low, "sweep_low": last["low"]}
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
            zone_low = min(ob["low"], c["low"])
            zone_high = max(ob["high"], c["high"])
            return {"ob_low": zone_low, "ob_high": zone_high, "ob_candle": ob, "disp_candle": c}
    last3 = candles[-3:]
    return {"ob_low": min(c["low"] for c in last3), "ob_high": max(c["high"] for c in last3), "ob_candle": last3[0], "disp_candle": last3[-1]}

def analyze(pair):
    price = get_price(pair)
    info = PAIR_INFO.get(pair, {"pip": 0.0001, "decimals": 5})
    pip = info["pip"]
    decimals = info["decimals"]
    flow_sum = get_orderflow_summary(pair)

    if not price or price == 0:
        return {"pair": pair, "price": 0, "bias": "WAIT", "bias_display": "Waiting Price", "signal": "WAIT", "signal_display": "WAIT", "type": "NO PRICE", "trigger": "--", "trigger_display": "--", "reason": "No price", "conf": 0, "step": "WAIT FOR PRICE", "ict": "No price", "msnr": "--", "msnr_display": "--", "orderflow": "Not checked", "orderflow_status": "WAIT", "delta": "0", "cvd": "0", "imb": "1.0", "footprint": flow_sum, "min_entry": None, "max_entry": None, "entry_level": None, "sl": None, "tp1": None, "tp2": None}

    daily = get_klines(pair, "1d", 30)
    h4 = get_klines(pair, "4h", 30)
    h1 = get_klines(pair, "1h", 30)
    m15 = get_klines(pair, "15m", 50)
    if not daily or not h4 or not m15:
        return {"pair": pair, "price": price, "bias": "WAIT", "bias_display": "Waiting Candles", "signal": "WAIT", "signal_display": "WAIT", "type": "NO DATA", "trigger": "--", "trigger_display": "--", "reason": "Waiting Daily/H4/15m candles", "conf": 0, "step": "WAIT FOR DATA", "ict": "Waiting candles", "msnr": "--", "msnr_display": "--", "orderflow": f"Buy {flow_sum['buy_pct']}% Sell {flow_sum['sell_pct']}%", "orderflow_status": "WAIT", "delta": str(flow_sum["delta"]), "cvd": str(flow_sum["delta"]), "imb": str(flow_sum["imb"]), "footprint": flow_sum, "min_entry": None, "max_entry": None, "entry_level": None, "sl": None, "tp1": None, "tp2": None}

    sniper_sweep = detect_sweep(daily) or detect_sweep(h4)
    scalp_sweep = detect_sweep(h1) or detect_sweep(m15)

    sweep = None
    mode = None
    if sniper_sweep:
        sweep = sniper_sweep
        mode = "SNIPER"
    elif scalp_sweep:
        sweep = scalp_sweep
        mode = "SCALP"
    
    if not sweep:
        h4_high = max(c['high'] for c in h4)
        h4_low = min(c['low'] for c in h4)
        return {"pair": pair, "price": price, "bias": "WAIT - No Sweep", "bias_display": "Wait Sweep", "signal": "WAIT", "signal_display": "WAIT", "type": "WAITING", "trigger": "--", "trigger_display": "--", "reason": f"No sweep yet. Price {price} | Flow Buy {flow_sum['buy_pct']}%", "conf": 0, "step": "WAIT FOR LIQUIDITY SWEEP", "ict": "No Sweep - Daily/H4/1H/15m", "msnr": f"H4 High {h4_high:.2f} Low {h4_low:.2f}", "msnr_display": f"H4 High {h4_high:.2f} Low {h4_low:.2f}", "orderflow": f"Buy {flow_sum['buy_pct']}% Sell {flow_sum['sell_pct']}% Imb {flow_sum['imb']}", "orderflow_status": "WAIT", "delta": str(flow_sum["delta"]), "cvd": str(flow_sum["delta"]), "imb": str(flow_sum["imb"]), "footprint": flow_sum, "min_entry": None, "max_entry": None, "entry_level": None, "sl": None, "tp1": None, "tp2": None}

    direction = sweep["direction"]
    bias = "BULLISH" if direction == 1 else "BEARISH"

    ob = find_order_block(m15 if mode == "SCALP" else h4, direction)
    zone_low = round(ob["ob_low"], decimals)
    zone_high = round(ob["ob_high"], decimals)

    foot_level = None
    try:
        foot_level = get_wall_and_footprint_level(pair, zone_low, zone_high, direction, decimals)
    except Exception as e:
        print(f"Footprint skip {pair}: {e}", flush=True)
        foot_level = None

    if foot_level and foot_level.get("entry_level"):
        entry = foot_level["entry_level"]
        fp_buy = foot_level.get("buy_pct", flow_sum["buy_pct"])
        fp_sell = foot_level.get("sell_pct", flow_sum["sell_pct"])
        fp_imb = foot_level.get("imb", flow_sum["imb"])
        fp_delta = foot_level.get("delta", flow_sum["delta"])
        fp_wall_qty = foot_level.get("wall_qty", 0)
        fp_wall_price = foot_level.get("wall_price", None)
        fp_confirmed = foot_level.get("wall_confirmed", False)
        fp_note = f"FOOTPRINT ENTRY {entry} | Wall {fp_wall_qty} at {fp_wall_price} | Delta {fp_delta} | Buy {fp_buy}% Sell {fp_sell}% Imb {fp_imb}"
    else:
        entry = round((zone_low + zone_high) / 2, decimals)
        fp_buy = flow_sum["buy_pct"]
        fp_sell = flow_sum["sell_pct"]
        fp_imb = flow_sum["imb"]
        fp_delta = flow_sum["delta"]
        fp_wall_qty = 0
        fp_wall_price = None
        fp_confirmed = False
        fp_note = f"ICT ONLY (No Footprint Wall) | OB Entry {entry} | Flow Buy {fp_buy}% Sell {fp_sell}% Imb {fp_imb}"

    if direction == 1:
        sl = round(entry - 30 * pip, decimals)
        tp1 = round(entry + 40 * pip, decimals)
        tp2 = round(entry + 80 * pip, decimals)
    else:
        sl = round(entry + 30 * pip, decimals)
        tp1 = round(entry - 40 * pip, decimals)
        tp2 = round(entry - 80 * pip, decimals)

    is_clean = False
    if direction == 1 and fp_buy >= 55 and fp_imb >= 1.4:
        is_clean = True
    if direction == -1 and fp_sell >= 55 and fp_imb >= 1.4:
        is_clean = True

    if is_clean:
        signal = "CLEAN ENTER"
        conf = 88 if fp_confirmed else 78
        reason = f"{mode} {sweep['type']} at {sweep['swept_level']} | OB {zone_low}-{zone_high} | {fp_note}"
    elif foot_level:
        signal = "ICT ENTER"
        conf = 70
        reason = f"{mode} {sweep['type']} at {sweep['swept_level']} | OB {zone_low}-{zone_high} | Footprint weak but ICT valid | {fp_note} - need 55%+ and Imb 1.4+ for CLEAN"
    else:
        signal = "ICT ENTER"
        conf = 65
        reason = f"{mode} {sweep['type']} at {sweep['swept_level']} | OB {zone_low}-{zone_high} | {fp_note} | Signal valid without Footprint"

    return {"pair": pair, "price": price, "bias": bias, "bias_display": bias, "signal": signal, "signal_display": signal, "type": f"{mode} ICT + FOOTPRINT" if foot_level else f"{mode} ICT ONLY", "trigger": f"{'BUY' if direction==1 else 'SELL'} at {entry}", "trigger_display": f"{'BUY' if direction==1 else 'SELL'} at {entry}", "reason": reason, "conf": conf, "step": signal, "ict": f"{mode} {sweep['type']} | OB {zone_low}-{zone_high} | Hidden Zone", "msnr": f"OB {zone_low}-{zone_high} | Entry Level {entry}", "msnr_display": f"OB {zone_low}-{zone_high} | Entry {entry}", "orderflow": fp_note, "orderflow_status": "BULLISH" if direction==1 else "BEARISH", "delta": str(fp_delta), "cvd": str(fp_delta), "imb": str(fp_imb), "footprint": foot_level if foot_level else flow_sum, "min_entry": zone_low, "max_entry": zone_high, "entry_level": entry, "sl": sl, "tp1": tp1, "tp2": tp2}
