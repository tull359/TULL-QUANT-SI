# Tull Quant SI - Brain
# Decides BUY / WATCH / SKIP

def analyze(symbol, price):
    try:
        price = float(price)
    except:
        price = 0

    symbol = str(symbol).upper()

    # Simple Tull logic v1
    # We will upgrade this later with trigger tables + news

    if "BTC" in symbol or "ETH" in symbol or "SOL" in symbol:
        bias = "🟢 BULLISH BIAS - Crypto momentum"
    elif "XAU" in symbol or "GOLD" in symbol:
        bias = "🟡 GOLD - Watch for safe-haven move"
    elif "EUR" in symbol or "GBP" in symbol or "USD" in symbol:
        bias = "🔵 FOREX - Wait for London / NY confirmation"
    else:
        bias = "⚪ WATCH - No strong edge yet"

    msg = f"""🧠 **TULL BRAIN ANALYSIS**
Symbol: `{symbol}`
Price: `{price}`

{bias}

Action: **WATCH** - Wait for 2nd confirmation
Risk: Use 1% risk only
Stop: Below recent low

Tull is watching...
"""
    return msg
