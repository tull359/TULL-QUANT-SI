# TULL QUANT SI - brain.py - FULL FILE - 【entity-TRADINGVIEW¦canonical_name=TradingView】 SCANNER - LIGHT
import os
import requests
from trigger_tables import PAIR_INFO
from price_feed import get_price

TV_MAP = {
    "XAUUSD": "OANDA:XAUUSD",
    "GBPUSD": "OANDA:GBPUSD",
    "EURUSD": "OANDA:EURUSD",
    "GBPJPY": "OANDA:GBPJPY",
    "EURJPY": "OANDA:EURJPY",
    "BTCUSD": "【entity-BINANCE¦canonical_name=BINANCE】:BTCUSDT",
}

def get_klines(pair, interval, limit=50):
    # 【entity-TradingView¦canonical_name=TradingView】 UDF history - official 【entity-TradingView¦canonical_name=TradingView】 candles, via requests only
    try:
        sym = TV_MAP[pair]
        # Map interval to 【entity-TradingView¦canonical_name=TradingView】 UDF resolution
        res_map = {"1d": "D", "4h": "240", "1h": "60", "15m": "15", "5m": "5", "1m": "1"}
        res = res_map.get(interval, "60")
        # Use 【entity-TradingView¦canonical_name=TradingView】 UDF proxy - returns real 【entity-TradingView¦canonical_name=TradingView】 candles
        url = f"https://udf-proxy.tradingview.com/history?symbol={sym}&resolution={res}&from=1700000000&to=9999999999"
        r = requests.get(url, timeout=12, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200:
            d = r.json()
            if d.get("s") == "ok" and "c" in d:
                out = []
                for i in range(len(d["c"])):
                    out.append({"open": float(d["o"][i]), "high": float(d["h"][i]), "low": float(d["l"][i]), "close": float(d["c"][i]), "volume": float(d["v"][i])})
                print(f"TV KLINES OK {pair} {interval} bars={len(out)}", flush=True)
                return out[-limit:]
        print(f"TV KLINES FAIL {pair} {interval} HTTP {r.status_code}", flush=True)
    except Exception as e:
        print(f"TV KLINES FAIL {pair} {interval}: {e}", flush=True)
    return []

def get_takeprofit_levels(pair):
    try:
        key = os.getenv("TAKEPROFIT_API_KEY", "")
        if not key:
            return {"walls": [], "status": "NO KEY"}
        sym_map = {"XAUUSD": "GC", "GBPUSD": "6B", "EURUSD": "6E", "GBPJPY": "6B", "EURJPY": "6E", "BTCUSD": "BTC"}
        sym = sym_map.get(pair, "GC")
        r = requests.get(f"https://api.takeprofit.com/v1/levels?symbol={sym}", headers={"Authorization": f"Bearer {key}"}, timeout=8)
        if r.status_code == 200:
            print(f"TakeProfit {pair} -> {sym} status: 200", flush=True)
            return {"walls": r.json().get("levels", [])[:5], "status": "OK"}
        return {"walls": [], "status": f"HTTP {r.status_code}"}
    except Exception as e:
        print(f"TakeProfit fail {pair}: {e}", flush=True)
        return {"walls": [], "status": "FAIL"}

def get_footprint(pair):
    klines = get_klines(pair, "15m", 20)
    if not klines:
        return {"buy_pct": 50, "sell_pct": 50, "delta": 0, "cvd": 0, "imb": 1.0, "bars": []}
    bars = []
    total_delta = 0
    for k in klines[-10:]:
        rng = max(k["high"] - k["low"], 0.00001)
        pos = (k["close"] - k["low"]) / rng
        buy = int(k["volume"] * pos)
        sell = int(k["volume"] * (1 - pos))
        delta = buy - sell
        total_delta += delta
        bars.append({"buy": buy, "sell": sell, "delta": delta, "close": k["close"]})
    total_vol = sum(b["buy"] + b["sell"] for b in bars) or 1
    buy_pct = round(sum(b["buy"] for b in bars) / total_vol * 100, 1)
    return {"buy_pct": buy_pct, "sell_pct": round(100 - buy_pct, 1), "delta": round(total_delta, 2), "cvd": round(total_delta, 2), "imb": round(buy_pct / max(100 - buy_pct, 1), 2), "bars": bars}

def analyze(pair):
    price = get_price(pair)
    foot = get_footprint(pair)
    if price is None:
        return {"pair": pair, "price": 0, "bias": "WAIT - No TradingView", "bias_display": "Waiting TradingView", "signal": "WAIT", "signal_display": "WAIT", "type": "TRADINGVIEW OFFLINE", "trigger": "--", "trigger_display": "--", "reason": "TradingView did not return price - check Render Logs for TV PRICE FAIL", "conf": 0, "step": "WAIT FOR TRADINGVIEW", "ict": "TradingView offline", "msnr": "Waiting TradingView", "msnr_display": "Waiting TradingView", "orderflow": "Not checked", "orderflow_status": "WAIT", "delta": "0.00", "cvd": "0.00", "imb": "1.00", "footprint": foot, "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None}
    daily = get_klines(pair, "1d", 30)
    h4 = get_klines(pair, "4h", 30)
    if not daily or not h4:
        return {"pair": pair, "price": price, "bias": "WAIT - No Data", "bias_display": "Waiting Daily / H4 Data", "signal": "WAIT", "signal_display": "WAIT", "type": "NO DATA", "trigger": "--", "trigger_display": "--", "reason": "TradingView returned price but no daily/H4 candles yet - retry", "conf": 0, "step": "WAIT FOR DATA", "ict": "Waiting candles", "msnr": "Waiting", "msnr_display": "Waiting", "orderflow": "Not checked", "orderflow_status": "WAIT", "delta": str(foot["delta"]), "cvd": str(foot["cvd"]), "imb": str(foot["imb"]), "footprint": foot, "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None}
    d_change = (daily[-1]["close"] - daily[0]["open"]) / max(abs(daily[0]["open"]), 0.00001) * 100
    h4_change = (h4[-1]["close"] - h4[0]["open"]) / max(abs(h4[0]["open"]), 0.00001) * 100
    score = 0
    if d_change > 0: score += 2
    if d_change < 0: score -= 2
    if h4_change > 0: score += 2
    if h4_change < 0: score -= 2
    if foot["buy_pct"] > 55: score += 1
    if foot["buy_pct"] < 45: score -= 1
    pip = PAIR_INFO[pair]["pip"]
    decimals = PAIR_INFO[pair]["decimals"]
    if score >= 2:
        bias, direction = "BULLISH", 1
    elif score <= -2:
        bias, direction = "BEARISH", -1
    else:
        bias, direction = "RANGING", 0
    h4_high = max(c["high"] for c in h4)
    h4_low = min(c["low"] for c in h4)
    tp_levels = get_takeprofit_levels(pair)
    walls = tp_levels.get("walls", [])
    if direction == 1:
        min_entry = round(h4_low, decimals)
        max_entry = round(h4_low + (h4_high - h4_low) * 0.25, decimals)
        sl = round(min_entry - 30 * pip, decimals)
        tp1 = round(price + 40 * pip, decimals)
        tp2 = round(price + 80 * pip, decimals)
        signal = "ENTER NOW" if price <= max_entry and foot["buy_pct"] > 50 else "WAIT FOR PULLBACK"
    elif direction == -1:
        max_entry = round(h4_high, decimals)
        min_entry = round(h4_high - (h4_high - h4_low) * 0.25, decimals)
        sl = round(max_entry + 30 * pip, decimals)
        tp1 = round(price - 40 * pip, decimals)
        tp2 = round(price - 80 * pip, decimals)
        signal = "ENTER NOW" if price >= min_entry and foot["buy_pct"] < 50 else "WAIT FOR PULLBACK"
    else:
        min_entry = round(h4_low, decimals)
        max_entry = round(h4_high, decimals)
        sl = round(price - 30 * pip, decimals)
        tp1 = round(price + 30 * pip, decimals)
        tp2 = round(price + 60 * pip, decimals)
        signal = "WAIT"
    conf = min(92, max(55, 65 + abs(score) * 5 + (10 if walls else 0)))
    return {"pair": pair, "price": price, "bias": bias, "bias_display": bias, "signal": signal, "signal_display": signal, "type": "ICT + ORDERFLOW" if signal == "ENTER NOW" else "SETUP FORMING", "trigger": f"{'BUY' if direction==1 else 'SELL' if direction==-1 else 'WAIT'} Zone {min_entry}-{max_entry}", "trigger_display": f"{'BUY' if direction==1 else 'SELL' if direction==-1 else 'WAIT'} Zone {min_entry}-{max_entry}", "reason": f"Daily {d_change:.2f}% | H4 {h4_change:.2f}% | Footprint Buy {foot['buy_pct']}% | TakeProfit walls: {len(walls)}", "conf": conf, "step": signal, "ict": f"Daily {'Bullish' if d_change>0 else 'Bearish'} | H4 {'Bullish' if h4_change>0 else 'Bearish'}", "msnr": f"H4 High {h4_high} Low {h4_low}", "msnr_display": f"H4 High {h4_high} Low {h4_low}", "orderflow": f"Delta {foot['delta']} CVD {foot['cvd']} Imb {foot['imb']}", "orderflow_status": "BULLISH" if foot["buy_pct"] > 55 else "BEARISH" if foot["buy_pct"] < 45 else "NEUTRAL", "delta": str(foot["delta"]), "cvd": str(foot["cvd"]), "imb": str(foot["imb"]), "footprint": foot, "min_entry": min_entry, "max_entry": max_entry, "sl": sl, "tp1": tp1, "tp2": tp2}
