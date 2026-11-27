# Tull Quant SI - DYNAMIC Trigger Tables
# No fixed prices. Levels move WITH the price.

def get_dynamic_levels(price):
    """
    price = current live price
    Returns levels calculated as % from price
    This works for BTC, GOLD, FOREX - any symbol
    """
    try:
        price = float(price)
    except:
        return None

    if price == 0:
        return None

    # How far price usually moves - we use % not fixed numbers
    # Crypto moves more, Forex moves less - we auto-adjust
    if price > 1000:
        # BTC, ETH, GOLD, SOL - bigger moves
        breakout_pct = 0.015  # 1.5%
        watch_pct = 0.008     # 0.8%
    elif price > 100:
        # SOL, smaller coins
        breakout_pct = 0.02   # 2%
        watch_pct = 0.01
    else:
        # FOREX like EURUSD 1.08 - tiny moves matter
        breakout_pct = 0.003  # 0.3%
        watch_pct = 0.0015    # 0.15%

    return {
        "current": price,
        "buy_trigger": round(price * (1 + breakout_pct), 6),
        "watch_zone_top": round(price * (1 + watch_pct), 6),
        "watch_zone_bottom": round(price * (1 - watch_pct), 6),
        "support": round(price * (1 - breakout_pct), 6),
        "breakout_pct": breakout_pct * 100,
    }

def check_trigger(symbol, price, prev_price=None, day_high=None, day_low=None):
    """
    Dynamic check:
    - If we have day_high/day_low from 【entity-TradingView¦canonical_name=TradingView】, use that (BEST)
    - If not, use % from current price
    """
    try:
        price = float(price)
    except:
        return "Invalid price"

    symbol = str(symbol).upper()

    # BEST MODE: 【entity-TradingView¦canonical_name=TradingView】 sends us day_high / day_low
    if day_high and day_low:
        try:
            day_high = float(day_high)
            day_low = float(day_low)
            if price > day_high:
                return f"✅ BREAKOUT! {symbol} broke Day High {day_high} -> Price {price} - MOMENTUM LONG"
            if price < day_low:
                return f"🔻 BREAKDOWN! {symbol} broke Day Low {day_low} -> Price {price} - AVOID LONG"
            # Inside range - where is it?
            mid = (day_high + day_low) / 2
            if price > mid:
                return f"👀 {symbol} near Day High {day_high} - Price {price} - Getting ready, watch for breakout"
            else:
                return f"👀 {symbol} near Day Low {day_low} - Price {price} - Weak, wait"
        except:
            pass

    # MOMENTUM MODE: Compare to previous price
    if prev_price:
        try:
            prev_price = float(prev_price)
            change_pct = ((price - prev_price) / prev_price) * 100
            if change_pct >= 1.0:
                return f"🚀 {symbol} pumping +{change_pct:.2f}% - Price {price} - Momentum UP"
            if change_pct <= -1.0:
                return f"📉 {symbol} dumping {change_pct:.2f}% - Price {price} - Momentum DOWN"
            return f"😴 {symbol} flat {change_pct:.2f}% - Price {price} - No edge, wait"
        except:
            pass

    # FALLBACK: Show dynamic levels
    levels = get_dynamic_levels(price)
    return f"""👀 DYNAMIC LEVELS for {symbol}
Current: {levels['current']}
Buy Trigger if above: {levels['buy_trigger']} (+{levels['breakout_pct']}%)
Watch Zone: {levels['watch_zone_bottom']} - {levels['watch_zone_top']}
Support: {levels['support']}
Price moves, levels move with it. No fixed numbers!
"""

# For backwards compatibility
TRIGGERS = {}
def get_trigger(symbol):
    return None
