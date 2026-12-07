import requests
from datetime import datetime, timedelta, timezone
from trigger_tables import PAIRS, MAX_ENTRY_DISTANCE
import time
from contextlib import suppress
CONFIG = {"XAUUSD": {"sl_major": 4.0, "tp_major": 8.0, "sl_minor": 2.0, "tp_minor": 4.0}, "BTCUSD": {"sl_major": 80.0, "tp_major": 160.0, "sl_minor": 40.0, "tp_minor": 80.0}}
NEWS_TIMES = [("2026-12-04T13:30:00Z", "NFP", ""), ("2026-12-10T13:30:00Z", "CPI", ""), ("2026-12-17T19:00:00Z", "FOMC", "")]
ACTIVE_SIGNALS = {}
ACTIVE_COUNTERS = {}
CACHED_ANALYSIS = {}
ENTRY_HISTORY = {}
LOCK_MINUTES = 60
def _fetch_fred(series):
 vals = []
 with suppress(Exception):
  r = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}", timeout=8, headers={"User-Agent": "Mozilla/5.0"})
  lines = [l.strip() for l in r.text.strip().splitlines() if l.strip()]
  for l in lines[1:]:
   parts = l.split(",")
   if len(parts) >= 2 and parts[1] not in ("", "."):
    with suppress(Exception): vals.append(float(parts[1]))
  if len(vals) >= 2: return vals[-1], vals[-2], vals[-1] - vals[-2]
  if len(vals) == 1: return vals[0], vals[0], 0.0
 return None, None, 0.0
def _get_us_news_bias(event_name):
 e = (event_name or "").upper()
 if "NFP" in e:
  pn, pp, pc = _fetch_fred("PAYEMS"); un, up, uc = _fetch_fred("UNRATE")
  if pn is None and un is None: return "No Bias - US Data Fail"
  s = 0; rs = []
  if pc is not None:
   if pc < 0: s += 2; rs.append(f"Jobs FALLING PAYEMS {pp:.0f}k->{pn:.0f}k WEAK USD")
   elif pc < 100: s += 1; rs.append(f"Jobs WEAK PAYEMS +{pc:.0f}k WEAK USD")
   elif pc > 250: s -= 2; rs.append(f"Jobs STRONG PAYEMS +{pc:.0f}k STRONG USD")
   else: rs.append(f"Jobs OK PAYEMS +{pc:.0f}k")
  if uc is not None:
   if uc > 0.1: s += 2; rs.append(f"Unemployment UP {up:.1f}%->{un:.1f}% WEAK USD")
   elif uc > 0: s += 1; rs.append(f"Unemployment UP {un:.1f}% WEAK USD")
   elif uc < -0.1: s -= 1; rs.append(f"Unemployment DOWN {un:.1f}% STRONG USD")
  if s >= 2: return "BULLISH GOLD - BUY BIAS | " + " | ".join(rs) + " | Weak USD = Gold UP"
  if s <= -2: return "BEARISH GOLD - SELL BIAS | " + " | ".join(rs) + " | Strong USD = Gold DOWN"
  if s > 0: return "BULLISH GOLD - BUY BIAS | " + " | ".join(rs)
  if s < 0: return "BEARISH GOLD - SELL BIAS | " + " | ".join(rs)
  return "NEUTRAL - Mixed US Jobs | " + " | ".join(rs)
 if "CPI" in e:
  cn, cp, cc = _fetch_fred("CPIAUCSL")
  if cn is None: return "No Bias - CPI Data Fail"
  if cc > 0.4: return f"BEARISH GOLD - SELL BIAS | CPI HOT +{cc:.2f} Fed HAWKISH STRONG USD = Gold DOWN"
  if cc < 0.1: return f"BULLISH GOLD - BUY BIAS | CPI COOL +{cc:.2f} Fed can CUT WEAK USD = Gold UP"
  return f"NEUTRAL CPI +{cc:.2f} | No Strong Bias"
 if "FOMC" in e:
  fn, fp, fc = _fetch_fred("FEDFUNDS"); cn, cp, cc = _fetch_fred("CPIAUCSL"); un, up, uc = _fetch_fred("UNRATE"); s = 0; rs = []
  if fc is not None:
   if fc < 0: s += 2; rs.append(f"Fed CUTTING {fp:.2f}%->{fn:.2f}% DOVISH WEAK USD")
   elif fc > 0: s -= 2; rs.append(f"Fed HIKING {fp:.2f}%->{fn:.2f}% HAWKISH STRONG USD")
   else: rs.append(f"Fed HOLD {fn:.2f}%")
  if cc is not None:
   if cc < 0.1: s += 1; rs.append("Inflation COOLING -> Fed can CUT")
   elif cc > 0.4: s -= 1; rs.append("Inflation HOT -> Fed stays HAWKISH")
  if uc is not None and uc > 0.1: s += 1; rs.append(f"Jobs WEAK Unemployment UP {un:.1f}% -> Fed CUT pressure")
  if s >= 2: return "BULLISH GOLD - BUY BIAS | FOMC DOVISH | " + " | ".join(rs) + " | Weak USD = Gold UP"
  if s <= -2: return "BEARISH GOLD - SELL BIAS | FOMC HAWKISH | " + " | ".join(rs) + " | Strong USD = Gold DOWN"
  if s > 0: return "BULLISH GOLD - BUY BIAS | FOMC Leaning DOVISH | " + " | ".join(rs)
  if s < 0: return "BEARISH GOLD - SELL BIAS | FOMC Leaning HAWKISH | " + " | ".join(rs)
  return "NEUTRAL FOMC | " + " | ".join(rs)
 return "No Bias"
def _is_locked_expired(locked, now_ts):
 if not locked: return True
 if now_ts - locked.get("locked_at", 0) > LOCK_MINUTES * 60: return True
 return False
def _check_tp_sl_hit(locked, price):
 if not locked or locked.get("entry") is None: return None
 e = locked["entry"]; sl = locked.get("sl"); t1 = locked.get("tp1"); t2 = locked.get("tp2"); s = locked.get("signal", "")
 if "BUY" in s:
  if sl is not None and price <= sl: return "SL"
  if t2 is not None and price >= t2: return "TP"
  if t1 is not None and price >= t1: return "TP1"
 if "SELL" in s:
  if sl is not None and price >= sl: return "SL"
  if t2 is not None and price <= t2: return "TP"
  if t1 is not None and price <= t1: return "TP1"
 return None
def _entry_status_for(signal, entry, price, locked_entry_hit=False):
 if entry is None: return ("NO ENTRY", "No Entry", None)
 is_buy = "BUY" in signal; is_sell = "SELL" in signal
 if not is_buy and not is_sell: return ("WAITING FOR ENTRY", f"Entry GONNA BE {entry:.2f} - Price {price:.2f} is {abs(price-entry):.2f} away", None)
 if locked_entry_hit: return ("ENTRY HIT", f"Entry WAS {entry:.2f} - Price already touched it, trade LIVE", entry)
 hit = False
 if is_buy and price <= entry: hit = True
 if is_sell and price >= entry: hit = True
 if hit: return ("ENTRY HIT", f"Entry WAS {entry:.2f} - Price touched it at {price:.2f}, trade LIVE", entry)
 dist = abs(price - entry)
 return ("WAITING FOR ENTRY", f"Entry GONNA BE {entry:.2f} - Price {price:.2f} is {dist:.2f} away, still waiting", None)
def _current_m5_bucket():
 n = datetime.now(timezone.utc); return n.strftime("%Y-%m-%d %H:") + f"{(n.minute // 5) * 5:02d}"
def is_zone_mitigated(candles, top, bottom, direction):
 if not candles or len(candles) < 5: return False
 for c in candles[:-1][-80:]:
  if direction == 1 and c["close"] < bottom: return True
  if direction == -1 and c["close"] > top: return True
 return False
def mitigation_status(candles, top, bottom, direction):
 if is_zone_mitigated(candles, top, bottom, direction): return (True, "MITIGATED", "MITIGATED")
 return (False, "UNMITIGATED", "UNMITIGATED")
def get_gold_spot():
 with suppress(Exception):
  r = requests.get("https://data-asg.goldprice.org/dbXRates/USD", timeout=6, headers={"User-Agent": "Mozilla/5.0"}); p = float(r.json()["items"][0].get("curr", 0))
  if 1000 < p < 10000: return p, "GoldPrice.org"
 with suppress(Exception):
  r = requests.get("https://api.gold-api.com/price/XAU", timeout=6); p = float(r.json().get("price", 0))
  if 1000 < p < 10000: return p, "Gold-API"
 with suppress(Exception):
  r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=PAXGUSDT", timeout=6); p = float(r.json().get("price", 0))
  if 1000 < p < 10000: return p, "Binance PAXG"
 return 0, "Gold Spot Fail"
