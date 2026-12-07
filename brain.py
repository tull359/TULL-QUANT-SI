import requests
from datetime import datetime, timedelta, timezone
import time

# Assuming these are imported from your trigger_tables
from trigger_tables import PAIRS, MAX_ENTRY_DISTANCE

CONFIG = {
    "XAUUSD": {"sl_major": 4.0, "tp_major": 8.0, "sl_minor": 2.0, "tp_minor": 4.0}, 
    "BTCUSD": {"sl_major": 80.0, "tp_major": 160.0, "sl_minor": 40.0, "tp_minor": 80.0}
}
NEWS_TIMES = [
    ("2026-12-04T13:30:00Z", "NFP", "No Bias"), 
    ("2026-12-10T13:30:00Z", "CPI", "No Bias"), 
    ("2026-12-17T19:00:00Z", "FOMC", "No Bias")
]

ACTIVE_SIGNALS = {}
ACTIVE_COUNTERS = {}
CACHED_ANALYSIS = {}
ENTRY_HISTORY = {}
LOCK_MINUTES = 60

def _is_locked_expired(locked, now_ts):
    if not locked:
        return True
    if now_ts - locked.get("locked_at", 0) > LOCK_MINUTES * 60:
        return True
    return False

def _check_tp_sl_hit(locked, price):
    if not locked or locked.get("entry") is None:
        return None
    e = locked["entry"]
    sl = locked.get("sl")
    t1 = locked.get("tp1")
    t2 = locked.get("tp2")
    s = locked.get("signal", "")
    
    if "BUY" in s:
        if sl is not None and price <= sl:
            return "SL"
        if t2 is not None and price >= t2:
            return "TP"
        if t1 is not None and price >= t1:
            return "TP1"
    if "SELL" in s:
        if sl is not None and price >= sl:
            return "SL"
        if t2 is not None and price <= t2:
            return "TP"
        if t1 is not None and price <= t1:
            return "TP1"
    return None

def _entry_status_for(signal, entry, price, locked_entry_hit=False):
    if entry is None:
        return ("NO ENTRY", "No Entry", None)
    is_buy = "BUY" in signal
    is_sell = "SELL" in signal
    if not is_buy and not is_sell:
        return ("WAITING FOR ENTRY", f"Entry GONNA BE {entry:.2f} - Price {price:.2f} is {abs(price-entry):.2f} away", None)
    if locked_entry_hit:
        return ("ENTRY HIT", f"Entry WAS {entry:.2f} - Price already touched it, trade LIVE", entry)
    hit = False
    if is_buy and price <= entry:
        hit = True
    if is_sell and price >= entry:
        hit = True
    if hit:
        return ("ENTRY HIT", f"Entry WAS {entry:.2f} - Price touched it at {price:.2f}, trade LIVE", entry)
    dist = abs(price - entry)
    return ("WAITING FOR ENTRY", f"Entry GONNA BE {entry:.2f} - Price {price:.2f} is {dist:.2f} away, still waiting", None)

def _current_m5_bucket():
    n = datetime.now(timezone.utc)
    return n.strftime("%Y-%m-%d %H:") + f"{(n.minute // 5) * 5:02d}"

def is_zone_mitigated(candles, top, bottom, direction):
    if not candles or len(candles) < 5:
        return False
    for c in candles[:-1][-80:]:
        if direction == 1 and c["close"] < bottom:
            return True
        if direction == -1 and c["close"] > top:
            return True
    return False

def mitigation_status(candles, top, bottom, direction):
    if is_zone_mitigated(candles, top, bottom, direction):
        return (True, "MITIGATED", "MITIGATED")
    return (False, "UNMITIGATED", "UNMITIGATED")

def get_gold_spot():
    try:
        r = requests.get("https://data-asg.goldprice.org/dbXRates/USD", timeout=6, headers={"User-Agent": "Mozilla/5.0"})
        p = float(r.json()["items"][0].get("curr", 0))
        if 1000 < p < 10000:
            return p, "GoldPrice.org"
    except:
        pass
    try:
        r = requests.get("https://api.gold-api.com/price/XAU", timeout=6)
        p = float(r.json().get("price", 0))
        if 1000 < p < 10000:
            return p, "Gold-API"
    except:
        pass
    try:
        r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=PAXGUSDT", timeout=6)
        p = float(r.json().get("price", 0))
        if 1000 < p < 10000:
            return p, "Binance PAXG"
    except:
        pass
    return 0, "Gold Spot Fail"

