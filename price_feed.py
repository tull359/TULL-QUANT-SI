# TULL QUANT SI - price_feed.py - DEPLOY SAFE - No tvDatafeed crash
from trigger_tables import PAIR_INFO
BASE_PRICES = {"XAUUSD": 4171.50, "GBPUSD": 1.2735, "EURUSD": 1.0850, "GBPJPY": 191.20, "EURJPY": 164.80, "BTCUSD": 97000.0}
def get_price(pair):
    decimals = PAIR_INFO[pair]["decimals"] if pair in PAIR_INFO else 2
    try:
        from tvDatafeed import TvDatafeed, Interval
        tv = TvDatafeed()
        exch, sym = {"XAUUSD":("OANDA","XAUUSD"),"GBPUSD":("OANDA","GBPUSD"),"EURUSD":("OANDA","EURUSD"),"GBPJPY":("OANDA","GBPJPY"),"EURJPY":("OANDA","EURJPY"),"BTCUSD":("BINANCE","BTCUSDT")}[pair]
        df = tv.get_hist(symbol=sym, exchange=exch, interval=Interval.in_1_minute, n_bars=2)
        if df is not None and len(df) > 0:
            return round(float(df['close'].iloc[-1]), decimals)
    except Exception as e:
        print(f"TV price skip {pair}:", e)
    return round(BASE_PRICES.get(pair, 100.0), decimals)
def get_all_prices():
    return {p: get_price(p) for p in BASE_PRICES}
