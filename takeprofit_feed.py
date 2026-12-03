# Tull SI - trigger_tables.py V12.5 - MAJOR + MINOR
PAIRS = ["XAUUSD", "BTCUSD"]

PAIR_NAMES = {
    "XAUUSD": "GOLD",
    "BTCUSD": "BITCOIN",
}

TV_SYMBOLS = {
    "XAUUSD": "OANDA:XAUUSD",
    "BTCUSD": "BINANCE:BTCUSD",
}

YF_TICKERS = {
    "XAUUSD": "GC=F",
    "BTCUSD": "BTC-USD",
}

# Max distance from entry before signal expires
MAX_ENTRY_DISTANCE = {
    "XAUUSD": 4.0,
    "BTCUSD": 60.0,
}
