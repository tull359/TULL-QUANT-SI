# orderflow.py - 【entity-Binance¦canonical_name=Binance】 Order Flow - Real Footprint Level, No Key - MODE B STRICT
import requests

BINANCE_MAP = {
    "XAUUSD": "PAXGUSDT",
    "EURUSD": "EURUSDT",
    "GBPUSD": "GBPUSDT",
    "BTCUSD": "BTCUSDT",
    "EURJPY": "EURUSDT",
    "GBPJPY": "GBPUSDT",
}

def get_binance_symbol(pair):
    return BINANCE_MAP.get(pair, "BTCUSDT")

def get_wall_and_footprint_level(pair, zone_low, zone_high, direction, decimals):
    """
    Returns ONE exact entry level inside the zone.
    direction: 1 = buy, -1 = sell
    Logic: Find price in zone with biggest wall + biggest delta flip
    """
    sym = get_binance_symbol(pair)
    try:
        # 1. Order Book - find Wall
        r = requests.get(f"https://api.binance.com/api/v3/depth?symbol={sym}&limit=1000", timeout=8)
        if r.status_code != 200:
            return None
        data = r.json()
        best_wall_price = None
        best_wall_qty = 0
        book = data.get("asks", []) if direction == -1 else data.get("bids", [])
        for price_str, qty_str in book:
            p = float(price_str)
            q = float(qty_str)
            if zone_low <= p <= zone_high:
                if q > best_wall_qty:
                    best_wall_qty = q
                    best_wall_price = p

        # 2. Recent Trades - Footprint Delta per price level
        r2 = requests.get(f"https://api.binance.com/api/v3/aggTrades?symbol={sym}&limit=1000", timeout=8)
        level_stats = {}
        if r2.status_code == 200:
            for t in r2.json():
                p = float(t["p"])
                q = float(t["q"])
                pr = round(p, decimals)
                if zone_low <= pr <= zone_high:
                    if pr not in level_stats:
                        level_stats[pr] = {"buy_vol": 0, "sell_vol": 0}
                    # m = True means buyer was maker = sell trade
                    if t.get("m"):
                        level_stats[pr]["sell_vol"] += q
                    else:
                        level_stats[pr]["buy_vol"] += q

        # Find level with strongest delta in our direction
        best_delta_price = None
        best_delta = 0
        best_buy = 0
        best_sell = 0
        for pr, s in level_stats.items():
            delta = s["buy_vol"] - s["sell_vol"]
            score = -delta if direction == -1 else delta
            if score > best_delta:
                best_delta = score
                best_delta_price = pr
                best_buy = s["buy_vol"]
                best_sell = s["sell_vol"]

        # 3. Decide final entry level: Wall wins if it exists, else Delta level
        entry_level = best_wall_price if best_wall_price is not None else best_delta_price
        if entry_level is None:
            return None

        total_vol = best_buy + best_sell
        buy_pct = round(best_buy / total_vol * 100, 1) if total_vol > 0 else 50
        sell_pct = round(100 - buy_pct, 1)
        imb = round(max(best_buy, best_sell) / max(min(best_buy, best_sell), 0.01), 2)

        # Wall confirmation: is there a wall near delta level?
        wall_confirmed = False
        if best_wall_price is not None and best_delta_price is not None:
            diff = abs(best_wall_price - best_delta_price)
            if diff / max(entry_level, 0.00001) < 0.001:
                wall_confirmed = True

        return {
            "entry_level": round(entry_level, decimals),
            "wall_price": round(best_wall_price, decimals) if best_wall_price else None,
            "wall_qty": round(best_wall_qty, 2),
            "delta_price": round(best_delta_price, decimals) if best_delta_price else None,
            "delta": round(best_buy - best_sell, 2),
            "buy_pct": buy_pct,
            "sell_pct": sell_pct,
            "imb": imb,
            "wall_confirmed": wall_confirmed,
            "levels_checked": len(level_stats),
        }
    except Exception as e:
        print(f"Orderflow fail {pair}: {e}", flush=True)
        return None

def get_orderflow_summary(pair):
    """Quick summary for display when no zone yet"""
    sym = get_binance_symbol(pair)
    try:
        r = requests.get(f"https://api.binance.com/api/v3/aggTrades?symbol={sym}&limit=500", timeout=8)
        if r.status_code != 200:
            return {"buy_pct": 50, "sell_pct": 50, "delta": 0, "imb": 1.0}
        buy = 0
        sell = 0
        for t in r.json():
            q = float(t["q"])
            if t.get("m"):
                sell += q
            else:
                buy += q
        total = buy + sell or 1
        buy_pct = round(buy / total * 100, 1)
        imb = round(max(buy, sell) / max(min(buy, sell), 0.01), 2)
        return {"buy_pct": buy_pct, "sell_pct": round(100 - buy_pct, 1), "delta": round(buy - sell, 2), "imb": imb}
    except:
        return {"buy_pct": 50, "sell_pct": 50, "delta": 0, "imb": 1.0}
