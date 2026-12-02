# TULL QUANT SI - takeprofit_feed.py - ALL PAIRS via FUTURES - Real Walls
import os, requests
API_KEY = os.environ.get("TAKEPROFIT_API_KEY", "")
BASE = "https://public-api.takeprofit.com/api/v1/marketdata"
TP_MAP = {
    "XAUUSD": ("COMEX", "GC"),
    "GBPUSD": ("CME", "6B"),
    "EURUSD": ("CME", "6E"),
    "GBPJPY": ("CME", "6B"),
    "EURJPY": ("CME", "6E"),
    "BTCUSD": ("CME", "MBT"),
}
def get_tp_walls(pair):
    if not API_KEY:
        print("No TAKEPROFIT_API_KEY yet - using TradingView")
        return None
    exch, sym = TP_MAP.get(pair, ("CME", "6E"))
    try:
        headers = {"x-api-key": API_KEY}
        r = requests.get(f"{BASE}/footprint", headers=headers, params={"exchange": exch, "symbol": sym, "timeframe": "5m", "limit": 5}, timeout=10)
        print(f"TakeProfit {pair} -> {exch} {sym} status:", r.status_code)
        if r.status_code != 200:
            print(r.text[:400])
            return None
        data = r.json()
        profiles = data if isinstance(data, list) else data.get("data", [])
        if not profiles:
            return None
        last = profiles[-1]
        rows = last.get("rows", last.get("profiles", []))
        if not rows:
            return None
        walls = sorted(rows, key=lambda x: x.get("volume", 0), reverse=True)[:5]
        return [{"price": w.get("price"), "volume": w.get("volume"), "buy": w.get("buyVolume"), "sell": w.get("sellVolume")} for w in walls]
    except Exception as e:
        print(f"TakeProfit fail {pair}:", e)
        return None
def get_tp_order_flow(pair, direction, price):
    walls = get_tp_walls(pair)
    if not walls:
        return None
    above = [w for w in walls if w["price"] and w["price"] > price]
    below = [w for w in walls if w["price"] and w["price"] < price]
    biggest_above = max(above, key=lambda x: x["volume"]) if above else None
    biggest_below = max(below, key=lambda x: x["volume"]) if below else None
    if direction == "BUY":
        if biggest_below and (not biggest_above or biggest_below["volume"] > biggest_above["volume"]*1.2):
            return True, f"TakeProfit REAL ✅ Big BUY Wall BELOW at {biggest_below['price']} vol {biggest_below['volume']} - Support holding", walls
        return False, f"TakeProfit NO ❌ Biggest wall ABOVE at {biggest_above['price'] if biggest_above else '--'} - Will block BUY", walls
    else:
        if biggest_above and (not biggest_below or biggest_above["volume"] > biggest_below["volume"]*1.2):
            return True, f"TakeProfit REAL ✅ Big SELL Wall ABOVE at {biggest_above['price']} vol {biggest_above['volume']} - Resistance holding", walls
        return False, f"TakeProfit NO ❌ Biggest wall BELOW at {biggest_below['price'] if biggest_below else '--'} - Will block SELL", walls