def get_btc_spot():
    try:
        r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT", timeout=6)
        p = float(r.json().get("price", 0))
        if p > 1000:
            return p, "Binance BTCUSDT"
    except:
        pass
    try:
        r = requests.get("https://api.coinbase.com/v2/prices/BTC-USD/spot", timeout=6)
        p = float(r.json()["data"]["amount"])
        if p > 1000:
            return p, "Coinbase BTC"
    except:
        pass
    return 0, "BTC Spot Fail"

def get_spot_price(pair="XAUUSD"):
    if pair == "XAUUSD":
        p, s = get_gold_spot()
        if p > 0:
            return p, s
    else:
        p, s = get_btc_spot()
        if p > 0:
            return p, s
            
    try:
        m5 = fetch_candles(pair, "5m", 5)
        if m5 and m5[-1]["close"] > 0:
            return m5[-1]["close"], "Binance Candle"
    except:
        pass
    return 0, "No Price"

def _in_session():
    n = datetime.now(timezone.utc) + timedelta(hours=3)
    m = n.hour * 60 + n.minute
    if 600 <= m <= 780:
        return True, "London"
    if 930 <= m <= 1080:
        return True, "New York"
    return True, "Anytime"

def _in_news():
    n = datetime.now(timezone.utc)
    for t, name, bias in NEWS_TIMES:
        dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
        d = (dt - n).total_seconds() / 60
        if 0 <= d <= 30:
            return True, f"NEWS IN {int(d)} MINS: {name}", bias
    return False, None, "No News"

def fetch_from_binance_symbol(symbol, interval="5m", limit=200):
    try:
        m = {"1m": "1m", "5m": "5m", "15m": "15m", "1h": "1h", "4h": "4h"}.get(interval, "5m")
        r = requests.get("https://api.binance.com/api/v3/klines", params={"symbol": symbol, "interval": m, "limit": limit}, timeout=10)
        d = r.json()
        if not isinstance(d, list) or len(d) == 0:
            return []
        return [{"time": datetime.fromtimestamp(x[0] / 1000), "open": float(x[1]), "high": float(x[2]), "low": float(x[3]), "close": float(x[4]), "volume": float(x[5])} for x in d]
    except:
        return []

def fetch_candles(pair, interval="15m", days=5):
    lim = 200 if interval in ["1m", "5m", "15m"] else 100
    if pair == "BTCUSD":
        c = fetch_from_binance_symbol("BTCUSDT", interval, lim)
        if c:
            return c
        return []
    
    c = fetch_from_binance_symbol("PAXGUSDT", interval, lim)
    if c:
        return c
    c2 = fetch_from_binance_symbol("XAUTUSDT", interval, lim)
    if c2:
        return c2
    return []

def find_swings(candles, n=2):
    hi = []
    lo = []
    for i in range(n, len(candles) - n):
        h = candles[i]["high"]
        l = candles[i]["low"]
        if h == max(c["high"] for c in candles[i - n:i + n + 1]):
            hi.append((i, h))
        if l == min(c["low"] for c in candles[i - n:i + n + 1]):
            lo.append((i, l))
    return hi, lo

def detect_fvg(candles, tf="M5"):
    out = []
    for i in range(1, len(candles) - 1):
        a = candles[i - 1]
        b = candles[i + 1]
        if a["high"] < b["low"]:
            out.append({"type": "FVG", "dir": 1, "top": round(b["low"], 2), "bottom": round(a["high"], 2), "mid": round((b["low"] + a["high"]) / 2, 2), "txt": f"{tf} FVG Bullish {a['high']:.2f}-{b['low']:.2f}"})
        if a["low"] > b["high"]:
            out.append({"type": "FVG", "dir": -1, "top": round(a["low"], 2), "bottom": round(b["high"], 2), "mid": round((a["low"] + b["high"]) / 2, 2), "txt": f"{tf} FVG Bearish {b['high']:.2f}-{a['low']:.2f}"})
    return out

