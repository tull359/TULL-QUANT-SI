# TULL QUANT SI - trigger_tables.py V4.4 FINAL
PAIRS = ["XAUUSD", "GBPUSD", "EURUSD", "GBPJPY", "EURJPY", "BTCUSD"]

PAIR_INFO = {
    "XAUUSD": {"name": "Gold", "decimals": 2, "sl": 16.5, "tp1": 33.0, "tp2": 49.5, "session": "London + NY"},
    "GBPUSD": {"name": "Cable", "decimals": 4, "sl": 0.0015, "tp1": 0.0030, "tp2": 0.0045, "session": "London"},
    "EURUSD": {"name": "Cleanest", "decimals": 4, "sl": 0.0012, "tp1": 0.0024, "tp2": 0.0036, "session": "London + NY"},
    "GBPJPY": {"name": "Beast", "decimals": 2, "sl": 0.35, "tp1": 0.70, "tp2": 1.05, "session": "London"},
    "EURJPY": {"name": "London Flow", "decimals": 2, "sl": 0.30, "tp1": 0.60, "tp2": 0.90, "session": "London"},
    "BTCUSD": {"name": "Bitcoin", "decimals": 2, "sl": 800.0, "tp1": 1600.0, "tp2": 2400.0, "session": "24/7"},
}

ICT_LADDER = ["Daily", "H4", "H1", "M15"]
ICT_STEPS = ["LIQUIDITY_SWEEP", "M30_CHOCH", "M5_CHOCH", "ZONE_OB_FVG", "ENTER"]

def get_levels(pair, price, signal):
    info = PAIR_INFO[pair]
    dec = info["decimals"]
    sl_dist = info["sl"]
    tp1_dist = info["tp1"]
    tp2_dist = info["tp2"]
    buf = round(sl_dist * 0.2, dec)
    if signal == "BUY":
        return {
            "min_entry": round(price - buf, dec),
            "max_entry": round(price + buf, dec),
            "sl": round(price - sl_dist, dec),
            "tp1": round(price + tp1_dist, dec),
            "tp2": round(price + tp2_dist, dec),
        }
    if signal == "SELL":
        return {
            "min_entry": round(price - buf, dec),
            "max_entry": round(price + buf, dec),
            "sl": round(price + sl_dist, dec),
            "tp1": round(price - tp1_dist, dec),
            "tp2": round(price - tp2_dist, dec),
        }
    return {"min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None}
