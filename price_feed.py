# TULL QUANT SI - price_feed.py - FULL FILE - TRADINGVIEW REAL
import requests
from trigger_tables import PAIR_INFO

TV_MAP = {
    "XAUUSD": "OANDA:XAUUSD",
    "GBPUSD": "OANDA:GBPUSD",
    "EURUSD": "OANDA:EURUSD",
    "GBPJPY": "OANDA:GBPJPY",
    "EURJPY": "OANDA:EURJPY",
    "BTCUSD": "BINANCE:BTCUSDT",
}

def get_price(pair):
    try:
        sym = TV_MAP[pair]
        # TradingView Scanner - real endpoint, POST with JSON body
        payload = {"symbols": {"tickers": [sym], "columns": ["close"]}, "options": {"lang": "en"}}
        r = requests.post("https://scanner.tradingview.com/symbol", json=payload, timeout=10, headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"})
        if r.status_code == 200:
            d = r.json()
            # Scanner returns data[0].d[0] = close
            if "data" in d and len(d["data"]) > 0:
                price = float(d["data"][0]["d"][0])
                decimals = PAIR_INFO[pair]["decimals"]
                print(f"TV PRICE OK {pair} = {price}", flush=True)
                return round(price, decimals)
        print(f"TV PRICE FAIL {pair} HTTP {r.status_code} body {r.text[:200]}", flush=True)
    except Exception as e:
        print(f"TV PRICE FAIL {pair}: {e}", flush=True)
    return None

def get_all_prices():
    return {p: get_price(p) for p in TV_MAP}
