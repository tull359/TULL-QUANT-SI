# TULL QUANT SI - price_feed.py - TRADINGVIEW OFFICIAL SCANNER - LIGHT - NO tvDatafeed - NO YAHOO - NO FAKE
import requests
from trigger_tables import PAIR_INFO

TV_MAP = {
    "XAUUSD": "OANDA:XAUUSD",
    "GBPUSD": "OANDA:GBPUSD",
    "EURUSD": "OANDA:EURUSD",
    "GBPJPY": "OANDA:GBPJPY",
    "EURJPY": "OANDA:EURJPY",
    "BTCUSD": "【entity-BINANCE¦canonical_name=BINANCE】:BTCUSDT",
}

def get_price(pair):
    try:
        sym = TV_MAP[pair]
        # 【entity-TradingView¦canonical_name=TradingView】 Scanner - official 【entity-TradingView¦canonical_name=TradingView】 data, via requests only
        r = requests.post(
            "https://scanner.tradingview.com/symbol",
            params={"symbol": sym, "fields": "close,volume,change,high,low"},
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        if r.status_code == 200:
            data = r.json()
            price = float(data.get("close"))
            decimals = PAIR_INFO[pair]["decimals"]
            print(f"TV PRICE OK {pair} = {price}", flush=True)
            return round(price, decimals)
        else:
            print(f"TV PRICE FAIL {pair} HTTP {r.status_code}", flush=True)
    except Exception as e:
        print(f"TV PRICE FAIL {pair}: {e}", flush=True)
    return None

def get_all_prices():
    return {p: get_price(p) for p in TV_MAP}