def get_btc_spot():
 with suppress(Exception):
  r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT", timeout=6); p = float(r.json().get("price", 0))
  if p > 1000: return p, "Binance BTCUSDT"
 with suppress(Exception):
  r = requests.get("https://api.coinbase.com/v2/prices/BTC-USD/spot", timeout=6); p = float(r.json()["data"]["amount"])
  if p > 1000: return p, "Coinbase BTC"
 return 0, "BTC Spot Fail"
def get_spot_price(pair="XAUUSD"):
 if pair == "XAUUSD":
  p, s = get_gold_spot()
  if p > 0: return p, s
 else:
  p, s = get_btc_spot()
  if p > 0: return p, s
 with suppress(Exception):
  m5 = fetch_candles(pair, "5m", 5)
  if m5 and m5[-1]["close"] > 0: return m5[-1]["close"], "Binance Candle"
 return 0, "No Price"
def _in_session():
 n = datetime.now(timezone.utc) + timedelta(hours=3); m = n.hour * 60 + n.minute
 if 600 <= m <= 780: return True, "London"
 if 930 <= m <= 1080: return True, "New York"
 return True, "Anytime"
def _in_news():
 n = datetime.now(timezone.utc)
 for t, name, bias in NEWS_TIMES:
  dt = datetime.fromisoformat(t.replace("Z", "+00:00")); d = (dt - n).total_seconds() / 60
  if -60 <= d <= 30:
   lb = _get_us_news_bias(name); return True, f"NEWS {name} | {lb}", lb
 for t, name, bias in NEWS_TIMES:
  dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
  if dt > n:
   lb = _get_us_news_bias(name); return False, f"NEXT NEWS {name} | {lb}", lb
 return False, None, "No News"
def fetch_from_binance_symbol(symbol, interval="5m", limit=200):
 with suppress(Exception):
  m = {"1m": "1m", "5m": "5m", "15m": "15m", "1h": "1h", "4h": "4h"}.get(interval, "5m"); r = requests.get("https://api.binance.com/api/v3/klines", params={"symbol": symbol, "interval": m, "limit": limit}, timeout=10); d = r.json()
  if not isinstance(d, list) or len(d) == 0: return []
  return [{"time": datetime.fromtimestamp(x[0] / 1000), "open": float(x[1]), "high": float(x[2]), "low": float(x[3]), "close": float(x[4]), "volume": float(x[5])} for x in d]
 return []
def fetch_candles(pair, interval="15m", days=5):
 lim = 200 if interval in ["1m", "5m", "15m"] else 100
 if pair == "BTCUSD":
  c = fetch_from_binance_symbol("BTCUSDT", interval, lim)
  if c: return c
  return []
 c = fetch_from_binance_symbol("PAXGUSDT", interval, lim)
 if c: return c
 c2 = fetch_from_binance_symbol("XAUTUSDT", interval, lim)
 if c2: return c2
 return []
def find_swings(candles, n=2):
 hi = []; lo = []
 for i in range(n, len(candles) - n):
  h = candles[i]["high"]; l = candles[i]["low"]
  if h == max(c["high"] for c in candles[i - n:i + n + 1]): hi.append((i, h))
  if l == min(c["low"] for c in candles[i - n:i + n + 1]): lo.append((i, l))
 return hi, lo
def detect_fvg(candles, tf="M5"):
 out = []
 for i in range(1, len(candles) - 1):
  a = candles[i - 1]; b = candles[i + 1]
  if a["high"] < b["low"]: out.append({"type": "FVG", "dir": 1, "top": round(b["low"], 2), "bottom": round(a["high"], 2), "mid": round((b["low"] + a["high"]) / 2, 2), "txt": f"{tf} FVG Bullish {a['high']:.2f}-{b['low']:.2f}"})
  if a["low"] > b["high"]: out.append({"type": "FVG", "dir": -1, "top": round(a["low"], 2), "bottom": round(b["high"], 2), "mid": round((a["low"] + b["high"]) / 2, 2), "txt": f"{tf} FVG Bearish {b['high']:.2f}-{a['low']:.2f}"})
 return out
def detect_sbr_rbs(candles, tf="M5"):
 if len(candles) < 10: return None
 hi, lo = find_swings(candles, 2)
 for idx, sh in reversed(hi[-6:]):
  for j in range(idx + 2, len(candles)):
   if candles[j]["close"] > sh: return {"price": sh, "kind": "RBS", "dir": 1, "txt": f"{tf} RBS {sh:.2f}"}
 for idx, sl in reversed(lo[-6:]):
  for j in range(idx + 2, len(candles)):
   if candles[j]["close"] < sl: return {"price": sl, "kind": "SBR", "dir": -1, "txt": f"{tf} SBR {sl:.2f}"}
 return None
def detect_ocl(candles, tf="M5"):
 if len(candles) < 20: return None
 w = candles[-50:]; mv = max(c["volume"] for c in w)
 if mv == 0: return None
 for c in reversed(w):
  if c["volume"] >= mv * 0.95: return {"price": c["close"], "txt": f"{tf} OCL {c['close']:.2f}"}
 return None
def detect_sr(candles, tf="M5"):
 hi, lo = find_swings(candles, 2); out = []
 if lo: out.append({"price": lo[-1][1], "type": "Support", "dir": 1, "txt": f"{tf} Support {lo[-1][1]:.2f}"})
 if hi: out.append({"price": hi[-1][1], "type": "Resistance", "dir": -1, "txt": f"{tf} Resistance {hi[-1][1]:.2f}"})
 return out
def detect_bos(candles, tf="M5"):
 if len(candles) < 12: return (0, None, "No BOS")
 hi, lo = find_swings(candles[:-3], 2)
 if not hi or not lo: return (0, None, "No BOS")
 ph = hi[-1][1]; pl = lo[-1][1]; cl = [c["close"] for c in candles[-3:]]
 if max(cl) > ph: return (1, ph, f"{tf} BOS UP Broke {ph:.2f}")
 if min(cl) < pl: return (-1, pl, f"{tf} BOS DOWN Broke {pl:.2f}")
 return (0, None, f"No BOS {tf} - {candles[-1]['close']:.2f} inside {pl:.2f}-{ph:.2f}")
def detect_htf_bias(candles):
 r = detect_bos(candles, "H1"); d = r[0]; t = r[2]
 if d == 1: return (1, f"H1 BOS Bullish - {t}")
 if d == -1: return (-1, f"H1 BOS Bearish - {t}")
 if len(candles) >= 10:
  if candles[-1]["close"] > candles[-10]["close"]: return (1, "H1 Bias Bullish")
  if candles[-1]["close"] < candles[-10]["close"]: return (-1, "H1 Bias Bearish")
 return (0, "H1 Bias Neutral")
def detect_third_tap(candles, direction):
 if len(candles) < 20: return (False, "No Trendline")
 hi, lo = find_swings(candles, 2); pts = lo if direction == 1 else hi
 if len(pts) < 3: return (False, "Less than 3 swings")
 (i1, y1), (i2, y2), (i3, y3) = pts[-3], pts[-2], pts[-1]
 if i2 == i1 or i3 == i2: return (False, "No Trendline")
 proj = y2 + ((y2 - y1) / (i2 - i1)) * (i3 - i2)
 if abs(y3 - proj) / max(abs(proj), 1) < 0.0015: return (True, f"3rd Tap {proj:.2f}")
 return (False, "No 3rd Tap")
def detect_candle(candles):
 if len(candles) < 2: return (0, "No Candle")
 p = candles[-2]; c = candles[-1]; body = abs(c["close"] - c["open"]); rng = c["high"] - c["low"]
 if rng == 0: return (0, "No Candle")
 lw = min(c["open"], c["close"]) - c["low"]; uw = c["high"] - max(c["open"], c["close"])
 if p["close"] < p["open"] and c["close"] > c["open"] and c["open"] <= p["close"] and c["close"] >= p["open"]: return (1, "Bullish Engulfing")
 if p["close"] > p["open"] and c["close"] < c["open"] and c["open"] >= p["close"] and c["close"] <= p["open"]: return (-1, "Bearish Engulfing")
 if lw > rng * 0.6 and body < rng * 0.3: return (1, "Hammer")
 if uw > rng * 0.6 and body < rng * 0.3: return (-1, "Shooting Star")
 if body < rng * 0.1: return (0, "Doji - Wait")
 return (0, "No Trigger Candle")
def detect_strong_ob(candles, direction):
 if len(candles) < 12: return (False, "No Strong OB")
 p = candles[-2]; c = candles[-1]; eng = False
 if direction == 1: eng = p["close"] < p["open"] and c["close"] > c["open"] and c["open"] <= p["close"] and c["close"] >= p["open"]
 else: eng = p["close"] > p["open"] and c["close"] < c["open"] and c["open"] >= p["close"] and c["close"] <= p["open"]
 if not eng: return (False, "No Engulfing OB")
 rl = min(x["low"] for x in candles[-11:-1]); rh = max(x["high"] for x in candles[-11:-1]); swept = (c["low"] < rl) if direction == 1 else (c["high"] > rh)
 if swept: return (True, "STRONG OB Engulf + Sweep")
 return (False, "Weak OB")
