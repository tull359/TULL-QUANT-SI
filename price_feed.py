# TULL QUANT SI - price_feed.py - VISION FIRST FOR ALL PAIRS + LIVE 5s
import requests
from trigger_tables import PAIR_INFO

BASE_PRICES = {
    "XAUUSD": 4171.50,
    "GBPUSD": 1.2735,
    "EURUSD": 1.0850,
    "GBPJPY": 191.20,
    "EURJPY": 164.80,
    "BTCUSD": 97000.0,
}

MAPPING = {
    "XAUUSD": "PAXGUSDT",
    "EURUSD": "EURUSDT",
    "GBPUSD": "GBPUSDT",
    "GBPJPY": "GBPUSDT",
    "EURJPY": "EURUSDT",
    "BTCUSD": "BTCUSDT",
}

_cache = {}

def get_binance_price(symbol):
    # VISION FIRST FOR ALL PAIRS - api.binance.com is blocked on Render
    for base in ["https://data-api.binance.vision", "https://api.binance.com"]:
        try:
            r = requests.get(f"{base}/api/v3/ticker/price?symbol={symbol}", timeout=5).json()
            if isinstance(r, dict) and "price" in r:
                return float(r["price"])
        except:
            continue
    return None

def get_price(pair):
    decimals = PAIR_INFO[pair]["decimals"] if pair in PAIR_INFO else 2
    if pair in ["XAUUSD", "EURUSD", "GBPUSD", "BTCUSD"]:
        p = get_binance_price(MAPPING[pair])
        if p is not None:
            _cache[pair] = p
            return round(p, decimals)
        if pair in _cache:
            return round(_cache[pair], decimals)
        return round(BASE_PRICES.get(pair, 100.0), decimals)
    if pair in ["GBPJPY", "EURJPY"]:
        base_pair = "GBPUSD" if pair == "GBPJPY" else "EURUSD"
        base_price = get_price(base_pair)
        jpy_usdt = get_binance_price("JPYUSDT")
        if jpy_usdt and jpy_usdt > 0:
            usdjpy = 1.0 / jpy_usdt
            price = base_price * usdjpy
            _cache[pair] = price
            return round(price, decimals)
        if pair in _cache:
            return round(_cache[pair], decimals)
        return round(BASE_PRICES.get(pair, 100.0), decimals)
    return round(BASE_PRICES.get(pair, 100.0), decimals)

def get_all_prices():
    return {p: get_price(p) for p in BASE_PRICES}