def detect_sbr_rbs(candles, tf="M5"):
    if len(candles) < 10:
        return None
    hi, lo = find_swings(candles, 2)
    for idx, sh in reversed(hi[-6:]):
        for j in range(idx + 2, len(candles)):
            if candles[j]["close"] > sh:
                return {"price": sh, "kind": "RBS", "dir": 1, "txt": f"{tf} RBS {sh:.2f}"}
    for idx, sl in reversed(lo[-6:]):
        for j in range(idx + 2, len(candles)):
            if candles[j]["close"] < sl:
                return {"price": sl, "kind": "SBR", "dir": -1, "txt": f"{tf} SBR {sl:.2f}"}
    return None

def detect_ocl(candles, tf="M5"):
    if len(candles) < 20:
        return None
    w = candles[-50:]
    mv = max(c["volume"] for c in w)
    if mv == 0:
        return None
    for c in reversed(w):
        if c["volume"] >= mv * 0.95:
            return {"price": c["close"], "txt": f"{tf} OCL {c['close']:.2f}"}
    return None

def detect_sr(candles, tf="M5"):
    hi, lo = find_swings(candles, 2)
    out = []
    if lo:
        out.append({"price": lo[-1][1], "type": "Support", "dir": 1, "txt": f"{tf} Support {lo[-1][1]:.2f}"})
    if hi:
        out.append({"price": hi[-1][1], "type": "Resistance", "dir": -1, "txt": f"{tf} Resistance {hi[-1][1]:.2f}"})
    return out

def detect_bos(candles, tf="M5"):
    if len(candles) < 12:
        return (0, None, "No BOS")
    hi, lo = find_swings(candles[:-3], 2)
    if not hi or not lo:
        return (0, None, "No BOS")
    ph = hi[-1][1]
    pl = lo[-1][1]
    cl = [c["close"] for c in candles[-3:]]
    if max(cl) > ph:
        return (1, ph, f"{tf} BOS UP Broke {ph:.2f}")
    if min(cl) < pl:
        return (-1, pl, f"{tf} BOS DOWN Broke {pl:.2f}")
    return (0, None, f"No BOS {tf} - {candles[-1]['close']:.2f} inside {pl:.2f}-{ph:.2f}")

def detect_htf_bias(candles):
    r = detect_bos(candles, "H1")
    d = r[0]
    t = r[2]
    if d == 1:
        return (1, f"H1 BOS Bullish - {t}")
    if d == -1:
        return (-1, f"H1 BOS Bearish - {t}")
    if len(candles) >= 10:
        if candles[-1]["close"] > candles[-10]["close"]:
            return (1, "H1 Bias Bullish")
        if candles[-1]["close"] < candles[-10]["close"]:
            return (-1, "H1 Bias Bearish")
    return (0, "H1 Bias Neutral")

def detect_third_tap(candles, direction):
    if len(candles) < 20:
        return (False, "No Trendline")
    hi, lo = find_swings(candles, 2)
    pts = lo if direction == 1 else hi
    if len(pts) < 3:
        return (False, "Less than 3 swings")
    (i1, y1), (i2, y2), (i3, y3) = pts[-3], pts[-2], pts[-1]
    if i2 == i1 or i3 == i2:
        return (False, "No Trendline")
    proj = y2 + ((y2 - y1) / (i2 - i1)) * (i3 - i2)
    if abs(y3 - proj) / max(abs(proj), 1) < 0.0015:
        return (True, f"3rd Tap {proj:.2f}")
    return (False, "No 3rd Tap")

def detect_candle(candles):
    if len(candles) < 2:
        return (0, "No Candle")
    p = candles[-2]
    c = candles[-1]
    body = abs(c["close"] - c["open"])
    rng = c["high"] - c["low"]
    if rng == 0:
        return (0, "No Candle")
    lw = min(c["open"], c["close"]) - c["low"]
    uw = c["high"] - max(c["open"], c["close"])
    if p["close"] < p["open"] and c["close"] > c["open"] and c["open"] <= p["close"] and c["close"] >= p["open"]:
        return (1, "Bullish Engulfing")
    if p["close"] > p["open"] and c["close"] < c["open"] and c["open"] >= p["close"] and c["close"] <= p["open"]:
        return (-1, "Bearish Engulfing")
    if lw > rng * 0.6 and body < rng * 0.3:
        return (1, "Hammer")
    if uw > rng * 0.6 and body < rng * 0.3:
        return (-1, "Shooting Star")
    if body < rng * 0.1:
        return (0, "Doji - Wait")
    return (0, "No Trigger Candle")

