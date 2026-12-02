# TULL QUANT SI - price_feed.py - FIXED - 【entity-TradingView¦canonical_name=TradingView】 GET - works on Render
import requests
from trigger_tables import PAIR_INFO

TV_MAP = {
    "XAUUSD": "OANDA:XAUUSDu",
    "GBPUSD": "OANDA:GBPUSD",
    "EURUSD": "OANDA:EURUSD",
    "GBPJPY": "OANDA:GBPJPY",
    "EURJPY": "OANDA:EURJPY",
    "BTCUSD": "【entity-BINANCE¦canonical_name=BINANCE】:BTCUSDT",
}

def get_price(pair):
    try:
        sym = TV_MAP[pair]
        # 【entity-TradingView¦canonical_name=TradingView】 Scanner - GET method, this is the one that works, not POST
        r = requests.get(
            "https://scanner.tradingview.com/symbol",
            params={"symbol": sym, "fields": "close"},
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        if r.status_code == 200:
            d = r.json()
            price = float(d.get("close"))
            decimals = PAIR_INFO[pair]["decimals"]
            print(f"TV PRICE OK {pair} = {price}", flush=True)
            return round(price, decimals)
        print(f"TV PRICE FAIL {pair} HTTP {r.status_code}", flush=True)
    except Exception as e:
        print(f"TV PRICE FAIL {pair}: {e}", flush=True)
    return None

def get_all_prices():
    return {p: get_price(p) for p in TV_MAP}
