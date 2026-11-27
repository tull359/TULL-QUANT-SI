# Tull Quant SI - Price Feed
# Gets live price from Binance (free, no API key needed)

import requests

def get_price(symbol="BTCUSDT"):
    """
    symbol examples: BTCUSDT, ETHUSDT, SOLUSDT
    Returns live price or None
    """
    try:
        symbol = str(symbol).upper().replace("/", "").replace(":", "")
        # Clean: BTCUSD -> BTCUSDT, XAUUSD -> not on Binance, will fail gracefully
        if symbol in ["BTCUSD", "BTC"]:
            symbol = "BTCUSDT"
        if symbol in ["ETHUSD", "ETH"]:
            symbol = "ETHUSDT"
        if symbol in ["SOLUSD", "SOL"]:
            symbol = "SOLUSDT"

        url = f"https://api.binance.com/api/v3/ticker/price?symbol={symbol}"
        r = requests.get(url, timeout=10)
        data = r.json()
        return float(data["price"])
    except Exception as e:
        print(f"Price feed error for {symbol}:", e)
        return None

def get_24h_stats(symbol="BTCUSDT"):
    """Returns 24h high, low, change % - PERFECT for dynamic triggers"""
    try:
        symbol = str(symbol).upper().replace("/", "").replace(":", "")
        if symbol in ["BTCUSD", "BTC"]:
            symbol = "BTCUSDT"
        if symbol in ["ETHUSD", "ETH"]:
            symbol = "ETHUSDT"
        if symbol in ["SOLUSD", "SOL"]:
            symbol = "SOLUSDT"

        url = f"https://api.binance.com/api/v3/ticker/24hr?symbol={symbol}"
        r = requests.get(url, timeout=10)
        d = r.json()
        return {
            "symbol": symbol,
            "price": float(d["lastPrice"]),
            "high": float(d["highPrice"]),
            "low": float(d["lowPrice"]),
            "change_pct": float(d["priceChangePercent"]),
        }
    except Exception as e:
        print("24h stats error:", e)
        return None

# Test
if __name__ == "__main__":
    print(get_24h_stats("BTCUSDT"))
