# orderflow.py - FIXED - 【entity-Binance¦canonical_name=Binance】 Vision + Capped Imb + Correct JPY Proxy
import requests

BINANCE_MAP = {"XAUUSD": "PAXGUSDT", "EURUSD": "EURUSDT", "GBPUSD": "GBPUSDT", "BTCUSD": "BTCUSDT", "EURJPY": "EURUSDT", "GBPJPY": "GBPUSDT", "USDJPY": "USDTUSD"}
BASES = ["https://data-api.binance.vision", "https://api.binance.com", "https://api1.binance.com"]

def _get(path, params):
    for base in BASES:
        try:
            r = requests.get(f"{base}{path}", params=params, timeout=8)
            if r.status_code == 200:
                return r.json()
        except Exception:
            continue
    return None

def _calc(buy, sell):
    total = buy + sell
    if total <= 0:
        return 50.0, 50.0, 1.0, 0.0
    buy_pct = round(buy / total * 100, 1)
    sell_pct = round(100 - buy_pct, 1)
    imb = round(1 + abs(buy - sell) / total, 2)
    if imb > 5.0: imb = 5.0
    return buy_pct, sell_pct, imb, round(buy - sell, 2)

def get_binance_symbol(pair):
    return BINANCE_MAP.get(pair, "BTCUSDT")

def get_wall_and_footprint_level(pair, zone_low, zone_high, direction, decimals):
    sym = get_binance_symbol(pair)
    is_proxy = pair in ["EURJPY", "GBPJPY", "USDJPY"]
    data = _get("/api/v3/depth", {"symbol": sym, "limit": 100})
    best_wall_price, best_wall_qty = None, 0
    if data and not is_proxy:
        book = data.get("asks", []) if direction == -1 else data.get("bids", [])
        for ps, qs in book:
            p, q = float(ps), float(qs)
            if zone_low <= p <= zone_high and q > best_wall_qty:
                best_wall_qty, best_wall_price = q, p
    trades = _get("/api/v3/aggTrades", {"symbol": sym, "limit": 500})
    level_stats = {}
    if trades:
        for t in trades:
            p, q = float(t["p"]), float(t["q"])
            pr = round(p, decimals)
            if not is_proxy and not (zone_low <= pr <= zone_high):
                continue
            if pr not in level_stats: level_stats[pr] = {"buy_vol": 0, "sell_vol": 0}
            if t.get("m"): level_stats[pr]["sell_vol"] += q
            else: level_stats[pr]["buy_vol"] += q
    best_delta_price, best_delta, best_buy, best_sell = None, -1, 0, 0
    for pr, s in level_stats.items():
        delta = s["buy_vol"] - s["sell_vol"]
        score = -delta if direction == -1 else delta
        if score > best_delta:
            best_delta, best_delta_price, best_buy, best_sell = score, pr, s["buy_vol"], s["sell_vol"]
    if is_proxy:
        entry_level = round((zone_low + zone_high) / 2, decimals)
        buy_pct, sell_pct, imb, delta = _calc(best_buy, best_sell)
        return {"entry_level": entry_level, "wall_price": None, "wall_qty": 0, "delta_price": entry_level, "delta": delta, "buy_pct": buy_pct, "sell_pct": sell_pct, "imb": imb, "wall_confirmed": False, "levels_checked": len(level_stats), "proxy": True}
    entry_level = best_wall_price if best_wall_price is not None else best_delta_price
    if entry_level is None: return None
    buy_pct, sell_pct, imb, delta = _calc(best_buy, best_sell)
    wall_confirmed = False
    if best_wall_price is not None and best_delta_price is not None:
        if abs(best_wall_price - best_delta_price) / max(entry_level, 0.00001) < 0.001:
            wall_confirmed = True
    return {"entry_level": round(entry_level, decimals), "wall_price": round(best_wall_price, decimals) if best_wall_price else None, "wall_qty": round(best_wall_qty, 2), "delta_price": round(best_delta_price, decimals) if best_delta_price else None, "delta": delta, "buy_pct": buy_pct, "sell_pct": sell_pct, "imb": imb, "wall_confirmed": wall_confirmed, "levels_checked": len(level_stats)}

def get_orderflow_summary(pair):
    sym = get_binance_symbol(pair)
    trades = _get("/api/v3/aggTrades", {"symbol": sym, "limit": 500})
    if not trades:
        return {"buy_pct": 50.0, "sell_pct": 50.0, "delta": 0, "imb": 1.0}
    buy = sum(float(t["q"]) for t in trades if not t.get("m"))
    sell = sum(float(t["q"]) for t in trades if t.get("m"))
    buy_pct, sell_pct, imb, delta = _calc(buy, sell)
    return {"buy_pct": buy_pct, "sell_pct": sell_pct, "delta": delta, "imb": imb}
