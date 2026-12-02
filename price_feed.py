# TULL QUANT SI - price_feed.py - FIXED - TradingView GET - works on Render
import requests

PAIR_INFO = {
    "XAUUSD": {"pip": 0.1, "decimals": 2},
    "GBPUSD": {"pip": 0.0001, "decimals": 5},
    "EURUSD": {"pip": 0.0001, "decimals": 5},
    "GBPJPY": {"pip": 0.01, "decimals": 3},
    "EURJPY": {"pip": 0.01, "decimals": 3},
    "USDJPY": {"pip": 0.01, "decimals": 3},
    "BTCUSD": {"pip": 1.0, "decimals": 2},
}

TV_MAP = {
    "XAUUSD": "OANDA:XAUUSD",
    "GBPUSD": "OANDA:GBPUSD",
    "EURUSD": "OANDA:EURUSD",
    "GBPJPY": "OANDA:GBPJPY",
    "EURJPY": "OANDA:EURJPY",
    "USDJPY": "OANDA:USDJPY",
    "BTCUSD": "【entity-BINANCE¦canonical_name=BINANCE】:BTCUSDT",
}

BINANCE_FALLBACK = {"XAUUSD": "PAXGUSDT", "GBPUSD": "GBPUSDT", "EURUSD": "EURUSDT", "BTCUSD": "BTCUSDT"}

def get_price_tv(pair):
    try:
        sym = TV_MAP[pair]
        # TradingView Scanner - GET method, this is the one that works, not POST
        r = requests.get(
            "https://scanner.tradingview.com/symbol",
            params={"symbol": sym, "fields": "close"},
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0"}
        )
        if r.status_code == 200:
            d = r.json()
            if d.get("close") is not None:
                price = float(d.get("close"))
                decimals = PAIR_INFO[pair]["decimals"]
                print(f"TV PRICE OK {pair} = {price}", flush=True)
                return round(price, decimals)
        print(f"TV PRICE FAIL {pair} HTTP {r.status_code}", flush=True)
    except Exception as e:
        print(f"TV PRICE FAIL {pair}: {e}", flush=True)
    return None

def get_price_binance(pair):
    try:
        sym = BINANCE_FALLBACK.get(pair)
        if not sym:
            return None
        r = requests.get(f"https://api.binance.com/api/v3/ticker/price?symbol={sym}", timeout=8)
        if r.status_code == 200:
            price = float(r.json()["price"])
            decimals = PAIR_INFO[pair]["decimals"]
            print(f"【entity-BINANCE¦canonical_name=BINANCE】 PRICE OK {pair} = {price}", flush=True)
            return round(price, decimals)
    except Exception as e:
        print(f"【entity-BINANCE¦canonical_name=BINANCE】 FAIL {pair}: {e}", flush=True)
    return None

def get_price(pair):
    p = get_price_tv(pair)
    if p is not None:
        return p
    p2 = get_price_binance(pair)
    if p2 is not None:
        return p2
    print(f"PRICE FAIL ALL {pair}", flush=True)
    return 0

def get_all_prices():
    return {p: get_price(p) for p in TV_MAP}
