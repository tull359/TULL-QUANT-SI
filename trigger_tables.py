# Tull Quant SI - Trigger Tables
# What price action must do to trigger a signal

TRIGGERS = {
    "BTCUSD": {
        "buy_if_above": 90000,
        "watch_zone": "88000 - 90000",
        "note": "Break above 90k = momentum long"
    },
    "ETHUSD": {
        "buy_if_above": 3200,
        "watch_zone": "3000 - 3200",
        "note": "Break above 3200 = momentum long"
    },
    "XAUUSD": {
        "buy_if_above": 2650,
        "watch_zone": "2600 - 2650",
        "note": "Gold breakout, check USD"
    },
    "EURUSD": {
        "buy_if_above": 1.0850,
        "watch_zone": "1.0750 - 1.0850",
        "note": "Forex range breakout"
    },
    "GBPUSD": {
        "buy_if_above": 1.2700,
        "watch_zone": "1.2600 - 1.2700",
        "note": "Forex range breakout"
    },
    "SOLUSD": {
        "buy_if_above": 180,
        "watch_zone": "160 - 180",
        "note": "SOL momentum"
    },
}

def get_trigger(symbol):
    symbol = str(symbol).upper()
    # Clean TradingView symbols like BINANCE:BTCUSDT -> BTCUSD
    for key in TRIGGERS:
        if key in symbol or symbol in key:
            return TRIGGERS[key]
    return None

def check_trigger(symbol, price):
    trig = get_trigger(symbol)
    if not trig:
        return f"No trigger table for {symbol} yet - WATCH only"
    try:
        price = float(price)
    except:
        return "Invalid price"
    if price >= trig["buy_if_above"]:
        return f"✅ TRIGGER HIT for {symbol} above {trig['buy_if_above']} - {trig['note']}"
    else:
        return f"👀 {symbol} in WATCH ZONE {trig['watch_zone']} - Price now {price}"
