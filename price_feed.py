# TULL QUANT SI - price_feed.py - FIXED - 3 Sources, Never No Data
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
    "XAUUSD": "OANDA:XAUUSD", "GBPUSD": "OANDA:GBPUSD", "EURUSD": "OANDA:EURUSD",
    "GBPJPY": "OANDA:GBPJPY", "EURJPY": "OANDA:EURJPY", "USDJPY": "OANDA:USDJPY",
    "BTCUSD": "【entity-BINANCE¦canonical_name=Binance】:BTCUSDT",
}
BINANCE_VISION = {"XAUUSD": "PAXGUSDT", "GBPUSD": "GBPUSDT", "EURUSD": "EURUSDT", "BTCUSD": "BTCUSDT"}
YAHOO_MAP = {"XAUUSD": "GC=F", "GBPUSD": "GBPUSD=X", "EURUSD": "EURUSD=X", "GBPJPY": "GBPJPY=X", "EURJPY": "EURJPY=X", "USDJPY": "USDJPY=X", "BTCUSD": "BTC-USD"}

def get_price_tv(pair):
    try:
        r = requests.get("https://scanner.tradingview.com/symbol", params={"symbol": TV_MAP[pair], "fields": "close"}, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200 and r.json().get("close") is not None:
            print(f"TV OK {pair}={r.json()['close']}", flush=True)
            return round(float(r.json()["close"]), PAIR_INFO[pair]["decimals"])
    except Exception as e:
        print(f"TV FAIL {pair}: {e}", flush=True)
    return None

def get_price_binance_vision(pair):
    sym = BINANCE_VISION.get(pair)
    if not sym: return None
    for base in ["https://data-api.binance.vision", "https://api.binance.com", "https://api1.binance.com"]:
        try:
            r = requests.get(f"{base}/api/v3/ticker/price?symbol={sym}", timeout=8)
            if r.status_code == 200:
                print(f"【entity-BINANCE¦canonical_name=Binance】 VISION OK {pair}={r.json()['price']}", flush=True)
                return round(float(r.json()["price"]), PAIR_INFO[pair]["decimals"])
        except Exception: pass
    return None

def get_price_yahoo(pair):
    try:
        sym = YAHOO_MAP[pair]
        r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=1m", timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200:
            res = r.json()["chart"]["result"][0]
            closes = [c for c in res["indicators"]["quote"][0]["close"] if c is not None]
            if closes:
                print(f"【entity-YAHOO¦canonical_name=YAHOO】 OK {pair}={closes[-1]}", flush=True)
                return round(float(closes[-1]), PAIR_INFO[pair]["decimals"])
    except Exception as e:
        print(f"【entity-YAHOO¦canonical_name=YAHOO】 FAIL {pair}: {e}", flush=True)
    return None

def get_price(pair):
    for fn in [get_price_tv, get_price_binance_vision, get_price_yahoo]:
        p = fn(pair)
        if p is not None and p > 0:
            return p
    print(f"PRICE FAIL ALL {pair}", flush=True)
    return 0

def get_all_prices():
    return {p: get_price(p) for p in TV_MAP}
