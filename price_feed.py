# TULL QUANT SI - price_feed.py - FIXED - REAL SPOT - Close to 【entity-Exness¦canonical_name=Exness】
import os
import requests

TWELVE_KEY = os.getenv("TWELVE_API_KEY", "")

PAIR_INFO = {
    "XAUUSD": {"pip": 0.1, "decimals": 2},
    "GBPUSD": {"pip": 0.0001, "decimals": 5},
    "EURUSD": {"pip": 0.0001, "decimals": 5},
    "GBPJPY": {"pip": 0.01, "decimals": 3},
    "EURJPY": {"pip": 0.01, "decimals": 3},
    "USDJPY": {"pip": 0.01, "decimals": 3},
    "BTCUSD": {"pip": 1.0, "decimals": 2},
}

TWELVE_MAP = {
    "XAUUSD": "XAU/USD",
    "GBPUSD": "GBP/USD",
    "EURUSD": "EUR/USD",
    "GBPJPY": "GBP/JPY",
    "EURJPY": "EUR/JPY",
    "USDJPY": "USD/JPY",
    "BTCUSD": "BTC/USD",
}

YAHOO_MAP = {"XAUUSD": "XAUUSD=X", "GBPUSD": "GBPUSD=X", "EURUSD": "EURUSD=X", "GBPJPY": "GBPJPY=X", "EURJPY": "EURJPY=X", "USDJPY": "USDJPY=X", "BTCUSD": "BTC-USD"}

def get_price_twelvedata(pair):
    if not TWELVE_KEY:
        return None
    try:
        sym = TWELVE_MAP.get(pair)
        r = requests.get(f"https://api.twelvedata.com/price?symbol={sym}&apikey={TWELVE_KEY}", timeout=5)
        if r.status_code == 200:
            d = r.json()
            if "price" in d:
                print(f"TWELVE OK {pair}={d['price']}", flush=True)
                return round(float(d["price"]), PAIR_INFO[pair]["decimals"])
    except Exception as e:
        print(f"TWELVE FAIL {pair}: {e}", flush=True)
    return None

def get_price_yahoo(pair):
    try:
        sym = YAHOO_MAP[pair]
        r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=1m", timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200:
            res = r.json()["chart"]["result"][0]
            closes = [c for c in res["indicators"]["quote"][0]["close"] if c is not None]
            if closes:
                print(f"YAHOO OK {pair}={closes[-1]}", flush=True)
                return round(float(closes[-1]), PAIR_INFO[pair]["decimals"])
    except Exception as e:
        print(f"YAHOO FAIL {pair}: {e}", flush=True)
    return None

def get_price(pair):
    # 1. Real Spot first
    p = get_price_twelvedata(pair)
    if p and p > 0:
        return p
    # 2. Yahoo Spot fallback (XAUUSD=X = Spot, NOT GC=F Futures)
    p = get_price_yahoo(pair)
    if p and p > 0:
        return p
    print(f"PRICE FAIL ALL {pair}", flush=True)
    return 0

def get_all_prices():
    return {p: get_price(p) for p in TWELVE_MAP}
