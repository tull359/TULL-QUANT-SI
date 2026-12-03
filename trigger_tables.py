# Tull SI - trigger_tables.py - V12.1 - GOLD + BTC - 【entity-TradingView¦canonical_name=TradingView】 Price + BEST
PAIRS = ["XAUUSD", "BTCUSD"]

PAIR_NAMES = {
    "XAUUSD": "Gold",
    "BTCUSD": "Bitcoin",
}

# ===== 【entity-TRADINGVIEW¦canonical_name=TradingView】 - ONLY PRICE SOURCE - GOLD + BTC =====
# XAUUSD = OANDA:XAUUSD (Spot, same as broker)
# BTCUSD = BINANCE:BTCUSD (Spot)
TV_SYMBOLS = {
    "XAUUSD": "OANDA:XAUUSD",
    "BTCUSD": "BINANCE:BTCUSD",
}

# For chart widget in main.py
TV_CHART_SYMBOLS = {
    "XAUUSD": "OANDA:XAUUSD",
    "BTCUSD": "BINANCE:BTCUSD",
}

# V12.1: Use SPOT not Futures
# GC=F was Futures = ~$20 higher than broker
# XAUUSD=X is Spot = same as broker
# Candles still from 【entity-Yahoo¦canonical_name=Yahoo】 for logic, price is 【entity-TradingView¦canonical_name=TradingView】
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

# ===== BEST V12.1 CONFIG =====
# Sweep + ChoCH + FVG 50% + SMA 20/50 + TAP + Session + News
BEST_CONFIG = {
    "XAUUSD": {
        "sl_buffer": 8.0,
        "tp_min": 12.0,
        "decimals": 2,
        "sma_short": 20,
        "sma_long": 50,
        "fvg_tolerance": 4.8,  # 60% of SL buffer
        "session": "London 10am-1pm / NY 3:30-6pm Kampala",
        "timeframe": "M30",
    },
    "BTCUSD": {
        "sl_buffer": 150.0,
        "tp_min": 300.0,
        "decimals": 2,
        "sma_short": 20,
        "sma_long": 50,
        "fvg_tolerance": 90.0,  # 60% of SL buffer
        "session": "London 10am-1pm / NY 3:30-6pm Kampala",
        "timeframe": "M30",
    },
}

# Session times - Kampala time (UTC+3)
SESSIONS = {
    "LONDON": {"start": (10, 0), "end": (13, 0), "label": "London"},
    "NEW_YORK": {"start": (15, 30), "end": (18, 0), "label": "New York"},
}

# News that blocks trading - 30 mins before/after
NEWS_BLOCK_MINUTES = 30
