# TULL QUANT SI - trigger_tables.py
# 5 PAIRS - NOT GOLD ONLY

PAIRS = ["XAUUSD", "GBPUSD", "EURUSD", "GBPJPY", "EURJPY"]

PAIR_INFO = {
    "XAUUSD": {"name": "Gold", "decimals": 2, "sl": 16.5, "tp1": 30.0, "tp2": 37.75, "session": "London + NY"},
    "GBPUSD": {"name": "Cable", "decimals": 4, "sl": 0.0015, "tp1": 0.0030, "tp2": 0.0045, "session": "London"},
    "EURUSD": {"name": "Cleanest", "decimals": 4, "sl": 0.0012, "tp1": 0.0025, "tp2": 0.0038, "session": "London + NY"},
    "GBPJPY": {"name": "Beast", "decimals": 2, "sl": 0.35, "tp1": 0.70, "tp2": 1.05, "session": "London"},
    "EURJPY": {"name": "London Flow", "decimals": 2, "sl": 0.30, "tp1": 0.60, "tp2": 0.90, "session": "London"},
}

ICT_LADDER = ["Daily", "H4", "H1", "M15"]
ICT_STEPS = ["LIQUIDITY_SWEEP", "M30_CHOCH", "M5_CHOCH", "ZONE_OB_FVG", "ENTER"]

def get_levels(pair, price, signal):
    info = PAIR_INFO[pair]
    if signal == "BUY":
        return {
            "min_entry": round(price - 1.0, info["decimals"]),
            "max_entry": round(price + 1.47, info["decimals"]),
            "sl": round(price - 1.0 - info["sl"], info["decimals"]),
            "tp1": round(price + 1.47 + info["tp1"], info["decimals"]),
            "tp2": round(price + 1.47 + info["tp2"], info["decimals"]),
        }
    if signal == "SELL":
        return {
            "min_entry": round(price - 1.47, info["decimals"]),
            "max_entry": round(price + 1.0, info["decimals"]),
            "sl": round(price + 1.0 + info["sl"], info["decimals"]),
            "tp1": round(price - 1.47 - info["tp1"], info["decimals"]),
            "tp2": round(price - 1.47 - info["tp2"], info["decimals"]),
        }
    return {"min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None}
