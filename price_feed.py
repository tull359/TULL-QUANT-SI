# TULL QUANT SI - price_feed.py - FULL FILE - TRADINGVIEW ONLY - NO FAKE PRICE - NO YAHOO
from trigger_tables import PAIR_INFO

TV_MAP = {
    "XAUUSD": ("OANDA", "XAUUSD"),
    "GBPUSD": ("OANDA", "GBPUSD"),
    "EURUSD": ("OANDA", "EURUSD"),
    "GBPJPY": ("OANDA", "GBPJPY"),
    "EURJPY": ("OANDA", "EURJPY"),
    "BTCUSD": ("【entity-BINANCE¦canonical_name=BINANCE】", "BTCUSDT"),
}

def get_price(pair):
    try:
        from tvDatafeed import TvDatafeed, Interval
        tv = TvDatafeed()
        exch, sym = TV_MAP[pair]
        df = tv.get_hist(symbol=sym, exchange=exch, interval=Interval.in_1_minute, n_bars=2)
        if df is not None and len(df) > 0:
            price = float(df['close'].iloc[-1])
            decimals = PAIR_INFO[pair]["decimals"]
            print(f"TV PRICE OK {pair} = {price}", flush=True)
            return round(price, decimals)
    except Exception as e:
        print(f"TV PRICE FAIL {pair}: {e}", flush=True)
    return None

def get_all_prices():
    return {p: get_price(p) for p in TV_MAP}