def detect_strong_ob(candles, direction):
    if len(candles) < 12:
        return (False, "No Strong OB")
    p = candles[-2]
    c = candles[-1]
    eng = False
    if direction == 1:
        eng = p["close"] < p["open"] and c["close"] > c["open"] and c["open"] <= p["close"] and c["close"] >= p["open"]
    else:
        eng = p["close"] > p["open"] and c["close"] < c["open"] and c["open"] >= p["close"] and c["close"] <= p["open"]
    if not eng:
        return (False, "No Engulfing OB")
    rl = min(x["low"] for x in candles[-11:-1])
    rh = max(x["high"] for x in candles[-11:-1])
    swept = (c["low"] < rl) if direction == 1 else (c["high"] > rh)
    if swept:
        return (True, "STRONG OB Engulf + Sweep")
    return (False, "Weak OB")

def get_all_levels(candles, tf):
    lv = []
    for s in detect_sr(candles, tf):
        lv.append({"dir": s["dir"], "type": f"{tf} {s['type']}", "price": s["price"], "top": s["price"] + 1, "bottom": s["price"] - 1, "mid": s["price"], "reason": s["txt"]})
    o = detect_ocl(candles, tf)
    if o:
        d = 1 if o["price"] < candles[-1]["close"] else -1
        lv.append({"dir": d, "type": f"{tf} OCL", "price": o["price"], "top": o["price"] + 1, "bottom": o["price"] - 1, "mid": o["price"], "reason": o["txt"]})
    s = detect_sbr_rbs(candles, tf)
    if s:
        lv.append({"dir": s["dir"], "type": f"{tf} {s['kind']}", "price": s["price"], "top": s["price"] + 1, "bottom": s["price"] - 1, "mid": s["price"], "reason": s["txt"]})
    for f in detect_fvg(candles, tf)[-6:]:
        lv.append({"dir": f["dir"], "type": f"{tf} FVG", "price": f["mid"], "top": f["top"], "bottom": f["bottom"], "mid": f["mid"], "reason": f["txt"]})
    hi, lo = find_swings(candles, 2)
    for _, h in hi[-3:]:
        lv.append({"dir": -1, "type": f"{tf} Resistance", "price": h, "top": h + 1, "bottom": h - 1, "mid": h, "reason": f"{tf} Resistance {h:.2f}"})
    for _, l in lo[-3:]:
        lv.append({"dir": 1, "type": f"{tf} Support", "price": l, "top": l + 1, "bottom": l - 1, "mid": l, "reason": f"{tf} Support {l:.2f}"})
    return lv

def levels_inside(parent, child, ctf, direction):
    tol = 5.0 if ctf == "M15" else (3.0 if ctf == "M5" else 2.0)
    out = []
    for lv in get_all_levels(child, ctf):
        if lv["dir"] != direction:
            continue
        if parent["bottom"] - tol <= lv["mid"] <= parent["top"] + tol:
            if not mitigation_status(child, lv["top"], lv["bottom"], direction)[0]:
                out.append(lv)
    return sorted(out, key=lambda x: abs(x["mid"] - parent["mid"]))

def refine_to_fvg(zone, direction, candles_list):
    if not zone:
        return zone
    for candles, tfl in candles_list:
        if not candles:
            continue
        for f in detect_fvg(candles, tfl):
            if f["dir"] != direction:
                continue
            if zone["bottom"] - 2 <= f["mid"] <= zone["top"] + 2:
                if mitigation_status(candles, f["top"], f["bottom"], direction)[0]:
                    continue
                return {"dir": direction, "mid": f["mid"], "top": f["top"], "bottom": f["bottom"], "type": f"REFINED FVG INSIDE {zone['type']} - {tfl} FVG", "reason": f"{f['txt']} INSIDE {zone['type']}"}
    return zone

