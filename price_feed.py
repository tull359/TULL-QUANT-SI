# TULL QUANT SI - price_feed.py
# 5 PAIRS FEED - DEMO FOR NOW, MT5 LATER

import random
from trigger_tables import PAIR_INFO

BASE_PRICES = {
    "XAUUSD": 4171.50,
    "GBPUSD": 1.2735,
    "EURUSD": 1.0850,
    "GBPJPY": 191.20,
    "EURJPY": 164.80,
}

def get_price(pair):
    base = BASE_PRICES.get(pair, 100.0)
    if pair == "XAUUSD":
        move = random.uniform(-5, 5)
    elif pair in ["GBPJPY", "EURJPY"]:
        move = random.uniform(-0.5, 0.5)
    else:
        move = random.uniform(-0.002, 0.002)
    decimals = PAIR_INFO[pair]["decimals"]
    return round(base + move, decimals)

def get_all_prices():
    return {p: get_price(p) for p in BASE_PRICES}
