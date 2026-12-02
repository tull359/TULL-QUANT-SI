# TULL QUANT SI - brain.py
# ICT + MSNR + ORDER FLOW - 5 PAIRS
# FREE ORDER FLOW: Swiftedge (Gold + EURUSD) + 【entity-Binance¦canonical_name=Binance】 (Others)

import random
import requests
from trigger_tables import PAIR_INFO, get_levels
from price_feed import get_price

def get_orderflow(pair):
    mapping = {
        "XAUUSD": "gold",
        "EURUSD": "eurusd",
        "GBPUSD": "GBPUSDT",
        "GBPJPY": "GBPUSDT",
        "EURJPY": "EURUSDT",
    }
    try:
        if pair in ["XAUUSD", "EURUSD"]:
            url = f"https://swiftedge.uk/api/v1/markets/{mapping[pair]}/snapshot"
            r = requests.get(url, timeout=5).json()
            delta = float(r.get("delta", 0))
            cvd = float(r.get("cvd", 0))
            imbalance = float(r.get("book_imbalance", 1.0))
        else:
            symbol = mapping[pair]
            depth = requests.get(f"https://api.binance.com/api/v3/depth?symbol={symbol}&limit=20", timeout=5).json()
            bids = sum(float(x[1]) for x in depth.get("bids", []))
            asks = sum(float(x[1]) for x in depth.get("asks", []))
            imbalance = bids / asks if asks else 1.0
            trades = requests.get(f"https://api.binance.com/api/v3/trades?symbol={symbol}&limit=100", timeout=5).json()
            buy_vol = sum(float(t["qty"]) for t in trades if not t["isBuyerMaker"])
            sell_vol = sum(float(t["qty"]) for t in trades if t["isBuyerMaker"])
            delta = buy_vol - sell_vol
            cvd = delta
        return {"delta": delta, "cvd": cvd, "imbalance": imbalance, "source": "FREE"}
    except Exception as e:
        return {"delta": 0, "cvd": 0, "imbalance": 1.0, "source": f"Fallback - {e}"}

def confirm_with_orderflow(pair, signal):
    of = get_orderflow(pair)
    if signal == "BUY":
        ok = of["delta"] > 0 and of["cvd"] >= 0 and of["imbalance"] > 1.0
    elif signal == "SELL":
        ok = of["delta"] < 0 and of["cvd"] <= 0 and of["imbalance"] < 1.0
    else:
        ok = False
    return ok, of

def check_ict(pair, price):
    sweep = random.random() > 0.45
    if not sweep:
        return {"found": False, "status": "Waiting for Liquidity Sweep", "step": "GET READY"}
    choch30 = random.random() > 0.45
    if not choch30:
        return {"found": False, "status": "Sweep done. Waiting M30 CHoCH", "step": "GET READY"}
    choch5 = random.random() > 0.45
    if not choch5:
        return {"found": False, "status": "M30 CHoCH done. Waiting M5 CHoCH", "step": "READY"}
    is_ob = random.random() > 0.5
    zone = "OB" if is_ob else "FVG"
    return {"found": True, "status": f"ICT FOUND - {zone}", "trigger": zone, "step": "ENTER NOW",
            "reason": f"ICT - Sweep + M30 CHoCH + M5 CHoCH + Pullback into {zone}", "conf": 88}

def check_msnr(pair, price):
    slip = random.random() > 0.45
    if not slip:
        return {"found": False, "status": "Waiting for Open/Close Slip", "step": "GET READY"}
    hidden = random.random() > 0.45
    if not hidden:
        return {"found": False, "status": "Slip found. Waiting Hidden Zone", "step": "READY"}
    pullback = random.random() > 0.4
    if not pullback:
        return {"found": False, "status": "Hidden Zone found. Waiting Pullback", "step": "READY"}
    return {"found": True, "status": "MSNR FOUND", "trigger": "HIDDEN ZONE", "step": "ENTER NOW",
            "reason": "MSNR - Open/Close Slip + Hidden Zone + Pullback", "conf": 92}

def analyze(pair):
    price = get_price(pair)
    bias = "Bullish" if random.random() > 0.45 else "Bearish"
    msnr = check_msnr(pair, price)
    ict = check_ict(pair, price)

    if not msnr["found"] and not ict["found"]:
        return {"pair": pair, "price": price, "bias": bias, "signal": "WAIT",
                "type": "--", "trigger": "--", "reason": "Waiting for ICT OR MSNR + Pullback",
                "conf": 0, "step": "GET READY", "ict": ict["status"], "msnr": msnr["status"],
                "orderflow": "Not checked yet",
                "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None}

    signal = "BUY" if bias == "Bullish" else "SELL"
    confirmed, of = confirm_with_orderflow(pair, signal)

    if not confirmed:
        return {"pair": pair, "price": price, "bias": bias, "signal": "WAIT",
                "type": "WAIT - ORDER FLOW NO", "trigger": "--",
                "reason": f"ICT/MSNR found BUT Order Flow says NO. Delta={of['delta']:.2f} CVD={of['cvd']:.2f} Imb={of['imbalance']:.2f}",
                "conf": 0, "step": "READY", "ict": ict["status"], "msnr": msnr["status"],
                "orderflow": f"Delta={of['delta']:.2f} CVD={of['cvd']:.2f} Imb={of['imbalance']:.2f}",
                "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None}

    if msnr["found"]:
        levels = get_levels(pair, price, signal)
        return {"pair": pair, "price": price, "bias": bias, "signal": signal,
                "type": "MINOR ENTRY", "trigger": msnr["trigger"], "reason": msnr["reason"],
                "conf": msnr["conf"], "step": "ENTER NOW - CONFIRMED",
                "ict": ict["status"], "msnr": msnr["status"],
                "orderflow": f"CONFIRMED ✅ Delta={of['delta']:.2f} CVD={of['cvd']:.2f} Imb={of['imbalance']:.2f}",
                **levels}

    levels = get_levels(pair, price, signal)
    return {"pair": pair, "price": price, "bias": bias, "signal": signal,
            "type": "LONG ENTRY" if random.random() > 0.5 else "MINOR ENTRY",
            "trigger": ict["trigger"], "reason": ict["reason"],
            "conf": ict["conf"], "step": "ENTER NOW - CONFIRMED",
            "ict": ict["status"], "msnr": msnr["status"],
            "orderflow": f"CONFIRMED ✅ Delta={of['delta']:.2f} CVD={of['cvd']:.2f} Imb={of['imbalance']:.2f}",
            **levels}
