# TULL QUANT SI - trigger_tables.py - V10.1 GOLD SPOT + BTC
PAIRS = ["XAUUSD", "BTCUSD"]

PAIR_NAMES = {
    "XAUUSD": "Gold",
    "BTCUSD": "Bitcoin",
}

# V10.1 FIX: Use SPOT not Futures
# GC=F was Futures = ~$20 higher than your broker XAUUSDm
# XAUUSD=X is Spot = same as broker
YF_TICKERS = {
    "XAUUSD": "XAUUSD=X",
    "BTCUSD": "BTC-USD",
}

# Max distance price can be from Entry before signal is DEAD
# If price moved this far, don't chase it
MAX_ENTRY_DISTANCE = {
    "XAUUSD": 8.0,
    "BTCUSD": 150.0,
}