def get_htf_levels_for_tp(h1c, price):
    out = []
    if not h1c:
        return out
    for lv in get_all_levels(h1c, "H1"):
        out.append({"dir": lv["dir"], "type": lv["type"], "price": lv["mid"], "top": lv["top"], "bottom": lv["bottom"], "reason": lv["reason"]})
    hi, lo = find_swings(h1c, 2)
    for _, h in hi[-6:]:
        out.append({"dir": -1, "type": "H1 Resistance", "price": round(h, 2), "top": round(h + 1, 2), "bottom": round(h - 1, 2), "reason": f"H1 Resistance {h:.2f}"})
    for _, l in lo[-6:]:
        out.append({"dir": 1, "type": "H1 Support", "price": round(l, 2), "top": round(l + 1, 2), "bottom": round(l - 1, 2), "reason": f"H1 Support {l:.2f}"})
    seen = []
    uniq = []
    for z in sorted(out, key=lambda x: x["price"]):
        if any(abs(z["price"] - s) < 2 for s in seen):
            continue
        seen.append(z["price"])
        uniq.append(z)
    return uniq

def get_dynamic_tps(direction, entry, nz, tp_min, sl_buf, h1c=None):
    if h1c is not None and len(h1c) > 10:
        htf = get_htf_levels_for_tp(h1c, entry)
    else:
        htf = [z for z in (nz or []) if "H1" in z.get("type", "")]
        
    min_tp1_dist = sl_buf * 1.5
    min_tp2_dist = sl_buf * 3.0
    
    if direction == 1:
        opps = sorted([z for z in htf if z["dir"] == -1 and z["price"] > entry + min_tp1_dist], key=lambda x: x["price"])
        if len(opps) >= 2:
            return round(opps[0]["price"], 2), round(opps[1]["price"], 2), round(opps[1]["price"], 2), f"TP1 HTF {opps[0]['type']} {opps[0]['price']:.2f} | TP2 HTF {opps[1]['type']} {opps[1]['price']:.2f}"
        if len(opps) == 1:
            tp1 = round(opps[0]["price"], 2)
            tp2 = round(max(entry + min_tp2_dist, tp1 + min_tp1_dist), 2)
            return tp1, tp2, tp2, f"TP1 HTF {opps[0]['type']} {opps[0]['price']:.2f} | TP2 Fixed Min 3R"
        return round(entry + max(tp_min, min_tp1_dist), 2), round(entry + max(tp_min * 2, min_tp2_dist), 2), round(entry + max(tp_min * 3, min_tp2_dist * 1.5), 2), "TP Fixed Fallback - No H1 Liquidity Above"
    else:
        opps = sorted([z for z in htf if z["dir"] == 1 and z["price"] < entry - min_tp1_dist], key=lambda x: x["price"], reverse=True)
        if len(opps) >= 2:
            return round(opps[0]["price"], 2), round(opps[1]["price"], 2), round(opps[1]["price"], 2), f"TP1 HTF {opps[0]['type']} {opps[0]['price']:.2f} | TP2 HTF {opps[1]['type']} {opps[1]['price']:.2f}"
        if len(opps) == 1:
            tp1 = round(opps[0]["price"], 2)
            tp2 = round(min(entry - min_tp2_dist, tp1 - min_tp1_dist), 2)
            return tp1, tp2, tp2, f"TP1 HTF {opps[0]['type']} {opps[0]['price']:.2f} | TP2 Fixed Min 3R"
        return round(entry - max(tp_min, min_tp1_dist), 2), round(entry - max(tp_min * 2, min_tp2_dist), 2), round(entry - max(tp_min * 3, min_tp2_dist * 1.5), 2), "TP Fixed Fallback - No H1 Liquidity Below"

