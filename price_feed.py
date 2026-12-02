# TULL QUANT SI - price_feed.py - TRADINGVIEW BACKGROUND ONLY - NO BINANCE
from trigger_tables import PAIR_INFO
BASE_PRICES = {"XAUUSD": 4171.50, "GBPUSD": 1.2735, "EURUSD": 1.0850, "GBPJPY": 191.20, "EURJPY": 164.80, "BTCUSD": 97000.0}
TV_MAP = {"XAUUSD": ("OANDA", "XAUUSD"), "GBPUSD": ("OANDA", "GBPUSD"), "EURUSD": ("OANDA", "EURUSD"), "GBPJPY": ("OANDA", "GBPJPY"), "EURJPY": ("OANDA", "EURJPY"), "BTCUSD": (" BINANCE", "BTCUSDT")}
_tv = None
def get_tv():
    global _tv
    if _tv is None:
        try:
            from tvDatafeed import TvDatafeed
            _tv = TvDatafeed()
            print("TradingView CONNECTED ✅ - Background")
        except Exception as e:
            print(" TradingView fail:", e)
            _tv = False
    return _tv if _tv else None
def get_tv_price(pair):
    tv = get_tv()
    if not tv:
        return None
    try:
        from tvDatafeed import Interval
        exch, sym = TV_MAP[pair]
        df = tv.get_hist(symbol=sym, exchange=exch, interval=Interval.in_1_minute, n_bars=2)
        if df is not None and len(df) > 0:
            return float(df['close'].iloc[-1])
    except Exception as e:
        print(f"TV price fail {pair}:", e)
    return None
def get_price(pair):
    decimals = PAIR_INFO[pair]["decimals"] if pair in PAIR_INFO else 2
    p = get_tv_price(pair)
    if p is not None:
        return round(p, decimals)
    return round(BASE_PRICES.get(pair, 100.0), decimals)
def get_all_prices():
    return {p: get_price(p) for p in BASE_PRICES}