def get_all_levels(candles, tf):
 lv = []
 for s in detect_sr(candles, tf): lv.append({"dir": s["dir"], "type": f"{tf} {s['type']}", "price": s["price"], "top": s["price"] + 1, "bottom": s["price"] - 1, "mid": s["price"], "reason": s["txt"]})
 o = detect_ocl(candles, tf)
 if o:
  d = 1 if o["price"] < candles[-1]["close"] else -1; lv.append({"dir": d, "type": f"{tf} OCL", "price": o["price"], "top": o["price"] + 1, "bottom": o["price"] - 1, "mid": o["price"], "reason": o["txt"]})
 s = detect_sbr_rbs(candles, tf)
 if s: lv.append({"dir": s["dir"], "type": f"{tf} {s['kind']}", "price": s["price"], "top": s["price"] + 1, "bottom": s["price"] - 1, "mid": s["price"], "reason": s["txt"]})
 for f in detect_fvg(candles, tf)[-6:]: lv.append({"dir": f["dir"], "type": f"{tf} FVG", "price": f["mid"], "top": f["top"], "bottom": f["bottom"], "mid": f["mid"], "reason": f["txt"]})
 hi, lo = find_swings(candles, 2)
 for _, h in hi[-3:]: lv.append({"dir": -1, "type": f"{tf} Resistance", "price": h, "top": h + 1, "bottom": h - 1, "mid": h, "reason": f"{tf} Resistance {h:.2f}"})
 for _, l in lo[-3:]: lv.append({"dir": 1, "type": f"{tf} Support", "price": l, "top": l + 1, "bottom": l - 1, "mid": l, "reason": f"{tf} Support {l:.2f}"})
 return lv
def levels_inside(parent, child, ctf, direction):
 tol = 5.0 if ctf == "M15" else (3.0 if ctf == "M5" else 2.0); out = []
 for lv in get_all_levels(child, ctf):
  if lv["dir"] != direction: continue
  if parent["bottom"] - tol <= lv["mid"] <= parent["top"] + tol:
   if not mitigation_status(child, lv["top"], lv["bottom"], direction)[0]: out.append(lv)
 return sorted(out, key=lambda x: abs(x["mid"] - parent["mid"]))
def refine_to_fvg(zone, direction, candles_list):
 if not zone: return zone
 for candles, tfl in candles_list:
  if not candles: continue
  for f in detect_fvg(candles, tfl):
   if f["dir"] != direction: continue
   if zone["bottom"] - 2 <= f["mid"] <= zone["top"] + 2:
    if mitigation_status(candles, f["top"], f["bottom"], direction)[0]: continue
    return {"dir": direction, "mid": f["mid"], "top": f["top"], "bottom": f["bottom"], "type": f"REFINED FVG INSIDE {zone['type']} - {tfl} FVG", "reason": f"{f['txt']} INSIDE {zone['type']}"}
 return zone
def get_htf_levels_for_tp(h1c, price):
 out = []
 if not h1c: return out
 for lv in get_all_levels(h1c, "H1"): out.append({"dir": lv["dir"], "type": lv["type"], "price": lv["mid"], "top": lv["top"], "bottom": lv["bottom"], "reason": lv["reason"]})
 hi, lo = find_swings(h1c, 2)
 for _, h in hi[-6:]: out.append({"dir": -1, "type": "H1 Resistance", "price": round(h, 2), "top": round(h + 1, 2), "bottom": round(h - 1, 2), "reason": f"H1 Resistance {h:.2f}"})
 for _, l in lo[-6:]: out.append({"dir": 1, "type": "H1 Support", "price": round(l, 2), "top": round(l + 1, 2), "bottom": round(l - 1, 2), "reason": f"H1 Support {l:.2f}"})
 seen = []; uniq = []
 for z in sorted(out, key=lambda x: x["price"]):
  if any(abs(z["price"] - s) < 2 for s in seen): continue
  seen.append(z["price"]); uniq.append(z)
 return uniq
def _is_high_swept(candles, price, idx):
 for c in candles[idx+1:]:
  if c["high"] > price: return True
 return False
def _is_low_swept(candles, price, idx):
 for c in candles[idx+1:]:
  if c["low"] < price: return True
 return False
def _is_protected_rejection(candles, idx):
 if idx < 1 or idx >= len(candles): return False
 prev = candles[idx-1]; cur = candles[idx]
 swept_up = cur["high"] > prev["high"] and cur["close"] < prev["high"]
 swept_down = cur["low"] < prev["low"] and cur["close"] > prev["low"]
 return bool(swept_up or swept_down)
def _get_liquidity_pools(candles, direction, entry, min_dist):
 pools = []
 if not candles or len(candles) < 5: return pools
 hi, lo = find_swings(candles, 2)
 if direction == 1:
  for idx, h in hi:
   if h < entry + min_dist: continue
   if _is_high_swept(candles, h, idx): continue
   if _is_protected_rejection(candles, idx): continue
   pools.append({"price": round(h, 2), "type": "Unswept Liquidity High", "idx": idx})
 else:
  for idx, l in lo:
   if l > entry - min_dist: continue
   if _is_low_swept(candles, l, idx): continue
   if _is_protected_rejection(candles, idx): continue
   pools.append({"price": round(l, 2), "type": "Unswept Liquidity Low", "idx": idx})
 if direction == 1: pools = sorted(pools, key=lambda x: x["price"])
 else: pools = sorted(pools, key=lambda x: x["price"], reverse=True)
 uniq = []
 for p in pools:
  if any(abs(p["price"] - u["price"]) < 2 for u in uniq): continue
  uniq.append(p)
 return uniq
def _get_next_resistance(candles, direction, entry, min_dist):
 if not candles: return None
 hi, lo = find_swings(candles, 2)
 if direction == 1:
  cands = sorted([h for _, h in hi if h > entry + min_dist])
  if cands: return round(cands[0], 2)
 else:
  cands = sorted([l for _, l in lo if l < entry - min_dist], reverse=True)
  if cands: return round(cands[0], 2)
 return None
def get_dynamic_tps(direction, entry, nz, tp_min, sl_buf, h1c=None):
 min_tp1_dist = sl_buf * 1.5; min_tp2_dist = sl_buf * 3.0
 candles = h1c if (h1c is not None and len(h1c) > 10) else None
 tp1 = _get_next_resistance(candles, direction, entry, min_tp1_dist) if candles else None
 pools = _get_liquidity_pools(candles, direction, entry, min_tp1_dist) if candles else []
 tp2 = pools[0]["price"] if pools else None
 if direction == 1:
  if tp1 is None: tp1 = round(entry + max(tp_min, min_tp1_dist), 2)
  if tp2 is None or tp2 <= tp1:
   tp2 = round(max(entry + min_tp2_dist, tp1 + min_tp1_dist), 2)
   return tp1, tp2, tp2, f"TP1 Resistance {tp1:.2f} | TP2 Fixed Min 3R - No Unswept Liquidity Found (swept/protected skipped)"
  return tp1, tp2, tp2, f"TP1 Resistance {tp1:.2f} | TP2 Unswept Liquidity {pools[0]['type']} {tp2:.2f}"
 else:
  if tp1 is None: tp1 = round(entry - max(tp_min, min_tp1_dist), 2)
  if tp2 is None or tp2 >= tp1:
   tp2 = round(min(entry - min_tp2_dist, tp1 - min_tp1_dist), 2)
   return tp1, tp2, tp2, f"TP1 Support {tp1:.2f} | TP2 Fixed Min 3R - No Unswept Liquidity Found (swept/protected skipped)"
  return tp1, tp2, tp2, f"TP1 Support {tp1:.2f} | TP2 Unswept Liquidity {pools[0]['type']} {tp2:.2f}"