def refine_no_master(direction, price, h1c, m15c, m5c, m1c):
    h1l = sorted([x for x in get_all_levels(h1c, "H1") if x["dir"] == direction], key=lambda x: abs(x["mid"] - price)) if h1c else []
    log = []
    
    for h1 in h1l[:6]:
        mh = mitigation_status(h1c, h1["top"], h1["bottom"], direction)[0]
        if mh:
            log.append(f"H1 {h1['type']} {h1['mid']:.2f} MITIGATED -> DROP M15")
            
        m15i = levels_inside(h1, m15c, "M15", direction) if m15c else []
        if not m15i:
            a = sorted([x for x in get_all_levels(m15c, "M15") if x["dir"] == direction], key=lambda x: abs(x["mid"] - price)) if m15c else []
            for cand in a[:3]:
                if not mitigation_status(m15c, cand["top"], cand["bottom"], direction)[0]:
                    m15i = [cand]
                    break
                    
        for m15 in m15i:
            mm = mitigation_status(m15c, m15["top"], m15["bottom"], direction)[0]
            if mm:
                m5i = levels_inside(m15, m5c, "M5", direction) if m5c else []
                if m5i:
                    b = m5i[0]
                    b = refine_to_fvg(b, direction, [(m1c, "M1"), (m5c, "M5"), (m15c, "M15")])
                    e = b["bottom"] if direction == -1 else b["top"]
                    return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED H1 MITIGATED -> M15 MITIGATED -> M5 {b['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} MITIGATED -> M15 {m15['type']} {m15['mid']:.2f} MITIGATED -> M5 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
                
                m1i = levels_inside(m15, m1c, "M1", direction) if m1c else []
                if m1i:
                    b = m1i[0]
                    b = refine_to_fvg(b, direction, [(m1c, "M1")])
                    e = b["bottom"] if direction == -1 else b["top"]
                    return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED -> M1 {b['type']} UNMITIGATED"}, f"REFINED H1 MITIGATED -> M15 MITIGATED -> M5 MITIGATED -> M1 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
                continue
                
            m5i = levels_inside(m15, m5c, "M5", direction) if m5c else []
            if m5i:
                b = m5i[0]
                b = refine_to_fvg(b, direction, [(m1c, "M1"), (m5c, "M5")])
                e = b["bottom"] if direction == -1 else b["top"]
                return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED H1 MITIGATED -> M15 {m15['type']} -> M5 {b['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} MITIGATED -> M15 {m15['type']} {m15['mid']:.2f} UNMITIGATED -> M5 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
                
            e = m15["bottom"] if direction == -1 else m15["top"]
            m15r = refine_to_fvg(m15, direction, [(m5c, "M5"), (m1c, "M1")])
            if m15r != m15:
                e = m15r["bottom"] if direction == -1 else m15r["top"]
                return ({"dir": direction, "mid": e, "top": m15r["top"], "bottom": m15r["bottom"], "type": "REFINED FVG INSIDE M15"}, f"REFINED FVG INSIDE M15 {m15r['type']} Entry {e:.2f}")
            return ({"dir": direction, "mid": e, "top": m15["top"], "bottom": m15["bottom"], "type": f"REFINED H1 MITIGATED -> M15 {m15['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} MITIGATED -> M15 {m15['type']} {m15['mid']:.2f} UNMITIGATED Entry {e:.2f}")
            
        a = sorted([x for x in get_all_levels(m5c, "M5") if x["dir"] == direction], key=lambda x: abs(x["mid"] - price)) if m5c else []
        for cand in a[:3]:
            if not mitigation_status(m5c, cand["top"], cand["bottom"], direction)[0]:
                cand = refine_to_fvg(cand, direction, [(m1c, "M1"), (m5c, "M5")])
                e = cand["bottom"] if direction == -1 else cand["top"]
                return ({"dir": direction, "mid": e, "top": cand["top"], "bottom": cand["bottom"], "type": f"REFINED H1 MITIGATED -> M5 {cand['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} MITIGATED -> M5 {cand['type']} {cand['mid']:.2f} UNMITIGATED Entry {e:.2f}")
        continue

        m15i = levels_inside(h1, m15c, "M15", direction) if m15c else []
        if m15i:
            m15 = m15i[0]
            mm = mitigation_status(m15c, m15["top"], m15["bottom"], direction)[0]
            if mm:
                m5i = levels_inside(m15, m5c, "M5", direction) if m5c else []
                if m5i:
                    b = m5i[0]
                    b = refine_to_fvg(b, direction, [(m1c, "M1"), (m5c, "M5")])
                    e = b["bottom"] if direction == -1 else b["top"]
                    return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED H1 -> M15 MITIGATED -> M5 {b['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED -> M15 MITIGATED -> M5 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
                
                m1i = levels_inside(m15, m1c, "M1", direction) if m1c else []
                if m1i:
                    b = m1i[0]
                    e = b["bottom"] if direction == -1 else b["top"]
                    return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED -> M1 {b['type']} UNMITIGATED"}, f"REFINED H1 UNMITIGATED -> M15 MITIGATED -> M1 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
                    
            e = h1["bottom"] if direction == -1 else h1["top"]
            h1r = refine_to_fvg(h1, direction, [(m15c, "M15"), (m5c, "M5"), (m1c, "M1")])
            if h1r != h1:
                e = h1r["bottom"] if direction == -1 else h1r["top"]
                return ({"dir": direction, "mid": e, "top": h1r["top"], "