def refine_no_master(direction, price, h1c, m15c, m5c, m1c):
 h1l = sorted([x for x in get_all_levels(h1c, "H1") if x["dir"] == direction], key=lambda x: abs(x["mid"] - price)) if h1c else []; log = []
 for h1 in h1l[:6]:
  mh = mitigation_status(h1c, h1["top"], h1["bottom"], direction)[0]
  if mh:
   log.append(f"H1 {h1['type']} {h1['mid']:.2f} MITIGATED -> DROP M15"); m15i = levels_inside(h1, m15c, "M15", direction) if m15c else []
   if not m15i:
    a = sorted([x for x in get_all_levels(m15c, "M15") if x["dir"] == direction], key=lambda x: abs(x["mid"] - price)) if m15c else []
    for cand in a[:3]:
     if not mitigation_status(m15c, cand["top"], cand["bottom"], direction)[0]: m15i = [cand]; break
   for m15 in m15i:
    mm = mitigation_status(m15c, m15["top"], m15["bottom"], direction)[0]
    if mm:
     m5i = levels_inside(m15, m5c, "M5", direction) if m5c else []
     if m5i:
      b = m5i[0]; b = refine_to_fvg(b, direction, [(m1c, "M1"), (m5c, "M5"), (m15c, "M15")]); e = b["bottom"] if direction == -1 else b["top"]; return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED H1 MITIGATED -> M15 MITIGATED -> M5 {b['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} MITIGATED -> M15 {m15['type']} {m15['mid']:.2f} MITIGATED -> M5 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
     m1i = levels_inside(m15, m1c, "M1", direction) if m1c else []
     if m1i:
      b = m1i[0]; b = refine_to_fvg(b, direction, [(m1c, "M1")]); e = b["bottom"] if direction == -1 else b["top"]; return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED -> M1 {b['type']} UNMITIGATED"}, f"REFINED H1 MITIGATED -> M15 MITIGATED -> M5 MITIGATED -> M1 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
     continue
    m5i = levels_inside(m15, m5c, "M5", direction) if m5c else []
    if m5i:
     b = m5i[0]; b = refine_to_fvg(b, direction, [(m1c, "M1"), (m5c, "M5")]); e = b["bottom"] if direction == -1 else b["top"]; return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED H1 MITIGATED -> M15 {m15['type']} -> M5 {b['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} MITIGATED -> M15 {m15['type']} {m15['mid']:.2f} UNMITIGATED -> M5 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
    e = m15["bottom"] if direction == -1 else m15["top"]; m15r = refine_to_fvg(m15, direction, [(m5c, "M5"), (m1c, "M1")])
    if m15r != m15:
     e = m15r["bottom"] if direction == -1 else m15r["top"]; return ({"dir": direction, "mid": e, "top": m15r["top"], "bottom": m15r["bottom"], "type": "REFINED FVG INSIDE M15"}, f"REFINED FVG INSIDE M15 {m15r['type']} Entry {e:.2f}")
    return ({"dir": direction, "mid": e, "top": m15["top"], "bottom": m15["bottom"], "type": f"REFINED H1 MITIGATED -> M15 {m15['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} MITIGATED -> M15 {m15['type']} {m15['mid']:.2f} UNMITIGATED Entry {e:.2f}")
   a = sorted([x for x in get_all_levels(m5c, "M5") if x["dir"] == direction], key=lambda x: abs(x["mid"] - price)) if m5c else []
   for cand in a[:3]:
    if not mitigation_status(m5c, cand["top"], cand["bottom"], direction)[0]:
     cand = refine_to_fvg(cand, direction, [(m1c, "M1"), (m5c, "M5")]); e = cand["bottom"] if direction == -1 else cand["top"]; return ({"dir": direction, "mid": e, "top": cand["top"], "bottom": cand["bottom"], "type": f"REFINED H1 MITIGATED -> M5 {cand['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} MITIGATED -> M5 {cand['type']} {cand['mid']:.2f} UNMITIGATED Entry {e:.2f}")
   continue
  m15i = levels_inside(h1, m15c, "M15", direction) if m15c else []
  if m15i:
   m15 = m15i[0]; mm = mitigation_status(m15c, m15["top"], m15["bottom"], direction)[0]
   if mm:
    m5i = levels_inside(m15, m5c, "M5", direction) if m5c else []
    if m5i:
     b = m5i[0]; b = refine_to_fvg(b, direction, [(m1c, "M1"), (m5c, "M5")]); e = b["bottom"] if direction == -1 else b["top"]; return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED H1 -> M15 MITIGATED -> M5 {b['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED -> M15 MITIGATED -> M5 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
    m1i = levels_inside(m15, m1c, "M1", direction) if m1c else []
    if m1i:
     b = m1i[0]; e = b["bottom"] if direction == -1 else b["top"]; return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED -> M1 {b['type']} UNMITIGATED"}, f"REFINED H1 UNMITIGATED -> M15 MITIGATED -> M1 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
    e = h1["bottom"] if direction == -1 else h1["top"]; h1r = refine_to_fvg(h1, direction, [(m15c, "M15"), (m5c, "M5"), (m1c, "M1")])
    if h1r != h1:
     e = h1r["bottom"] if direction == -1 else h1r["top"]; return ({"dir": direction, "mid": e, "top": h1r["top"], "bottom": h1r["bottom"], "type": "REFINED FVG INSIDE H1"}, f"REFINED FVG INSIDE H1 {h1r['type']} Entry {e:.2f}")
    return ({"dir": direction, "mid": e, "top": h1["top"], "bottom": h1["bottom"], "type": f"{h1['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED - Lower TFs MITIGATED, using H1 Entry {e:.2f}")
   m5i = levels_inside(m15, m5c, "M5", direction) if m5c else []
   if m5i:
    b = m5i[0]; b = refine_to_fvg(b, direction, [(m1c, "M1"), (m5c, "M5")]); e = b["bottom"] if direction == -1 else b["top"]; return ({"dir": direction, "mid": e, "top": b["top"], "bottom": b["bottom"], "type": f"REFINED H1 -> M15 -> M5 {b['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED -> M15 {m15['type']} {m15['mid']:.2f} UNMITIGATED -> M5 {b['type']} {b['mid']:.2f} UNMITIGATED Entry {e:.2f}")
   e = m15["bottom"] if direction == -1 else m15["top"]; m15r = refine_to_fvg(m15, direction, [(m5c, "M5"), (m1c, "M1")])
   if m15r != m15:
    e = m15r["bottom"] if direction == -1 else m15r["top"]; return ({"dir": direction, "mid": e, "top": m15r["top"], "bottom": m15r["bottom"], "type": "REFINED FVG INSIDE M15"}, f"REFINED FVG INSIDE M15 {m15r['type']} Entry {e:.2f}")
   return ({"dir": direction, "mid": e, "top": m15["top"], "bottom": m15["bottom"], "type": f"REFINED H1 -> M15 {m15['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED -> M15 {m15['type']} {m15['mid']:.2f} UNMITIGATED Entry {e:.2f}")
  e = h1["bottom"] if direction == -1 else h1["top"]; h1r = refine_to_fvg(h1, direction, [(m15c, "M15"), (m5c, "M5"), (m1c, "M1")])
  if h1r != h1:
   e = h1r["bottom"] if direction == -1 else h1r["top"]; return ({"dir": direction, "mid": e, "top": h1r["top"], "bottom": h1r["bottom"], "type": "REFINED FVG INSIDE H1"}, f"REFINED FVG INSIDE H1 {h1r['type']} Entry {e:.2f}")
  return ({"dir": direction, "mid": e, "top": h1["top"], "bottom": h1["bottom"], "type": f"{h1['type']} UNMITIGATED"}, f"REFINED H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED Entry {e:.2f}")
 return (None, f"All levels MITIGATED H1/M15/M5/M1 - NO TRADE | {' | '.join(log)}")
def pick_zone(candles, direction, tf="M5"):
 s = detect_sbr_rbs(candles, tf)
 if s and s["dir"] == direction:
  if not mitigation_status(candles, s["price"] + 1, s["price"] - 1, direction)[0]:
   base = {"dir": direction, "mid": s["price"], "top": s["price"] + 1, "bottom": s["price"] - 1, "type": f"{tf} {s['kind']} UNMITIGATED"}; fvg = refine_to_fvg(base, direction, [(candles, tf)])
   if fvg != base: return (fvg, fvg.get("reason", "") + " UNMITIGATED - FVG INSIDE SBR")
   return (base, s["txt"] + " UNMITIGATED")
 ok = detect_strong_ob(candles, direction)[0]
 if ok:
  c = candles[-1]
  if not mitigation_status(candles, c["high"], c["low"], direction)[0]:
   base = {"dir": direction, "mid": (c["high"] + c["low"]) / 2, "top": c["high"], "bottom": c["low"], "type": f"{tf} STRONG OB UNMITIGATED"}; fvg = refine_to_fvg(base, direction, [(candles, tf)])
   if fvg != base: return (fvg, fvg.get("reason", "") + " UNMITIGATED - FVG INSIDE OB")
   return (base, "Strong OB UNMITIGATED")
 o = detect_ocl(candles, tf)
 if o:
  if not mitigation_status(candles, o["price"] + 1, o["price"] - 1, direction)[0]:
   base = {"dir": direction, "mid": o["price"], "top": o["price"] + 1, "bottom": o["price"] - 1, "type": f"{tf} OCL UNMITIGATED"}; fvg = refine_to_fvg(base, direction, [(candles, tf)])
   if fvg != base: return (fvg, fvg.get("reason", "") + " UNMITIGATED - FVG INSIDE OCL")
   return (base, o["txt"] + " UNMITIGATED")
 for cand in reversed([x for x in detect_fvg(candles, tf) if x["dir"] == direction]):
  if not mitigation_status(candles, cand["top"], cand["bottom"], direction)[0]: return ({"dir": direction, "mid": cand["mid"], "top": cand["top"], "bottom": cand["bottom"], "type": f"{tf} FVG UNMITIGATED"}, cand["txt"] + " UNMITIGATED")
 return (None, "No Unmitigated Zone")
def build_reason_parts(pair, price, m5c, h1c):
 p = []
 if h1c:
  s = detect_sbr_rbs(h1c, "H1")
  if s: p.append(s["txt"] + (" MITIGATED" if mitigation_status(h1c, s["price"] + 1, s["price"] - 1, s["dir"])[0] else " UNMITIGATED"))
  o = detect_ocl(h1c, "H1")
  if o: p.append(o["txt"])
  for s in detect_sr(h1c, "H1"): p.append(s["txt"])
  f = detect_fvg(h1c, "H1")
  if f: p.append(f[-1]["txt"] + (" MITIGATED" if mitigation_status(h1c, f[-1]["top"], f[-1]["bottom"], f[-1]["dir"])[0] else " UNMITIGATED"))
 if m5c:
  s = detect_sbr_rbs(m5c, "M5")
  if s: p.append(s["txt"] + (" MITIGATED" if mitigation_status(m5c, s["price"] + 1, s["price"] - 1, s["dir"])[0] else " UNMITIGATED"))
  o = detect_ocl(m5c, "M5")
  if o: p.append(o["txt"])
  for s in detect_sr(m5c, "M5"): p.append(s["txt"])
  f = detect_fvg(m5c, "M5")
  if f: p.append(f[-1]["txt"] + (" MITIGATED" if mitigation_status(m5c, f[-1]["top"], f[-1]["bottom"], f[-1]["dir"])[0] else " UNMITIGATED"))
 return p
def find_next_zones(pair, price, m5c, h1c):
 if not m5c or price == 0: return []
 cand = []
 if h1c:
  s = detect_sbr_rbs(h1c, "H1")
  if s: cand.append({"dir": s["dir"], "type": f"H1 {s['kind']}", "price": round(s["price"], 2), "top": round(s["price"] + 1, 2), "bottom": round(s["price"] - 1, 2), "reason": s["txt"]})
 if m5c:
  s = detect_sbr_rbs(m5c, "M5")
  if s: cand.append({"dir": s["dir"], "type": f"M5 {s['kind']}", "price": round(s["price"], 2), "top": round(s["price"] + 1, 2), "bottom": round(s["price"] - 1, 2), "reason": s["txt"]})
 for tfc, tfl in [(h1c, "H1"), (m5c, "M5")]:
  if not tfc: continue
  lim = 40 if pair == "XAUUSD" else 800
  for f in detect_fvg(tfc, tfl)[-4:]:
   if abs(f["mid"] - price) < lim: cand.append({"dir": f["dir"], "type": f"{tfl} FVG", "price": round(f["mid"], 2), "top": round(f["top"], 2), "bottom": round(f["bottom"], 2), "reason": f["txt"]})
  o = detect_ocl(tfc, tfl)
  if o:
   d = 1 if o["price"] < price else -1; cand.append({"dir": d, "type": f"{tfl} OCL", "price": round(o["price"], 2), "top": round(o["price"] + 1, 2), "bottom": round(o["price"] - 1, 2), "reason": o["txt"]})
  for s in detect_sr(tfc, tfl): cand.append({"dir": s["dir"], "type": f"{tfl} {s['type']}", "price": round(s["price"], 2), "top": round(s["price"] + 1, 2), "bottom": round(s["price"] - 1, 2), "reason": s["txt"]})
  hi, lo = find_swings(tfc, 2)
  for _, h in hi[-3:]:
   if h > price: cand.append({"dir": -1, "type": f"{tfl} Resistance", "price": round(h, 2), "top": round(h + 1, 2), "bottom": round(h - 1, 2), "reason": f"{tfl} Resistance {h:.2f}"})
  for _, l in lo[-3:]:
   if l < price: cand.append({"dir": 1, "type": f"{tfl} Support", "price": round(l, 2), "top": round(l + 1, 2), "bottom": round(l - 1, 2), "reason": f"{tfl} Support {l:.2f}"})
 for c in cand: c["distance"] = round(abs(price - c["price"]), 2)
 cand = sorted(cand, key=lambda x: x["distance"]); tol = 2.0 if pair == "XAUUSD" else 50.0; merged = []; used = [False] * len(cand)
 for i, c in enumerate(cand):
  if used[i]: continue
  g = [c]; used[i] = True
  for j in range(i + 1, len(cand)):
   if not used[j] and abs(cand[j]["price"] - c["price"]) <= tol and cand[j]["dir"] == c["dir"]: g.append(cand[j]); used[j] = True
  avg = round(sum(x["price"] for x in g) / len(g), 2); merged.append({"dir": c["dir"], "type": " + ".join(sorted(set([x["type"] for x in g]))), "price": avg, "top": round(max(x["top"] for x in g), 2), "bottom": round(min(x["bottom"] for x in g), 2), "reason": " + ".join([x["reason"] for x in g]), "distance": round(abs(price - avg), 2), "confluence": len(g)})
 merged = sorted(merged, key=lambda x: (-x["confluence"], x["distance"])); filt = []
 for z in merged:
  if mitigation_status(m5c, z["top"], z["bottom"], z["dir"])[0]: continue
  z["mitigated"] = False; z["reason"] += " UNMITIGATED"; filt.append(z)
 buy = [z for z in filt if z["dir"] == 1 and z["price"] < price]; sell = [z for z in filt if z["dir"] == -1 and z["price"] > price]
 if not sell and [z for z in filt if z["dir"] == -1]: sell = [sorted([z for z in filt if z["dir"] == -1], key=lambda x: x["price"], reverse=True)[0]]
 if not buy and [z for z in filt if z["dir"] == 1]: buy = [sorted([z for z in filt if z["dir"] == 1], key=lambda x: x["price"], reverse=True)[0]]
 out = []
 if buy: out.append({**buy[0], "label": "NEXT BUY ZONE UNMITIGATED"})
 if sell: out.append({**sell[0], "label": "NEXT SELL ZONE UNMITIGATED"})
 if len(buy) > 1: out.append({**buy[1], "label": "2nd BUY ZONE"})
 if len(sell) > 1: out.append({**sell[1], "label": "2nd SELL ZONE"})
 return out
def build_counter(pair, price, ec, htf, hdir, zones, cdir, ctxt):
 cfg = CONFIG.get(pair, CONFIG["XAUUSD"])
 empty = {"signal": "WAIT", "conf": 0, "reason": "No Counter Zone", "entry": None, "sl": None, "tp1": None, "tp2": None, "tp3": None, "trigger": "No Counter Zone", "step": "NO COUNTER ZONE", "entry_type": "--", "bias": "NEUTRAL", "is_counter": False}
 if hdir == 0 or not zones or not ec: return empty
 def _counter_tps(direction, entry):
  candles = htf if (htf is not None and len(htf) > 10) else ec
  sl_buf = cfg["sl_minor"]; min_dist = sl_buf * 1.5
  tp1 = _get_next_resistance(candles, direction, entry, min_dist) if candles else None
  pools = _get_liquidity_pools(candles, direction, entry, min_dist) if candles else []
  tp2 = pools[0]["price"] if pools else None
  if direction == 1:
   if tp1 is None: tp1 = round(entry + cfg["tp_minor"], 2)
   if tp2 is None or tp2 <= tp1:
    tp2 = round(max(entry + cfg["tp_minor"] * 2, tp1 + min_dist), 2)
    txt = f"TP1 Resistance {tp1:.2f} | TP2 Fixed - No Unswept Liq (swept/protected skipped)"
   else: txt = f"TP1 Resistance {tp1:.2f} | TP2 Unswept Liquidity {tp2:.2f}"
  else:
   if tp1 is None: tp1 = round(entry - cfg["tp_minor"], 2)
   if tp2 is None or tp2 >= tp1:
    tp2 = round(min(entry - cfg["tp_minor"] * 2, tp1 - min_dist), 2)
    txt = f"TP1 Support {tp1:.2f} | TP2 Fixed - No Unswept Liq (swept/protected skipped)"
   else: txt = f"TP1 Support {tp1:.2f} | TP2 Unswept Liquidity {tp2:.2f}"
  return tp1, tp2, txt
 if hdir == 1:
  sz = [z for z in zones if z["dir"] == -1]
  if not sz: return empty
  z = sz[0]; tol = 6.0 if pair == "XAUUSD" else 150.0; dist = abs(price - z["price"]); e = round(z["price"], 2); sl = round(e + cfg["sl_minor"], 2); tp1, tp2, tptxt = _counter_tps(-1, e)
  if dist > tol: return {"signal": "PULLBACK SELL", "conf": 45, "reason": f"PULLBACK SELL Price {price:.2f} {dist:.2f} away to SELL Zone {z['price']:.2f} {z['type']} UNMITIGATED - {z.get('reason','')} | {tptxt}", "entry": e, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp2, "trigger": f"PULLBACK SELL to {z['type']} {z['price']:.2f}", "step": f"PULLBACK SELL to {z['price']:.2f} UNMITIGATED", "entry_type": z["type"], "bias": "BEARISH (COUNTER)", "is_counter": True}
  if cdir != -1: return {"signal": "PULLBACK SELL", "conf": 55, "reason": f"PULLBACK SELL AT SELL Zone {z['price']:.2f} UNMITIGATED - Waiting rejection. Now: {ctxt} | {tptxt}", "entry": e, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp2, "trigger": "AT SELL Zone - Wait Shooting Star / Bearish Engulfing", "step": "AT SELL ZONE - WAIT REJECTION", "entry_type": z["type"], "bias": "BEARISH (COUNTER)", "is_counter": True}
  return {"signal": "COUNTER SELL", "conf": 78, "reason": f"COUNTER SELL Against H1 Bullish: UNMITIGATED SELL Zone {e:.2f} - {z.get('reason','')} | {ctxt} | {tptxt}", "entry": e, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp2, "trigger": f"COUNTER SELL {z['type']} + {ctxt}", "step": "ENTER COUNTER SELL - SMALL SIZE", "entry_type": f"COUNTER {z['type']}", "bias": "BEARISH (COUNTER)", "is_counter": True}
 bz = [z for z in zones if z["dir"] == 1]
 if not bz: return empty
 z = bz[0]; tol = 6.0 if pair == "XAUUSD" else 150.0; dist = abs(price - z["price"]); e = round(z["price"], 2); sl = round(e - cfg["sl_minor"], 2); tp1, tp2, tptxt = _counter_tps(1, e)
 if dist > tol: return {"signal": "PULLBACK BUY", "conf": 45, "reason": f"PULLBACK BUY Price {price:.2f} {dist:.2f} away to BUY Zone {z['price']:.2f} {z['type']} UNMITIGATED - {z.get('reason','')} | {tptxt}", "entry": e, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp2, "trigger": f"PULLBACK BUY to {z['type']} {z['price']:.2f}", "step": f"PULLBACK BUY to {z['price']:.2f} UNMITIGATED", "entry_type": z["type"], "bias": "BULLISH (COUNTER)", "is_counter": True}
 if cdir != 1: return {"signal": "PULLBACK BUY", "conf": 55, "reason": f"PULLBACK BUY AT BUY Zone {z['price']:.2f} UNMITIGATED - Waiting rejection. Now: {ctxt} | {tptxt}", "entry": e, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp2, "trigger": "At BUY Zone - Wait Hammer / Bullish Engulfing", "step": "AT BUY ZONE - WAIT REJECTION", "entry_type": z["type"], "bias": "BULLISH (COUNTER)", "is_counter": True}
 return {"signal": "COUNTER BUY", "conf": 78, "reason": f"COUNTER BUY Against H1 Bearish: UNMITIGATED BUY Zone {e:.2f} - {z.get('reason','')} | {ctxt} | {tptxt}", "entry": e, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp2, "trigger": f"COUNTER BUY {z['type']} + {ctxt}", "step": "ENTER COUNTER BUY - SMALL SIZE", "entry_type": f"COUNTER {z['type']}", "bias": "BULLISH (COUNTER)", "is_counter": True}
def build_signal(pair, mode, price, price_source, in_sess, sess_name, in_news, news_t, news_bias):
 cfg = CONFIG.get(pair, CONFIG["XAUUSD"])
 if mode == "MAJOR": sl_buf = cfg["sl_major"]; tp_min = cfg["tp_major"]; ec = fetch_candles(pair, "5m", 5); htf = fetch_candles(pair, "1h", 10); m15c = fetch_candles(pair, "15m", 5); m1c = fetch_candles(pair, "1m", 5); label = "MAJOR M5"; tfl = "M5"
 else: sl_buf = cfg["sl_minor"]; tp_min = cfg["tp_minor"]; ec = fetch_candles(pair, "1m", 5); htf = fetch_candles(pair, "15m", 5); m15c = fetch_candles(pair, "5m", 5); m1c = fetch_candles(pair, "1m", 5); label = "MINOR M1 SCALP"; tfl = "M1"
 nz = find_next_zones(pair, price, ec, htf) if ec else []; rp = build_reason_parts(pair, price, ec, htf) if ec else []
 if not ec: return {"signal": "WAIT", "conf": 0, "reason": "No Binance candles", "entry": price, "sl": round(price - sl_buf, 2), "tp1": round(price + tp_min, 2), "tp2": round(price + tp_min * 2, 2), "tp3": round(price + tp_min * 3, 2), "trigger": "No data", "step": "NO DATA", "alchemist": "No candles", "entry_type": "--", "bias": "NEUTRAL", "next_zones": [], "reason_parts": [], "reason_short": "No data", "counter": {"signal": "WAIT", "reason": "No data"}, "entry_status": "NO ENTRY", "entry_was_text": "No Entry"}
 hb = detect_htf_bias(htf) if htf else (0, "H1: No data"); hdir = hb[0]; htxt = hb[1]; bb = detect_bos(ec, tfl); bdir = bb[0]; btxt = bb[2]; h1b = detect_bos(htf, "H1") if htf else (0, None, "No H1 BOS"); h1btxt = h1b[2]; cd = detect_candle(ec); cdir = cd[0]; ctxt = cd[1]; s = detect_sbr_rbs(ec, tfl); stxt = s["txt"] if s else f"No {tfl} SBR/RBS"; o = detect_ocl(ec, tfl); otxt = o["txt"] if o else f"No {tfl} OCL"; onear = bool(o and abs(price - o["price"]) / max(o["price"], 1) < 0.002); tap = detect_third_tap(ec, bdir) if bdir != 0 else (False, "No Trendline"); tap_ok = tap[0]; taptxt = tap[1]; ob = detect_strong_ob(ec, bdir) if bdir != 0 else (False, "No Strong OB"); ob_ok = ob[0]; obtxt = ob[1]; direction = 0
 if bdir != 0 and cdir == bdir: direction = bdir
 elif bdir != 0 and cdir == 0: direction = bdir
 pz = pick_zone(ec, direction, tfl) if direction != 0 else (None, "No Zone"); zone = pz[0]; ztxt = pz[1]; rtxt = "No Refinement"; rz = None
 if direction != 0 and mode == "MAJOR":
  rr = refine_no_master(direction, price, htf, m15c, ec, m1c); rz = rr[0]; rtxt = rr[1]
  if rz: zone = rz; ztxt = rtxt
 eval_ = zone["mid"] if zone else None; etype = zone["type"] if zone else "--"; conf = 0
 if zone: conf += 1
 if s and s["dir"] == direction: conf += 1
 if tap_ok: conf += 1
 if onear: conf += 1
 if ob_ok: conf += 1
 if hdir == direction: conf += 1
 if cdir == direction: conf += 1
 bias = "BULLISH" if direction == 1 else ("BEARISH" if direction == -1 else "NEUTRAL")
 if hdir == 1 and direction == 0: bias = "BULLISH"
 if hdir == -1 and direction == 0: bias = "BEARISH"
 rshort = " + ".join([p.split(" - ")[0] if " - " in p else p for p in rp[:4]]) if rp else "No Zone"; atxt = f"ALCHEMIST {label} | {htxt} | {h1btxt} | {btxt} | {ztxt} | {rtxt} | {ctxt} | {stxt} | {taptxt} | {otxt} | {obtxt} | Conf {conf}/7 | {rshort} | NEWS BIAS: {news_bias}"; counter = build_counter(pair, price, ec, htf, hdir, nz, cdir, ctxt)
 def waiting(pd):
  zs = [z for z in nz if z["dir"] == pd]
  if zs: z = zs[0]; ep = round(z["price"], 2); et = z["type"]; why = z.get("reason", "")
  else: ep = round(price, 2); et = "Market Price"; why = "No unmitigated zone"
  tp1, tp2, tp3, tptxt = get_dynamic_tps(pd, ep, nz, tp_min, sl_buf, htf); es, ewt, _ = _entry_status_for("TREND BUY" if pd == 1 else "TREND SELL", ep, price, False)
  if pd == 1: slp = round(ep - sl_buf, 2); sig = "TREND BUY"; rsn = f"TREND BUY WAITING Price {price:.2f} to Buy Entry {ep:.2f} {et} UNMITIGATED - {abs(price - ep):.2f} away - WHY: {why} | {rshort} | {btxt} | {ctxt} | {rtxt} | {tptxt} | {ewt} | NEWS: {news_bias} | Wait BOS + Candle to SNIPER BUY"
  else: slp = round(ep + sl_buf, 2); sig = "TREND SELL"; rsn = f"TREND SELL WAITING Price {price:.2f} to Sell Entry {ep:.2f} {et} UNMITIGATED - {abs(price - ep):.2f} away - WHY: {why} | {rshort} | {btxt} | {ctxt} | {rtxt} | {tptxt} | {ewt} | NEWS: {news_bias} | Wait BOS + Candle to SNIPER SELL"
  return {"signal": sig, "conf": 55, "reason": rsn, "reason_short": rshort, "reason_parts": rp, "entry": ep, "sl": slp, "tp1": tp1, "tp2": tp2, "tp3": tp3, "trigger": f"TREND Price heading to {et} {ep:.2f} UNMITIGATED + BOS + {ctxt} | {tptxt} | {ewt}", "step": f"TREND WAITING to {ep:.2f} - {et} UNMITIGATED - WHY: {rshort} | {tptxt} | {ewt}", "alchemist": atxt, "entry_type": et, "bias": "BULLISH" if pd == 1 else "BEARISH", "alchemist_conf": conf, "bos": btxt, "candle": ctxt, "htf": htxt, "next_zones": nz, "counter": counter, "refined": rtxt, "entry_status": es, "entry_was_text": ewt, "entry_hit_price": ep if es == "ENTRY HIT" else None}
 missing = []
 if direction == 0: missing.append("No BOS")
 if zone is None and direction != 0: missing.append("No Unmitigated Zone")
 if eval_ is not None and abs(price - eval_) > sl_buf * 0.6: missing.append("Price far from entry")
 if direction != 0 and not missing and zone is not None:
  sig = "SNIPER BUY" if direction == 1 else "SNIPER SELL"; trig = f"TREND {label} BOS + {etype} + {ctxt} + {rtxt}"; e = round(eval_, 2); tp1, tp2, tp3, tptxt = get_dynamic_tps(direction, e, nz, tp_min, sl_buf, htf); es, ewt, _ = _entry_status_for(sig, e, price, False)
  if direction == 1: sl = round(e - sl_buf, 2); rsn = f"TREND {label} BUY: {h1btxt} | {btxt} | WHY: {rshort} | Zone: {ztxt} | REFINED: {rtxt} | {ctxt} | {htxt} | Conf {conf}/7 | {sess_name} | {tptxt} | {ewt} | NEWS: {news_bias}"
  else: sl = round(e + sl_buf, 2); rsn = f"TREND {label} SELL: {h1btxt} | {btxt} | WHY: {rshort} | Zone: {ztxt} | REFINED: {rtxt} | {ctxt} | {htxt} | Conf {conf}/7 | {sess_name} | {tptxt} | {ewt} | NEWS: {news_bias}"
  c = 85
  if conf >= 5: c = 96
  elif conf >= 4: c = 92
  elif conf >= 3: c = 88
  if tap_ok: c = min(98, c + 3)
  if ob_ok: c = min(98, c + 3)
  if cdir == direction: c = min(98, c + 2)
  if in_news: c = min(99, c + 10); trig += " | NEWS POWER"; rsn += f" | NEWS POWER - {news_t}"
  return {"signal": sig, "conf": c, "reason": rsn, "reason_short": rshort, "reason_parts": rp, "entry": e, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3, "trigger": trig + f" | {tptxt} | {ewt}", "step": f"ENTER TREND NOW - {etype} - REFINED: {rtxt} - WHY: {rshort} - Conf {conf}/7 | {tptxt} | {ewt}", "alchemist": atxt, "entry_type": etype, "bias": bias, "alchemist_conf": conf, "bos": btxt, "candle": ctxt, "htf": htxt, "next_zones": nz, "counter": counter, "refined": rtxt, "entry_status": es, "entry_was_text": ewt, "entry_hit_price": e if es == "ENTRY HIT" else None}
 return waiting(hdir if hdir != 0 else 1)
def backtest_best(pair="XAUUSD", lookback=100):
 cfg = CONFIG.get(pair, CONFIG["XAUUSD"]); candles = fetch_candles(pair, "5m", 5)
 if len(candles) < 60: return {"pair": pair, "total_trades": 0, "wins": 0, "losses": 0, "win_rate": 0, "note": "Not enough candles"}
 trades = []
 for i in range(60, min(len(candles), 60 + lookback)):
  w = candles[:i + 1]; bd = detect_bos(w, "M5")[0]
  if bd == 0: continue
  cd = detect_candle(w)[0]
  if cd != 0 and cd != bd: continue
  z = pick_zone(w, bd, "M5")[0]
  if not z or z["dir"] != bd: continue
  if i + 1 >= len(candles): break
  ep = candles[i + 1]["open"]
  if abs(ep - z["mid"]) > cfg["sl_major"] * 2: continue
  sl = ep - cfg["sl_major"] if bd == 1 else ep + cfg["sl_major"]; tp = ep + cfg["tp_major"] if bd == 1 else ep - cfg["tp_major"]; res = "BE"
  for j in range(i + 1, min(len(candles), i + 7)):
   c = candles[j]
   if bd == 1:
    if c["low"] <= sl: res = "LOSS"; break
    if c["high"] >= tp: res = "WIN"; break
   else:
    if c["high"] >= sl: res = "LOSS"; break
    if c["low"] <= tp: res = "WIN"; break
  trades.append({"entry": round(ep, 2), "dir": "BUY" if bd == 1 else "SELL", "result": res, "time": str(candles[i]["time"]), "zone": z["type"]})
 wins = sum(1 for t in trades if t["result"] == "WIN"); losses = sum(1 for t in trades if t["result"] == "LOSS"); tot = len(trades)
 return {"pair": pair, "total_trades": tot, "wins": wins, "losses": losses, "win_rate": round((wins / tot * 100) if tot else 0, 1), "trades": trades[-10:], "note": f"V13.17 TP {cfg['tp_major']} / SL {cfg['sl_major']}"}
def analyze(pair="XAUUSD"):
 if pair not in PAIRS: pair = "XAUUSD"
 bucket = _current_m5_bucket(); key = f"{pair}_{bucket}"; pl, psl = get_spot_price(pair)
 if pl == 0:
  tmp = fetch_candles(pair, "5m", 5); pl = tmp[-1]["close"] if tmp else 0; psl = "Fallback Binance Candle"
 now = time.time(); lp = ACTIVE_SIGNALS.get(pair)
 if lp:
  if _check_tp_sl_hit(lp, pl): ACTIVE_SIGNALS.pop(pair, None)
  elif _is_locked_expired(lp, now): ACTIVE_SIGNALS.pop(pair, None)
 lcp = ACTIVE_COUNTERS.get(pair)
 if lcp:
  if _check_tp_sl_hit(lcp, pl): ACTIVE_COUNTERS.pop(pair, None)
  elif _is_locked_expired(lcp, now): ACTIVE_COUNTERS.pop(pair, None)
 if key in CACHED_ANALYSIS:
  c = dict(CACHED_ANALYSIS[key]); c["price"] = round(pl, 2); c["price_source"] = psl; c["live_price"] = round(pl, 2)
  if c.get("is_locked"):
   ln = ACTIVE_SIGNALS.get(pair)
   if ln: c["lock_info"] = f"LOCKED - {int(LOCK_MINUTES - (now - ln.get('locked_at', 0)) / 60)} mins left - Entry {ln['entry']}"
  es, ewt, hp = _entry_status_for(c.get("signal", ""), c.get("entry"), pl, c.get("entry_status") == "ENTRY HIT"); c["entry_status"] = es; c["entry_was_text"] = ewt; c["entry_hit_price"] = hp if hp else c.get("entry_hit_price"); return c
 price = pl; ps = psl; sess = _in_session()[1]; inn = _in_news(); newst = inn[1]; newsb = inn[2]; inn = inn[0]; locked = ACTIVE_SIGNALS.get(pair); lcounter = ACTIVE_COUNTERS.get(pair)
 if locked:
  if _check_tp_sl_hit(locked, price): ACTIVE_SIGNALS.pop(pair, None); locked = None
  elif _is_locked_expired(locked, now): ACTIVE_SIGNALS.pop(pair, None); locked = None
 if lcounter:
  if _check_tp_sl_hit(lcounter, price): ACTIVE_COUNTERS.pop(pair, None); lcounter = None
  elif _is_locked_expired(lcounter, now): ACTIVE_COUNTERS.pop(pair, None); lcounter = None
 major = build_signal(pair, "MAJOR", price, ps, True, sess, inn, newst, newsb); minor = build_signal(pair, "MINOR", price, ps, True, sess, inn, newst, newsb)
 if "SNIPER" in major["signal"]: fresh = major; ftype = "MAJOR"
 elif "SNIPER" in minor["signal"]: fresh = minor; ftype = "MINOR SCALP"
 else: fresh = major; ftype = "MAJOR TREND WAITING"
 nz = major.get("next_zones", []) or minor.get("next_zones", []); fc = major.get("counter", {})
 if "COUNTER" not in fc.get("signal", "") and "PULLBACK" not in fc.get("signal", "") and ("COUNTER" in minor.get("counter", {}).get("signal", "") or "PULLBACK" in minor.get("counter", {}).get("signal", "")): fc = minor.get("counter", {})
 main = fresh; mtype = ftype; is_locked = False; lock_info = ""
 if locked:
  es_locked, ewt_locked, _ = _entry_status_for(locked["signal"], locked["entry"], price, True); main = {"signal": locked["signal"], "conf": locked["conf"], "reason": locked["reason"] + f" | LOCKED {LOCK_MINUTES} mins - Price now {price:.2f} | {ewt_locked}", "trigger": locked["trigger"] + " | LOCKED", "step": locked["step"] + " | LOCKED | " + ewt_locked, "alchemist": locked["alchemist"], "entry": locked["entry"], "sl": locked["sl"], "tp1": locked["tp1"], "tp2": locked["tp2"], "tp3": locked["tp3"], "entry_type": locked["entry_type"], "bias": locked["bias"], "alchemist_conf": locked.get("alchemist_conf", 0), "reason_short": locked.get("reason_short", ""), "reason_parts": locked.get("reason_parts", []), "entry_status": es_locked, "entry_was_text": ewt_locked, "entry_hit_price": locked["entry"], "entry_hit_time": locked.get("locked_at")}; mtype = locked.get("mode", "MAJOR"); is_locked = True; lock_info = f"LOCKED - {int(LOCK_MINUTES - (now - locked.get('locked_at', 0)) / 60)} mins left - Entry {locked['entry']} WAS HIT"
 else:
  if "SNIPER" in fresh["signal"] and fresh.get("entry") is not None: ACTIVE_SIGNALS[pair] = {"signal": fresh["signal"], "conf": fresh["conf"], "reason": fresh["reason"], "trigger": fresh["trigger"], "step": fresh["step"], "alchemist": fresh["alchemist"], "entry": fresh["entry"], "sl": fresh["sl"], "tp1": fresh["tp1"], "tp2": fresh["tp2"], "tp3": fresh["tp3"], "entry_type": fresh["entry_type"], "bias": fresh["bias"], "alchemist_conf": fresh.get("alchemist_conf", 0), "reason_short": fresh.get("reason_short", ""), "reason_parts": fresh.get("reason_parts", []), "mode": ftype, "locked_at": now, "entry_status": fresh.get("entry_status", "WAITING FOR ENTRY"), "entry_was_text": fresh.get("entry_was_text", "")}; is_locked = True; lock_info = f"JUST LOCKED - Entry {fresh['entry']} locked {LOCK_MINUTES} mins"
  elif fresh.get("entry_status") == "ENTRY HIT" and fresh.get("entry") is not None: ENTRY_HISTORY[pair] = {"signal": fresh["signal"], "entry": fresh["entry"], "sl": fresh["sl"], "tp1": fresh["tp1"], "tp2": fresh["tp2"], "entry_status": "ENTRY HIT", "entry_was_text": fresh.get("entry_was_text", ""), "hit_time": now, "hit_price": price}
 counter = fc; is_clocked = False
 if lcounter: counter = {**lcounter, "reason": lcounter.get("reason", "") + f" | COUNTER LOCKED - Price now {price:.2f}", "step": lcounter.get("step", "") + " | LOCKED"}; is_clocked = True
 else:
  if ("COUNTER" in fc.get("signal", "") or "PULLBACK" in fc.get("signal", "")) and fc.get("entry") is not None: ACTIVE_COUNTERS[pair] = {**fc, "locked_at": now}; is_clocked = True
 if "SNIPER" in main["signal"]: amode = "MAJOR - SNIPER ACTIVE"; counter = {"signal": "HIDDEN - MAJOR ACTIVE", "conf": 0, "reason": "Major SNIPER is active. Do NOT take Counter now.", "entry": None, "sl": None, "tp1": None, "tp2": None, "tp3": None, "trigger": "MAJOR ACTIVE - NO COUNTER", "step": "HIDDEN - MAJOR ACTIVE", "entry_type": "--", "bias": main["bias"], "is_counter": False}; is_clocked = False
 elif "COUNTER" in counter.get("signal", ""): amode = "COUNTER - COUNTER ACTIVE"; main = {"signal": main["signal"], "conf": main["conf"], "reason": main["reason"] + " | COUNTER ACTIVE - Major paused", "trigger": main["trigger"], "step": "COUNTER ACTIVE - Take Counter only", "alchemist": main["alchemist"], "entry": main["entry"], "sl": main["sl"], "tp1": main["tp1"], "tp2": main["tp2"], "tp3": main["tp3"], "entry_type": main["entry_type"], "bias": main["bias"], "alchemist_conf": main.get("alchemist_conf", 0), "reason_short": main.get("reason_short", ""), "reason_parts": main.get("reason_parts", []), "entry_status": main.get("entry_status", "WAITING FOR ENTRY"), "entry_was_text": main.get("entry_was_text", ""), "entry_hit_price": main.get("entry_hit_price")}
 else: amode = "MAJOR - TREND WAITING"
 if not is_locked:
  es_final, ewt_final, hp_final = _entry_status_for(main["signal"], main.get("entry"), price, False); hist = ENTRY_HISTORY.get(pair)
  if hist and hist.get("entry") == main.get("entry"): es_final = "ENTRY HIT"; ewt_final = hist.get("entry_was_text", ewt_final); hp_final = hist.get("entry")
 else: es_final = main.get("entry_status", "ENTRY HIT"); ewt_final = main.get("entry_was_text", ""); hp_final = main.get("entry_hit_price", main.get("entry"))
 result = {"pair": pair, "price": round(price, 2), "price_source": ps, "bias": main["bias"], "signal": main["signal"], "type": f"ALCHEMIST V13.17 {mtype}" if "SNIPER" in main["signal"] or "TREND" in main["signal"] else "WAIT", "trigger": main["trigger"], "reason": main["reason"], "reason_short": main.get("reason_short", ""), "reason_parts": main.get("reason_parts", []), "conf": main["conf"], "step": main["step"] + (f" | {lock_info}" if lock_info else ""), "alchemist": main["alchemist"], "news": newst if inn else "No News", "news_active": inn, "news_bias": newsb, "min_entry": main["entry"], "max_entry": main["entry"], "entry_level": main["entry"], "sl": main["sl"], "tp1": main["tp1"], "tp2": main["tp2"], "tp3": main["tp3"], "m30_signal": main["signal"], "m30_entry": main["entry"], "m30_sl": main["sl"], "m30_tp1": main["tp1"], "m30_tp2": main["tp2"], "m30_tp3": main["tp3"], "entry_type": major["entry_type"], "next_zones": nz, "next_buy": next((z for z in nz if z["dir"] == 1), None), "next_sell": next((z for z in nz if z["dir"] == -1), None), "counter": counter, "counter_signal": counter.get("signal", "WAIT"), "counter_entry": counter.get("entry"), "counter_sl": counter.get("sl"), "counter_tp1": counter.get("tp1"), "counter_tp2": counter.get("tp2"), "counter_reason": counter.get("reason", ""), "counter_trigger": counter.get("trigger", ""), "counter_step": counter.get("step", ""), "is_locked": is_locked, "lock_info": lock_info, "is_counter_locked": is_clocked, "active_mode": amode, "one_signal_mode": True, "signal_frozen_until": f"Next update at next M5 close - {bucket}", "refined": main.get("refined", ""), "entry_status": es_final, "entry_was_text": ewt_final, "entry_hit_price": hp_final, "entry_hit_time": main.get("entry_hit_time"), "entry_history": ENTRY_HISTORY.get(pair), "major": {"signal": major["signal"], "entry": major["entry"], "sl": major["sl"], "tp1": major["tp1"], "tp2": major["tp2"], "tp3": major["tp3"], "conf": major["conf"], "trigger": major["trigger"], "reason": major["reason"], "reason_short": major.get("reason_short", ""), "step": major["step"], "entry_type": major["entry_type"], "alchemist": major["alchemist"], "next_zones": major.get("next_zones", []), "counter": major.get("counter", {}), "refined": major.get("refined", ""), "entry_status": major.get("entry_status", ""), "entry_was_text": major.get("entry_was_text", "")}, "minor": {"signal": minor["signal"], "entry": minor["entry"], "sl": minor["sl"], "tp1": minor["tp1"], "tp2": minor["tp2"], "tp3": minor["tp3"], "conf": minor["conf"], "trigger": minor["trigger"], "reason": minor["reason"], "reason_short": minor.get("reason_short", ""), "step": minor["step"], "entry_type": minor["entry_type"], "alchemist": minor["alchemist"], "next_zones": minor.get("next_zones", []), "counter": minor.get("counter", {}), "refined": minor.get("refined", ""), "entry_status": minor.get("entry_status", ""), "entry_was_text": minor.get("entry_was_text", "")}, "active_mode": mtype, "alchemist_conf": main.get("alchemist_conf", 0)}
 CACHED_ANALYSIS[key] = result
 return result
detect_ocl_with_tf = detect_ocl
detect_sbr_rbs_with_tf = detect_sbr_rbs
detect_support_resistance = detect_sr
detect_candle_trigger = detect_candle
get_all_key_levels = get_all_levels
find_next_zones_v138 = find_next_zones
refine_recursive_no_master = refine_no_master
build_counter_signal = build_counter
find_next_zones_v13 = find_next_zones
