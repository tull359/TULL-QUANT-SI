import requests
from datetime import datetime, timedelta, timezone
from trigger_tables import PAIRS, MAX_ENTRY_DISTANCE
import time
CONFIG = {
 "XAUUSD": {"sl_major": 4.0, "tp_major": 8.0, "sl_minor": 2.0, "tp_minor": 4.0, "tv": "OANDA:XAUUSD"},
 "BTCUSD": {"sl_major": 80.0, "tp_major": 160.0, "sl_minor": 40.0, "tp_minor": 80.0, "tv": " BINANCE:BTCUSD"},
}
NEWS_TIMES = [
 ("2026-12-04T13:30:00Z", "NFP / Jobs", "VOLATILE - Expect Big Move"),
 ("2026-12-10T13:30:00Z", "CPI Inflation", "VOLATILE - Expect Big Move"),
 ("2026-12-17T19:00:00Z", "FOMC / Fed Rate", "VOLATILE - Expect Big Move"),
]
ACTIVE_SIGNALS = {}
ACTIVE_COUNTERS = {}
CACHED_ANALYSIS = {}
LOCK_MINUTES = 60
def _is_locked_expired(locked, now_ts):
 if not locked: return True
 if now_ts - locked.get("locked_at", 0) > LOCK_MINUTES * 60: return True
 return False
def _check_tp_sl_hit(locked, price):
 if not locked or locked.get("entry") is None: return None
 entry = locked["entry"]; sl = locked.get("sl"); tp1 = locked.get("tp1"); tp2 = locked.get("tp2")
 sig = locked.get("signal","")
 if "BUY" in sig:
 if sl is not None and price <= sl: return "SL"
 if tp2 is not None and price >= tp2: return "TP"
 if tp1 is not None and price >= tp1: return "TP1"
 if "SELL" in sig:
 if sl is not None and price >= sl: return "SL"
 if tp2 is not None and price <= tp2: return "TP"
 if tp1 is not None and price <= tp1: return "TP1"
 return None
def _current_m5_bucket():
 now = datetime.now(timezone.utc)
 bucket_min = (now.minute // 5) * 5
 return now.strftime("%Y-%m-%d %H:") + f"{bucket_min:02d}"
def is_zone_mitigated(candles, top, bottom, direction):
 if not candles or len(candles) < 5: return False
 check = candles[:-1]
 for c in check[-80:]:
 if direction == 1 and c["close"] < bottom: return True
 if direction == -1 and c["close"] > top: return True
 return False
def mitigation_status(candles, top, bottom, direction):
 if is_zone_mitigated(candles, top, bottom, direction):
 return True, "MITIGATED ❌ DEAD - Price closed beyond zone, DROP TO LOWER TF"
 return False, "UNMITIGATED ✅ ALIVE - Never closed beyond, tradeable"
def get_all_key_levels(candles, tf_label):
 levels=[]
 for s in detect_support_resistance(candles, tf_label):
 levels.append({"dir": s["dir"], "type": f"{tf_label} {s['type']}", "price": s["price"], "top": s["price"]+1, "bottom": s["price"]-1, "mid": s["price"], "reason": s["txt"]})
 ocl = detect_ocl_with_tf(candles, tf_label)
 if ocl:
 d = 1 if ocl["price"] < (candles[-1]["close"] if candles else ocl["price"]) else -1
 levels.append({"dir": d, "type": f"{tf_label} OCL", "price": ocl["price"], "top": ocl["price"]+1, "bottom": ocl["price"]-1, "mid": ocl["price"], "reason": ocl["txt"]})
 sbr = detect_sbr_rbs_with_tf(candles, tf_label)
 if sbr:
 levels.append({"dir": sbr["dir"], "type": f"{tf_label} {sbr['kind']}", "price": sbr["price"], "top": sbr["price"]+1, "bottom": sbr["price"]-1, "mid": sbr["price"], "reason": sbr["txt"]})
 for f in detect_fvg(candles, tf_label)[-6:]:
 levels.append({"dir": f["dir"], "type": f"{tf_label} FVG", "price": f["mid"], "top": f["top"], "bottom": f["bottom"], "mid": f["mid"], "reason": f["txt"]})
 highs, lows = find_swings(candles, 2)
 for _, h in highs[-3:]:
 levels.append({"dir": -1, "type": f"{tf_label} Resistance", "price": h, "top": h+1, "bottom": h-1, "mid": h, "reason": f"{tf_label} Resistance {h:.2f} - Swing High"})
 for _, l in lows[-3:]:
 levels.append({"dir": 1, "type": f"{tf_label} Support", "price": l, "top": l+1, "bottom": l-1, "mid": l, "reason": f"{tf_label} Support {l:.2f} - Swing Low"})
 return levels
def find_levels_inside(parent_zone, child_candles, child_tf, direction):
 p_top = parent_zone.get("top", parent_zone.get("mid",0)+1)
 p_bot = parent_zone.get("bottom", parent_zone.get("mid",0)-1)
 tol = 5.0 if child_tf=="M15" else (3.0 if child_tf=="M5" else 2.0)
 all_child = get_all_key_levels(child_candles, child_tf)
 inside=[]
 for lvl in all_child:
 if lvl["dir"] != direction: continue
 if p_bot - tol <= lvl["mid"] <= p_top + tol:
 mit,_ = mitigation_status(child_candles, lvl["top"], lvl["bottom"], direction)
 if not mit:
 inside.append({**lvl, "mitigated": False})
 inside=sorted(inside, key=lambda x: abs(x["mid"]-parent_zone.get("mid",0)))
 return inside
def refine_recursive_no_master(direction, price, h1_candles, m15_candles, m5_candles, m1_candles):
 h1_levels = [l for l in get_all_key_levels(h1_candles, "H1") if l["dir"]==direction] if h1_candles else []
 h1_levels = sorted(h1_levels, key=lambda x: abs(x["mid"]-price))
 chain_log=[]
 for h1 in h1_levels[:6]:
 mit_h,_ = mitigation_status(h1_candles, h1["top"], h1["bottom"], direction)
 if mit_h:
 chain_log.append(f"H1 {h1['type']} {h1['mid']:.2f} MITIGATED ❌ -> DROP to M15")
 m15_inside = find_levels_inside(h1, m15_candles, "M15", direction) if m15_candles else []
 if not m15_inside:
 all_m15 = [l for l in get_all_key_levels(m15_candles, "M15") if l["dir"]==direction] if m15_candles else []
 all_m15 = sorted(all_m15, key=lambda x: abs(x["mid"]-price))
 for cand in all_m15[:3]:
 mit_c,_ = mitigation_status(m15_candles, cand["top"], cand["bottom"], direction)
 if not mit_c: m15_inside=; break
 for m15 in m15_inside:
 mit_m15,_ = mitigation_status(m15_candles, m15["top"], m15["bottom"], direction)
 if mit_m15:
 chain_log.append(f"M15 {m15['type']} {m15['mid']:.2f} MITIGATED ❌ -> DROP to M5")
 m5_inside = find_levels_inside(m15, m5_candles, "M5", direction) if m5_candles else []
 if m5_inside:
 best=m5_inside[0]
 mit_m5,_ = mitigation_status(m5_candles, best["top"], best["bottom"], direction)
 if not mit_m5:
 entry_price = best["bottom"] if direction==-1 else best["top"]
 rz={"dir": direction, "mid": entry_price, "top": best["top"], "bottom": best["bottom"], "age":0, "type": f"REFINED H1 MITIGATED -> M15 MITIGATED -> M5 {best['type']} UNMITIGATED", "raw_mid": best["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} MITIGATED ❌ -> M15 {m15['type']} {m15['mid']:.2f} MITIGATED ❌ -> M5 {best['type']} {best['mid']:.2f} UNMITIGATED ✅ Entry edge {entry_price:.2f} | Chain: {' | '.join(chain_log)}"
 return rz, txt
 m1_inside = find_levels_inside(m15, m1_candles, "M1", direction) if m1_candles else []
 if m1_inside:
 best=m1_inside[0]
 entry_price = best["bottom"] if direction==-1 else best["top"]
 rz={"dir": direction, "mid": entry_price, "top": best["top"], "bottom": best["bottom"], "age":0, "type": f"REFINED H1 MITIGATED -> M15 MITIGATED -> M5 MITIGATED -> M1 {best['type']} UNMITIGATED", "raw_mid": best["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} MITIGATED ❌ -> M15 MITIGATED ❌ -> M5 MITIGATED ❌ -> M1 {best['type']} {best['mid']:.2f} UNMITIGATED ✅ Entry edge {entry_price:.2f}"
 return rz, txt
 continue
 else:
 m5_inside = find_levels_inside(m15, m5_candles, "M5", direction) if m5_candles else []
 if m5_inside:
 best=m5_inside[0]
 entry_price = best["bottom"] if direction==-1 else best["top"]
 rz={"dir": direction, "mid": entry_price, "top": best["top"], "bottom": best["bottom"], "age":0, "type": f"REFINED H1 MITIGATED -> M15 {m15['type']} -> M5 {best['type']} UNMITIGATED", "raw_mid": best["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} MITIGATED ❌ -> M15 {m15['type']} {m15['mid']:.2f} UNMITIGATED ✅ -> M5 {best['type']} {best['mid']:.2f} UNMITIGATED ✅ Entry edge {entry_price:.2f}"
 return rz, txt
 entry_price = m15["bottom"] if direction==-1 else m15["top"]
 rz={"dir": direction, "mid": entry_price, "top": m15["top"], "bottom": m15["bottom"], "age":0, "type": f"REFINED H1 MITIGATED -> M15 {m15['type']} UNMITIGATED", "raw_mid": m15["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} MITIGATED ❌ -> M15 {m15['type']} {m15['mid']:.2f} UNMITIGATED ✅ Entry edge {entry_price:.2f}"
 return rz, txt
 m5_all = [l for l in get_all_key_levels(m5_candles, "M5") if l["dir"]==direction] if m5_candles else []
 m5_all = sorted(m5_all, key=lambda x: abs(x["mid"]-price))
 for cand in m5_all[:3]:
 mit_c,_ = mitigation_status(m5_candles, cand["top"], cand["bottom"], direction)
 if not mit_c:
 entry_price = cand["bottom"] if direction==-1 else cand["top"]
 rz={"dir": direction, "mid": entry_price, "top": cand["top"], "bottom": cand["bottom"], "age":0, "type": f"REFINED H1 MITIGATED -> M5 {cand['type']} UNMITIGATED", "raw_mid": cand["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} MITIGATED ❌ -> M5 {cand['type']} {cand['mid']:.2f} UNMITIGATED ✅ Entry edge {entry_price:.2f} (No M15 inside)"
 return rz, txt
 continue
 else:
 m15_inside = find_levels_inside(h1, m15_candles, "M15", direction) if m15_candles else []
 if m15_inside:
 m15 = m15_inside[0]
 mit_m15,_ = mitigation_status(m15_candles, m15["top"], m15["bottom"], direction)
 if mit_m15:
 chain_log.append(f"M15 {m15['type']} {m15['mid']:.2f} MITIGATED ❌ -> DROP to M5 (H1 was UNMITIGATED but M15 dead)")
 m5_inside = find_levels_inside(m15, m5_candles, "M5", direction) if m5_candles else []
 if m5_inside:
 best=m5_inside[0]
 entry_price = best["bottom"] if direction==-1 else best["top"]
 rz={"dir": direction, "mid": entry_price, "top": best["top"], "bottom": best["bottom"], "age":0, "type": f"REFINED H1 {h1['type']} -> M15 MITIGATED -> M5 {best['type']} UNMITIGATED", "raw_mid": best["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED ✅ -> M15 {m15['type']} {m15['mid']:.2f} MITIGATED ❌ -> M5 {best['type']} {best['mid']:.2f} UNMITIGATED ✅ Entry edge {entry_price:.2f}"
 return rz, txt
 m1_inside = find_levels_inside(m15, m1_candles, "M1", direction) if m1_candles else []
 if m1_inside:
 best=m1_inside[0]
 entry_price = best["bottom"] if direction==-1 else best["top"]
 rz={"dir": direction, "mid": entry_price, "top": best["top"], "bottom": best["bottom"], "age":0, "type": f"REFINED H1 -> M15 MITIGATED -> M1 {best['type']} UNMITIGATED", "raw_mid": best["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED ✅ -> M15 MITIGATED ❌ -> M1 {best['type']} {best['mid']:.2f} UNMITIGATED ✅ Entry edge {entry_price:.2f}"
 return rz, txt
 entry_price = h1["bottom"] if direction==-1 else h1["top"]
 rz={"dir": direction, "mid": entry_price, "top": h1["top"], "bottom": h1["bottom"], "age":0, "type": f"{h1['type']} UNMITIGATED (Lower TFs mitigated, using H1)", "raw_mid": h1["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED ✅ - Lower TFs MITIGATED ❌, using H1 edge {entry_price:.2f}"
 return rz, txt
 else:
 m5_inside = find_levels_inside(m15, m5_candles, "M5", direction) if m5_candles else []
 if m5_inside:
 best=m5_inside[0]
 entry_price = best["bottom"] if direction==-1 else best["top"]
 rz={"dir": direction, "mid": entry_price, "top": best["top"], "bottom": best["bottom"], "age":0, "type": f"REFINED H1 {h1['type']} -> M15 {m15['type']} -> M5 {best['type']} UNMITIGATED", "raw_mid": best["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED ✅ -> M15 {m15['type']} {m15['mid']:.2f} UNMITIGATED ✅ -> M5 {best['type']} {best['mid']:.2f} UNMITIGATED ✅ Entry edge {entry_price:.2f}"
 return rz, txt
 entry_price = m15["bottom"] if direction==-1 else m15["top"]
 rz={"dir": direction, "mid": entry_price, "top": m15["top"], "bottom": m15["bottom"], "age":0, "type": f"REFINED H1 {h1['type']} -> M15 {m15['type']} UNMITIGATED", "raw_mid": m15["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED ✅ -> M15 {m15['type']} {m15['mid']:.2f} UNMITIGATED ✅ Entry edge {entry_price:.2f}"
 return rz, txt
 else:
 entry_price = h1["bottom"] if direction==-1 else h1["top"]
 rz={"dir": direction, "mid": entry_price, "top": h1["top"], "bottom": h1["bottom"], "age":0, "type": f"{h1['type']} UNMITIGATED", "raw_mid": h1["mid"]}
 txt=f"REFINED ✅ H1 {h1['type']} {h1['mid']:.2f} UNMITIGATED ✅ (No M15 inside) Entry edge {entry_price:.2f}"
 return rz, txt
 return None, f"All key levels MITIGATED ❌ on H1/M15/M5/M1 - No UNMITIGATED zone found - NO TRADE | Chain: {' | '.join(chain_log)}"
def get_gold_spot():
 try:
 r = requests.get("https://data-asg.goldprice.org/dbXRates/USD", timeout=6, headers={"User-Agent": "Mozilla/5.0"})
 d = r.json(); price = float(d["items"][0].get("curr", 0))
 if 1000 < price < 10000: return price, "GoldPrice.org Spot ✅"
 except: pass
 try:
 r = requests.get("https://api.gold-api.com/price/XAU", timeout=6, headers={"User-Agent": "Mozilla/5.0"})
 d = r.json(); price = float(d.get("price", 0))
 if 1000 < price < 10000: return price, "Gold-API Spot ✅"
 except: pass
 try:
 r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=PAXGUSDT", timeout=6)
 d = r.json(); price = float(d.get("price", 0))
 if 1000 < price < 10000: return price, " Binance PAXG Spot ✅ (Gold)"
 except: pass
 return 0, "Gold Spot Fail"
def get_btc_spot():
 try:
 r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT", timeout=6)
 d = r.json(); price = float(d.get("price", 0))
 if price > 1000: return price, " Binance BTCUSDT Spot ✅"
 except: pass
 try:
 r = requests.get("https://api.coinbase.com/v2/prices/BTC-USD/spot", timeout=6)
 d = r.json(); price = float(d["data"]["amount"])
 if price > 1000: return price, " Coinbase BTC Spot ✅"
 except: pass
 return 0, "BTC Spot Fail"
def get_spot_price(pair="XAUUSD"):
 if pair == "XAUUSD":
 price, src = get_gold_spot()
 if price > 0: return price, src
 else:
 price, src = get_btc_spot()
 if price > 0: return price, src
 try:
 m5 = fetch_candles(pair, "5m", 5)
 if m5 and m5[-1]["close"] > 0: return m5[-1]["close"], " Binance Candle Last Close ✅"
 except: pass
 return 0, "No Price"
def _in_session():
 now = datetime.now(timezone.utc) + timedelta(hours=3); mins = now.hour*60 + now.minute
 if 600 <= mins <= 780: return True, "London"
 if 930 <= mins <= 1080: return True, "New York"
 return True, "Anytime"
def _in_news():
 now = datetime.now(timezone.utc)
 for t, name, bias in NEWS_TIMES:
 dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
 diff = (dt - now).total_seconds() / 60
 if 0 <= diff <= 30: return True, f"📰 NEWS IN {int(diff)} MINS: {name} - {bias}", bias
 return False, None, "No News"
def fetch_from_binance_symbol(symbol, interval="5m", limit=200):
 try:
 m = {"1m":"1m","5m":"5m","15m":"15m","1h":"1h","4h":"4h"}.get(interval,"5m")
 r = requests.get("https://api.binance.com/api/v3/klines", params={"symbol":symbol,"interval":m,"limit":limit}, timeout=10)
 data = r.json()
 if not isinstance(data, list) or len(data)==0: return []
 return [{"time": datetime.fromtimestamp(row[0]/1000), "open": float(row[1]), "high": float(row[2]), "low": float(row[3]), "close": float(row[4]), "volume": float(row[5])} for row in data]
 except: return []
def fetch_candles(pair, interval="15m", days=5):
 limit = 200 if interval in ["1m","5m","15m"] else 100
 if pair == "BTCUSD":
 c = fetch_from_binance_symbol("BTCUSDT", interval, limit)
 if c: return c
 return []
 else:
 c = fetch_from_binance_symbol("PAXGUSDT", interval, limit)
 if c: return c
 c2 = fetch_from_binance_symbol("XAUTUSDT", interval, limit)
 if c2: return c2
 return []
def find_swings(candles, n=2):
 highs=[]; lows=[]
 for i in range(n, len(candles)-n):
 h=candles[i]["high"]; l=candles[i]["low"]
 if h==max(c["high"] for c in candles[i-n:i+n+1]): highs.append((i,h))
 if l==min(c["low"] for c in candles[i-n:i+n+1]): lows.append((i,l))
 return highs,lows
def detect_fvg(candles, tf_label="M5"):
 fvgs=[]
 for i in range(1, len(candles)-1):
 c1=candles[i-1]; c3=candles[i+1]
 if c1["high"] < c3["low"]:
 gap_top=c3["low"]; gap_bottom=c1["high"]; mid=(gap_top+gap_bottom)/2
 fvgs.append({"tf":tf_label,"type":"FVG","dir":1,"top":round(gap_top,2),"bottom":round(gap_bottom,2),"mid":round(mid,2),"price":round(mid,2),"txt":f"{tf_label} FVG Bullish {gap_bottom:.2f}-{gap_top:.2f}"})
 if c1["low"] > c3["high"]:
 gap_top=c1["low"]; gap_bottom=c3["high"]; mid=(gap_top+gap_bottom)/2
 fvgs.append({"tf":tf_label,"type":"FVG","dir":-1,"top":round(gap_top,2),"bottom":round(gap_bottom,2),"mid":round(mid,2),"price":round(mid,2),"txt":f"{tf_label} FVG Bearish {gap_bottom:.2f}-{gap_top:.2f}"})
 return fvgs
def detect_sbr_rbs_with_tf(candles, tf_label="M5"):
 if len(candles)<10: return None
 highs,lows=find_swings(candles,2)
 for idx,sh in reversed(highs[-6:]):
 for j in range(idx+2,len(candles)):
 if candles[j]["close"]>sh:
 return {"price":sh,"kind":"RBS","dir":1,"tf":tf_label,"txt":f"{tf_label} RBS {sh:.2f} - Old Resistance now Support"}
 for idx,sl in reversed(lows[-6:]):
 for j in range(idx+2,len(candles)):
 if candles[j]["close"]<sl:
 return {"price":sl,"kind":"SBR","dir":-1,"tf":tf_label,"txt":f"{tf_label} SBR {sl:.2f} - Old Support now Resistance"}
 return None
def detect_ocl_with_tf(candles, tf_label="M5"):
 if len(candles)<20: return None
 window=candles[-50:]
 max_vol=max(c["volume"] for c in window)
 if max_vol==0: return None
 for c in reversed(window):
 if c["volume"]>=max_vol*0.95:
 return {"price":c["close"],"tf":tf_label,"txt":f"{tf_label} OCL {c['close']:.2f} - Highest Volume Candle Close"}
 return None
def detect_support_resistance(candles, tf_label="M5"):
 highs,lows=find_swings(candles,2)
 out=[]
 if lows: out.append({"price":lows[-1][1],"tf":tf_label,"type":"Support","dir":1,"txt":f"{tf_label} Support {lows[-1][1]:.2f} - Swing Low"})
 if highs: out.append({"price":highs[-1][1],"tf":tf_label,"type":"Resistance","dir":-1,"txt":f"{tf_label} Resistance {highs[-1][1]:.2f} - Swing High"})
 return out
def detect_bos(candles, tf_label="M5"):
 if len(candles)<12: return 0,None,f"No BOS {tf_label}"
 past = candles[:-3]
 highs,lows=find_swings(past,2)
 if not highs or not lows: return 0,None,f"No BOS {tf_label}"
 last=candles[-1]
 prev_high=highs[-1][1] if len(highs)>=1 else None
 prev_low=lows[-1][1] if len(lows)>=1 else None
 closes=[c["close"] for c in candles[-3:]]
 if prev_high is not None and max(closes)>prev_high: return 1,prev_high,f"{tf_label} BOS UP ✅ Broke {prev_high:.2f} (last 3 closes)"
 if prev_low is not None and min(closes)<prev_low: return -1,prev_low,f"{tf_label} BOS DOWN ✅ Broke {prev_low:.2f} (last 3 closes)"
 return 0,None,f"No BOS {tf_label} - Price {last['close']:.2f} inside {prev_low:.2f}-{prev_high:.2f}"
def detect_htf_bias(candles):
 bos_dir,_,bos_txt=detect_bos(candles,"H1")
 if bos_dir==1: return 1,f"H1 BOS Bullish - {bos_txt}"
 if bos_dir==-1: return -1,f"H1 BOS Bearish - {bos_txt}"
 if len(candles)>=10:
 if candles[-1]["close"]>candles[-10]["close"]: return 1,"H1 Bias Bullish - Higher close"
 if candles[-1]["close"]<candles[-10]["close"]: return -1,"H1 Bias Bearish - Lower close"
 return 0,"H1 Bias Neutral"
def detect_third_tap(candles, direction):
 if len(candles)<20: return False,"No Trendline"
 highs,lows=find_swings(candles,2)
 pts=lows if direction==1 else highs
 if len(pts)<3: return False,"Less than 3 swings"
 (i1,y1),(i2,y2),(i3,y3)=pts[-3],pts[-2],pts[-1]
 if i2==i1 or i3==i2: return False,"No Trendline"
 slope=(y2-y1)/(i2-i1); projected=y2+slope*(i3-i2)
 if abs(y3-projected)/max(abs(projected),1)<0.0015: return True,f"3rd Tap ✅ Trendline {projected:.2f}"
 return False,"No 3rd Tap"
def detect_candle_trigger(candles):
 if len(candles)<2: return 0,"No Candle"
 prev=candles[-2]; curr=candles[-1]
 body=abs(curr["close"]-curr["open"]); rng=curr["high"]-curr["low"]
 if rng==0: return 0,"No Candle"
 lower_wick=min(curr["open"],curr["close"])-curr["low"]
 upper_wick=curr["high"]-max(curr["open"],curr["close"])
 if prev["close"]<prev["open"] and curr["close"]>curr["open"] and curr["open"]<=prev["close"] and curr["close"]>=prev["open"]: return 1,"Bullish Engulfing ✅"
 if prev["close"]>prev["open"] and curr["close"]<curr["open"] and curr["open"]>=prev["close"] and curr["close"]<=prev["open"]: return -1,"Bearish Engulfing ✅"
 if lower_wick>rng*0.6 and body<rng*0.3: return 1,"Hammer ✅"
 if upper_wick>rng*0.6 and body<rng*0.3: return -1,"Shooting Star ✅"
 if body<rng*0.1: return 0,"Doji - Wait"
 return 0,"No Trigger Candle"
def detect_strong_ob(candles, direction):
 if len(candles)<12: return False,"No Strong OB"
 prev=candles[-2]; curr=candles[-1]
 is_eng=False
 if direction==1: is_eng=prev["close"]<prev["open"] and curr["close"]>curr["open"] and curr["open"]<=prev["close"] and curr["close"]>=prev["open"]
 else: is_eng=prev["close"]>prev["open"] and curr["close"]<curr["open"] and curr["open"]>=prev["close"] and curr["close"]<=prev["open"]
 if not is_eng: return False,"No Engulfing OB"
 recent_low=min(c["low"] for c in candles[-11:-1]); recent_high=max(c["high"] for c in candles[-11:-1])
 swept=(curr["low"]<recent_low) if direction==1 else (curr["high"]>recent_high)
 if swept: return True,"STRONG OB ✅ Engulf + Sweep"
 return False,"Weak OB - No Sweep"
def pick_zone(candles, direction, tf_label="M5"):
 sbr=detect_sbr_rbs_with_tf(candles,tf_label)
 if sbr and sbr["dir"]==direction:
 mit,_=mitigation_status(candles, sbr["price"]+1, sbr["price"]-1, direction)
 if not mit:
 return {"dir":direction,"mid":sbr["price"],"top":sbr["price"]+1,"bottom":sbr["price"]-1,"age":0,"type":f"{tf_label} {sbr['kind']} UNMITIGATED"}, sbr["txt"] + " UNMITIGATED ✅"
 strong_ok,_=detect_strong_ob(candles,direction)
 if strong_ok:
 c=candles[-1]
 mit,_=mitigation_status(candles, c["high"], c["low"], direction)
 if not mit:
 return {"dir":direction,"mid":(c["high"]+c["low"])/2,"top":c["high"],"bottom":c["low"],"age":0,"type":f"{tf_label} STRONG OB UNMITIGATED"}, "Strong OB Zone UNMITIGATED ✅"
 ocl=detect_ocl_with_tf(candles,tf_label)
 if ocl:
 mit,_=mitigation_status(candles, ocl["price"]+1, ocl["price"]-1, direction)
 if not mit:
 return {"dir":direction,"mid":ocl["price"],"top":ocl["price"]+1,"bottom":ocl["price"]-1,"age":0,"type":f"{tf_label} OCL UNMITIGATED"}, ocl["txt"] + " UNMITIGATED ✅"
 fvgs=detect_fvg(candles,tf_label)
 if fvgs:
 f=[x for x in fvgs if x["dir"]==direction]
 for cand in reversed(f):
 mit,_=mitigation_status(candles, cand["top"], cand["bottom"], direction)
 if not mit:
 return {"dir":direction,"mid":cand["mid"],"top":cand["top"],"bottom":cand["bottom"],"age":0,"type":f"{tf_label} FVG UNMITIGATED"}, cand["txt"] + " UNMITIGATED ✅"
 return None,"No Unmitigated Zone - All zones MITIGATED ❌"
def build_reason_parts(pair, price, m5_candles, h1_candles):
 parts=[]
 h1_rbs=detect_sbr_rbs_with_tf(h1_candles,"H1") if h1_candles else None
 if h1_rbs:
 mit,_=mitigation_status(h1_candles, h1_rbs["price"]+1, h1_rbs["price"]-1, h1_rbs["dir"])
 parts.append(h1_rbs["txt"] + (" MITIGATED ❌" if mit else " UNMITIGATED ✅"))
 h1_ocl=detect_ocl_with_tf(h1_candles,"H1") if h1_candles else None
 if h1_ocl: parts.append(h1_ocl["txt"])
 for s in detect_support_resistance(h1_candles,"H1") if h1_candles else []: parts.append(s["txt"])
 h1_fvgs=detect_fvg(h1_candles,"H1") if h1_candles else []
 if h1_fvgs:
 last=h1_fvgs[-1]
 mit,_=mitigation_status(h1_candles, last["top"], last["bottom"], last["dir"])
 parts.append(last["txt"] + (" MITIGATED ❌" if mit else " UNMITIGATED ✅"))
 m5_rbs=detect_sbr_rbs_with_tf(m5_candles,"M5") if m5_candles else None
 if m5_rbs:
 mit,_=mitigation_status(m5_candles, m5_rbs["price"]+1, m5_rbs["price"]-1, m5_rbs["dir"])
 parts.append(m5_rbs["txt"] + (" MITIGATED ❌" if mit else " UNMITIGATED ✅"))
 m5_ocl=detect_ocl_with_tf(m5_candles,"M5") if m5_candles else None
 if m5_ocl: parts.append(m5_ocl["txt"])
 for s in detect_support_resistance(m5_candles,"M5") if m5_candles else []: parts.append(s["txt"])
 m5_fvgs=detect_fvg(m5_candles,"M5") if m5_candles else []
 if m5_fvgs:
 last=m5_fvgs[-1]
 mit,_=mitigation_status(m5_candles, last["top"], last["bottom"], last["dir"])
 parts.append(last["txt"] + (" MITIGATED ❌" if mit else " UNMITIGATED ✅"))
 return parts
def find_next_zones_v138(pair, price, m5_candles, h1_candles):
 if not m5_candles or price==0: return []
 candidates=[]
 h1_rbs=detect_sbr_rbs_with_tf(h1_candles,"H1") if h1_candles else None
 if h1_rbs: candidates.append({"dir":h1_rbs["dir"],"type":f"H1 {h1_rbs['kind']}","price":round(h1_rbs["price"],2),"top":round(h1_rbs["price"]+1,2),"bottom":round(h1_rbs["price"]-1,2),"tf":"H1","reason":h1_rbs["txt"]})
 m5_rbs=detect_sbr_rbs_with_tf(m5_candles,"M5") if m5_candles else None
 if m5_rbs: candidates.append({"dir":m5_rbs["dir"],"type":f"M5 {m5_rbs['kind']}","price":round(m5_rbs["price"],2),"top":round(m5_rbs["price"]+1,2),"bottom":round(m5_rbs["price"]-1,2),"tf":"M5","reason":m5_rbs["txt"]})
 for tf_c, tf_l in [(h1_candles,"H1"),(m5_candles,"M5")]:
 fvgs=detect_fvg(tf_c,tf_l) if tf_c else []
 near_limit=40 if pair=="XAUUSD" else 800
 for f in fvgs[-4:]:
 if abs(f["mid"]-price) < near_limit:
 candidates.append({"dir":f["dir"],"type":f"{tf_l} FVG","price":round(f["mid"],2),"top":round(f["top"],2),"bottom":round(f["bottom"],2),"tf":tf_l,"reason":f["txt"]})
 for tf_c, tf_l in [(h1_candles,"H1"),(m5_candles,"M5")]:
 ocl=detect_ocl_with_tf(tf_c,tf_l) if tf_c else None
 if ocl:
 d=1 if ocl["price"] < price else -1
 candidates.append({"dir":d,"type":f"{tf_l} OCL","price":round(ocl["price"],2),"top":round(ocl["price"]+1,2),"bottom":round(ocl["price"]-1,2),"tf":tf_l,"reason":ocl["txt"]})
 for s in detect_support_resistance(h1_candles,"H1") if h1_candles else []:
 candidates.append({"dir":s["dir"],"type":f"H1 {s['type']}","price":round(s["price"],2),"top":round(s["price"]+1,2),"bottom":round(s["price"]-1,2),"tf":"H1","reason":s["txt"]})
 for s in detect_support_resistance(m5_candles,"M5") if m5_candles else []:
 candidates.append({"dir":s["dir"],"type":f"M5 {s['type']}","price":round(s["price"],2),"top":round(s["price"]+1,2),"bottom":round(s["price"]-1,2),"tf":"M5","reason":s["txt"]})
 for tf_c, tf_l in [(h1_candles,"H1"),(m5_candles,"M5")]:
 if tf_c:
 highs,lows=find_swings(tf_c,2)
 for _,h in highs[-3:]:
 if h > price:
 candidates.append({"dir":-1,"type":f"{tf_l} Resistance (Swing High)","price":round(h,2),"top":round(h+1,2),"bottom":round(h-1,2),"tf":tf_l,"reason":f"{tf_l} Resistance {h:.2f} - Swing High"})
 for _,l in lows[-3:]:
 if l < price:
 candidates.append({"dir":1,"type":f"{tf_l} Support (Swing Low)","price":round(l,2),"top":round(l+1,2),"bottom":round(l-1,2),"tf":tf_l,"reason":f"{tf_l} Support {l:.2f} - Swing Low"})
 for c in candidates: c["distance"]=round(abs(price-c["price"]),2)
 candidates=sorted(candidates, key=lambda x: x["distance"])
 merge_tol=2.0 if pair=="XAUUSD" else 50.0
 merged=[]; used=[False]*len(candidates)
 for i, c in enumerate(candidates):
 if used[i]: continue
 group=[c]; used[i]=True
 for j in range(i+1, len(candidates)):
 if not used[j] and abs(candidates[j]["price"]-c["price"]) <= merge_tol and candidates[j]["dir"]==c["dir"]:
 group.append(candidates[j]); used[j]=True
 reasons=" + ".join([g["reason"] for g in group]); types=" + ".join(sorted(set([g["type"] for g in group])))
 avg_price=round(sum(g["price"] for g in group)/len(group),2); top=round(max(g["top"] for g in group),2); bottom=round(min(g["bottom"] for g in group),2)
 merged.append({"dir":c["dir"],"type":types,"price":avg_price,"top":top,"bottom":bottom,"tf":c["tf"],"reason":reasons,"distance":round(abs(price-avg_price),2),"confluence":len(group),"txt":f"{'BUY' if c['dir']==1 else 'SELL'} Zone {avg_price:.2f} - {types} - {abs(price-avg_price):.2f} away - WHY: {reasons}"})
 merged=sorted(merged, key=lambda x: (-x["confluence"], x["distance"]))
 filtered=[]
 for z in merged:
 mit,_=mitigation_status(m5_candles, z["top"], z["bottom"], z["dir"])
 if mit:
 z["mitigated"]=True; z["reason"]=z["reason"] + " MITIGATED ❌ DEAD - SKIPPED"
 continue
 z["mitigated"]=False; z["reason"]=z["reason"] + " UNMITIGATED ✅"
 filtered.append(z)
 merged=filtered
 buy_z=[z for z in merged if z["dir"]==1 and z["price"] < price]
 sell_z=[z for z in merged if z["dir"]==-1 and z["price"] > price]
 if not sell_z:
 all_sell=[z for z in merged if z["dir"]==-1]
 if all_sell: sell_z=[sorted(all_sell, key=lambda x: x["price"], reverse=True)[0]]
 if not buy_z:
 all_buy=[z for z in merged if z["dir"]==1]
 if all_buy: buy_z=[sorted(all_buy, key=lambda x: x["price"], reverse=True)[0]]
 out=[]
 if buy_z: out.append({**buy_z[0], "label":"NEXT BUY ZONE 🎯 UNMITIGATED"})
 if sell_z: out.append({**sell_z[0], "label":"NEXT SELL ZONE 🎯 UNMITIGATED"})
 if len(buy_z)>1: out.append({**buy_z[1], "label":"2nd BUY ZONE"})
 if len(sell_z)>1: out.append({**sell_z[1], "label":"2nd SELL ZONE"})
 return out
def build_counter_signal(pair, price, entry_candles, htf_candles, htf_dir, next_zones, candle_dir, candle_txt, in_news, news_t):
 cfg=CONFIG
 empty={"signal":"WAIT","conf":0,"reason":"No Counter Zone - No data","entry":None,"sl":None,"tp1":None,"tp2":None,"tp3":None,"trigger":"No Counter Zone","step":"NO COUNTER ZONE","entry_type":"--","bias":"NEUTRAL","is_counter":False}
 if htf_dir==0 or not next_zones or not entry_candles: return empty
 if htf_dir==1:
 sell_zones=[z for z in next_zones if z["dir"]==-1]; buy_zones=[z for z in next_zones if z["dir"]==1]
 if not sell_zones: return empty
 zone=sell_zones[0]; liq_zone=buy_zones[0] if buy_zones else None
 near_tol=6.0 if pair=="XAUUSD" else 150.0; dist=abs(price-zone["price"])
 entry_pb=round(zone["price"],2); sl_pb=round(entry_pb+cfg["sl_minor"],2)
 tp2_pb=round(liq_zone["price"],2) if liq_zone else round(entry_pb-cfg["tp_minor"],2); tp1_pb=round(entry_pb - (entry_pb-tp2_pb)*0.5,2)
 if dist>near_tol:
 return {"signal":"PULLBACK SELL","conf":45,"reason":f"⏳ PULLBACK SELL (COUNTER): Price {price:.2f} is {dist:.2f} away, pulling back UP to SELL Zone {zone['price']:.2f} ({zone['type']}) UNMITIGATED ✅ - WHY: {zone.get('reason','')} - When it reaches, SELL to liquidity {liq_zone['price'] if liq_zone else '--'}. Small size, TP = liquidity.","entry":entry_pb,"sl":sl_pb,"tp1":tp1_pb,"tp2":tp2_pb,"tp3":tp2_pb,"trigger":f"PULLBACK SELL - Price heading to {zone['type']} {zone['price']:.2f} UNMITIGATED","step":f"⏳ PULLBACK SELL - Price pulling back to {zone['price']:.2f} UNMITIGATED","entry_type":zone["type"],"bias":"BEARISH (COUNTER)","is_counter":True,"counter_zone":zone,"liquidity_target":liq_zone}
 if candle_dir!=-1:
 return {"signal":"PULLBACK SELL","conf":55,"reason":f"⏳ PULLBACK SELL (COUNTER): Price AT SELL Zone {zone['price']:.2f} ({zone['type']}) UNMITIGATED ✅ - WHY: {zone.get('reason','')} - Waiting rejection candle (Shooting Star / Bearish Engulfing). Now: {candle_txt} - Entry {entry_pb} SL {sl_pb} TP {tp2_pb} (liquidity)","entry":entry_pb,"sl":sl_pb,"tp1":tp1_pb,"tp2":tp2_pb,"tp3":tp2_pb,"trigger":"AT SELL Zone - Wait Shooting Star / Bearish Engulfing","step":"AT SELL ZONE - WAIT REJECTION - PULLBACK SELL","entry_type":zone["type"],"bias":"BEARISH (COUNTER)","is_counter":True,"counter_zone":zone,"liquidity_target":liq_zone}
 reason=f"COUNTER-TREND SELL 🔄 AGAINST H1 BULLISH: Price hit UNMITIGATED SELL Zone {entry_pb:.2f} - WHY: {zone.get('reason','')} | Rejection: {candle_txt} | SELL towards liquidity / Buy Zone {liq_zone['price'] if liq_zone else '--'}"
 return {"signal":"COUNTER SELL","conf":78,"reason":reason,"entry":entry_pb,"sl":sl_pb,"tp1":tp1_pb,"tp2":tp2_pb,"tp3":tp2_pb,"trigger":f"COUNTER SELL: {zone['type']} + {candle_txt} + Sell to Liquidity UNMITIGATED","step":"ENTER COUNTER SELL - SMALL SIZE - TP = LIQUIDITY","entry_type":f"COUNTER {zone['type']}","bias":"BEARISH (COUNTER)","is_counter":True,"counter_zone":zone,"liquidity_target":liq_zone}
 else:
 buy_zones=[z for z in next_zones if z["dir"]==1]; sell_zones=[z for z in next_zones if z["dir"]==-1]
 if not buy_zones: return empty
 zone=buy_zones[0]; liq_zone=sell_zones[0] if sell_zones else None
 near_tol=6.0 if pair=="XAUUSD" else 150.0; dist=abs(price-zone["price"])
 entry_pb=round(zone["price"],2); sl_pb=round(entry_pb-cfg["sl_minor"],2)
 tp2_pb=round(liq_zone["price"],2) if liq_zone else round(entry_pb+cfg["tp_minor"],2); tp1_pb=round(entry_pb + (tp2_pb-entry_pb)*0.5,2)
 if dist>near_tol:
 return {"signal":"PULLBACK BUY","conf":45,"reason":f"⏳ PULLBACK BUY (COUNTER): Price {price:.2f} is {dist:.2f} away, pulling back DOWN to BUY Zone {zone['price']:.2f} ({zone['type']}) UNMITIGATED ✅ - WHY: {zone.get('reason','')} - When it reaches, BUY to liquidity {liq_zone['price'] if liq_zone else '--'}. Small size, TP = liquidity.","entry":entry_pb,"sl":sl_pb,"tp1":tp1_pb,"tp2":tp2_pb,"tp3":tp2_pb,"trigger":f"PULLBACK BUY - Price heading to {zone['type']} {zone['price']:.2f} UNMITIGATED","step":f"⏳ PULLBACK BUY - Price pulling back to {zone['price']:.2f} UNMITIGATED","entry_type":zone["type"],"bias":"BULLISH (COUNTER)","is_counter":True,"counter_zone":zone,"liquidity_target":liq_zone}
 if candle_dir!=1:
 return {"signal":"PULLBACK BUY","conf":55,"reason":f"⏳ PULLBACK BUY (COUNTER): Price AT BUY Zone {zone['price']:.2f} ({zone['type']}) UNMITIGATED ✅ - WHY: {zone.get('reason','')} - Waiting rejection candle (Hammer / Bullish Engulfing). Now: {candle_txt} - Entry {entry_pb} SL {sl_pb} TP {tp2_pb} (liquidity)","entry":entry_pb,"sl":sl_pb,"tp1":tp1_pb,"tp2":tp2_pb,"tp3":tp2_pb,"trigger":"At BUY Zone - Wait Hammer / Bullish Engulfing","step":"AT BUY ZONE - WAIT REJECTION - PULLBACK BUY","entry_type":zone["type"],"bias":"BULLISH (COUNTER)","is_counter":True,"counter_zone":zone,"liquidity_target":liq_zone}
 reason=f"COUNTER-TREND BUY 🔄 AGAINST H1 BEARISH: Price hit UNMITIGATED BUY Zone {entry_pb:.2f} - WHY: {zone.get('reason','')} | Rejection: {candle_txt} | BUY towards liquidity / Sell Zone {liq_zone['price'] if liq_zone else '--'}"
 return {"signal":"COUNTER BUY","conf":78,"reason":reason,"entry":entry_pb,"sl":sl_pb,"tp1":tp1_pb,"tp2":tp2_pb,"tp3":tp2_pb,"trigger":f"COUNTER BUY: {zone['type']} + {candle_txt} + Buy to Liquidity UNMITIGATED","step":"ENTER COUNTER BUY - SMALL SIZE - TP = LIQUIDITY","entry_type":f"COUNTER {zone['type']}","bias":"BULLISH (COUNTER)","is_counter":True,"counter_zone":zone,"liquidity_target":liq_zone}
def build_signal(pair, mode, price, price_source, in_sess, sess_name, in_news, news_t, news_bias):
 cfg=CONFIG
 if mode=="MAJOR":
 sl_buf=cfg["sl_major"]; tp_min=cfg["tp_major"]; max_dist=MAX_ENTRY_DISTANCE.get(pair,8.0)
 entry_candles=fetch_candles(pair,"5m",5); htf_candles=fetch_candles(pair,"1h",10); m15_candles=fetch_candles(pair,"15m",5); m1_candles=fetch_candles(pair,"1m",5); label="MAJOR M5"; tf_label="M5"
 else:
 sl_buf=cfg["sl_minor"]; tp_min=cfg["tp_minor"]; max_dist=MAX_ENTRY_DISTANCE.get(pair,4.0)/2
 entry_candles=fetch_candles(pair,"1m",5); htf_candles=fetch_candles(pair,"15m",5); m15_candles=fetch_candles(pair,"5m",5); m1_candles=fetch_candles(pair,"1m",5); label="MINOR M1 SCALP"; tf_label="M1"
 next_zones=find_next_zones_v138(pair, price, entry_candles, htf_candles) if entry_candles else []
 reason_parts=build_reason_parts(pair, price, entry_candles, htf_candles) if entry_candles else []
 if not entry_candles:
 return {"signal":"WAIT","conf":0,"reason":"No Binance candles - No data","entry":price,"sl":round(price-sl_buf,2),"tp1":round(price+tp_min,2),"tp2":round(price+tp_min*2,2),"tp3":round(price+tp_min*3,2),"trigger":"No data","step":"GET READY - NO DATA","alchemist":"No candles","entry_type":"--","bias":"NEUTRAL","next_zones":[],"reason_parts":[],"reason_short":"No data","counter":{"signal":"WAIT","reason":"No data"}}
 htf_dir,htf_txt=detect_htf_bias(htf_candles) if htf_candles else (0,"H1: No data")
 bos_dir,bos_level,bos_txt=detect_bos(entry_candles,tf_label)
 h1_bos_dir,_,h1_bos_txt=detect_bos(htf_candles,"H1") if htf_candles else (0,None,"No H1 BOS")
 candle_dir,candle_txt=detect_candle_trigger(entry_candles)
 sbr=detect_sbr_rbs_with_tf(entry_candles,tf_label); sbr_txt=sbr["txt"] if sbr else f"No {tf_label} SBR/RBS"
 ocl=detect_ocl_with_tf(entry_candles,tf_label); ocl_txt=ocl["txt"] if ocl else f"No {tf_label} OCL"
 ocl_near=False
 if ocl and abs(price-ocl["price"])/max(ocl["price"],1)<0.002: ocl_near=True
 third_tap_ok,third_tap_txt=detect_third_tap(entry_candles,bos_dir) if bos_dir!=0 else (False,"No Trendline")
 strong_ob_ok,strong_ob_txt=detect_strong_ob(entry_candles,bos_dir) if bos_dir!=0 else (False,"No Strong OB")
 direction=0
 if bos_dir!=0 and candle_dir==bos_dir: direction=bos_dir
 elif bos_dir!=0 and candle_dir==0: direction=bos_dir
 zone,zone_txt=pick_zone(entry_candles,direction,tf_label) if direction!=0 else (None,"No Zone")
 refined_txt="No Refinement - No direction"
 refined_zone=None
 if direction!=0 and mode=="MAJOR":
 refined_zone, refined_txt = refine_recursive_no_master(direction, price, htf_candles, m15_candles, entry_candles, m1_candles)
 if refined_zone:
 zone=refined_zone; zone_txt=refined_txt
 entry_val=zone["mid"] if zone else None; entry_type=zone["type"] if zone else "--"
 confluence=0
 if zone: confluence+=1
 if sbr and sbr["dir"]==direction: confluence+=1
 if third_tap_ok: confluence+=1
 if ocl_near: confluence+=1
 if strong_ob_ok: confluence+=1
 if htf_dir==direction: confluence+=1
 if candle_dir==direction: confluence+=1
 bias="BULLISH" if direction==1 else ("BEARISH" if direction==-1 else "NEUTRAL")
 if htf_dir==1 and direction==0: bias="BULLISH"
 if htf_dir==-1 and direction==0: bias="BEARISH"
 reason_short = " + ".join([p.split(" - ")[0] if " - " in p else p for p in reason_parts[:4]]) if reason_parts else "No Zone"
 alchemist_txt=f"ALCHEMIST {label} | {htf_txt} | {h1_bos_txt} | {bos_txt} | {zone_txt} | {refined_txt} | {candle_txt} | {sbr_txt} | {third_tap_txt} | {ocl_txt} | {strong_ob_txt} | Conf {confluence}/7 | REASON: {reason_short}"
 counter=build_counter_signal(pair, price, entry_candles, htf_candles, htf_dir, next_zones, candle_dir, candle_txt, in_news, news_t)
 def make_trend_waiting(pending_dir):
 zones=[z for z in next_zones if z["dir"]==pending_dir]
 if zones:
 z=zones[0]; entry_p=round(z["price"],2); et=z["type"]; why=z.get("reason","")
 else:
 entry_p=round(price,2); et="Market Price"; why="No unmitigated zone - using price"
 if pending_dir==1:
 sl_p=round(entry_p-sl_buf,2); tp1_p=round(entry_p+tp_min,2); tp2_p=round(entry_p+tp_min*2,2); tp3_p=round(entry_p+tp_min*3,2)
 sig_p="TREND BUY"
 rsn=f"⏳ TREND BUY - WAITING: Price {price:.2f} heading to Buy Entry {entry_p:.2f} ({et}) UNMITIGATED ✅ - {abs(price-entry_p):.2f} away - WHY: {why} | {reason_short} | {bos_txt} | {candle_txt} | {refined_txt} | Wait price to reach Entry, then BOS + Candle will confirm to SNIPER BUY. DO NOT MARKET BUY NOW."
 else:
 sl_p=round(entry_p+sl_buf,2); tp1_p=round(entry_p-tp_min,2); tp2_p=round(entry_p-tp_min*2,2); tp3_p=round(entry_p-tp_min*3,2)
 sig_p="TREND SELL"
 rsn=f"⏳ TREND SELL - WAITING: Price {price:.2f} heading to Sell Entry {entry_p:.2f} ({et}) UNMITIGATED ✅ - {abs(price-entry_p):.2f} away - WHY: {why} | {reason_short} | {bos_txt} | {candle_txt} | {refined_txt} | Wait price to reach Entry, then BOS + Candle will confirm to SNIPER SELL. DO NOT MARKET SELL NOW."
 return {"signal":sig_p,"conf":55,"reason":rsn,"reason_short":reason_short,"reason_parts":reason_parts,"entry":entry_p,"sl":sl_p,"tp1":tp1_p,"tp2":tp2_p,"tp3":tp3_p,"trigger":f"TREND - Price heading to {et} {entry_p:.2f} UNMITIGATED + BOS + {candle_txt}","step":f"⏳ TREND - WAITING - Price heading to {entry_p:.2f} - {et} UNMITIGATED - WHY: {reason_short}","alchemist":alchemist_txt,"entry_type":et,"bias":"BULLISH" if pending_dir==1 else "BEARISH","alchemist_conf":confluence,"bos":bos_txt,"candle":candle_txt,"htf":htf_txt,"next_zones":next_zones,"counter":counter,"refined":refined_txt}
 missing=[]
 if direction==0: missing.append(f"No BOS yet - Waiting BOS on {label}")
 if zone is None and direction!=0: missing.append("No Unmitigated Zone yet - All levels MITIGATED on H1/M15/M5/M1")
 if entry_val is not None and abs(price-entry_val)>sl_buf*0.6: missing.append(f"Price {price:.2f} far from {entry_type} {entry_val:.2f} - Wait pullback")
 if direction!=0 and not missing and zone is not None:
 signal="SNIPER BUY" if direction==1 else "SNIPER SELL"
 trigger=f"TREND {label} BOS + {entry_type} + {candle_txt}" + (" + 3rd Tap ✅" if third_tap_ok else "") + (" + Strong OB ✅" if strong_ob_ok else "") + (f" + OCL ✅" if ocl_near else "") + f" + {refined_txt}"
 entry=round(entry_val,2)
 if direction==1:
 sl=round(entry-sl_buf,2); tp1=round(entry+tp_min,2); tp2=round(entry+tp_min*2,2); tp3=round(entry+tp_min*3,2)
 reason=f"TREND {label} BUY: {h1_bos_txt} | {bos_txt} | WHY: {reason_short} | Zone: {zone_txt} | REFINED: {refined_txt} | {candle_txt} | {htf_txt} | Conf {confluence}/7 | {sess_name}"
 else:
 sl=round(entry+sl_buf,2); tp1=round(entry-tp_min,2); tp2=round(entry-tp_min*2,2); tp3=round(entry-tp_min*3,2)
 reason=f"TREND {label} SELL: {h1_bos_txt} | {bos_txt} | WHY: {reason_short} | Zone: {zone_txt} | REFINED: {refined_txt} | {candle_txt} | {htf_txt} | Conf {confluence}/7 | {sess_name}"
 conf=85
 if confluence>=5: conf=96
 elif confluence>=4: conf=92
 elif confluence>=3: conf=88
 if third_tap_ok: conf=min(98,conf+3)
 if strong_ob_ok: conf=min(98,conf+3)
 if candle_dir==direction: conf=min(98,conf+2)
 if in_news: conf=min(99,conf+10); trigger += f" | 📰 NEWS POWER +10%"; reason += f" | 📰 NEWS POWER +10% - {news_t}"
 step=f"ENTER TREND NOW - {entry_type} - REFINED: {refined_txt} - WHY: {reason_short} - Conf {confluence}/7"
 return {"signal":signal,"conf":conf,"reason":reason,"reason_short":reason_short,"reason_parts":reason_parts,"entry":entry,"sl":sl,"tp1":tp1,"tp2":tp2,"tp3":tp3,"trigger":trigger,"step":step,"alchemist":alchemist_txt,"entry_type":entry_type,"bias":bias,"alchemist_conf":confluence,"bos":bos_txt,"candle":candle_txt,"htf":htf_txt,"next_zones":next_zones,"counter":counter,"refined":refined_txt}
 else:
 pending_dir = htf_dir if htf_dir!=0 else 1
 return make_trend_waiting(pending_dir)
def backtest_best(pair="XAUUSD", lookback=100):
 cfg=CONFIG.get(pair,CONFIG["XAUUSD"])
 candles=fetch_candles(pair,"5m",5)
 if len(candles)<60: return {"pair":pair,"total_trades":0,"wins":0,"losses":0,"win_rate":0,"note":"Not enough candles"}
 trades=[]
 for i in range(60,min(len(candles),60+lookback)):
 window=candles[:i+1]
 bos_dir,_,_=detect_bos(window,"M5")
 if bos_dir==0: continue
 candle_dir,_=detect_candle_trigger(window)
 if candle_dir!=0 and candle_dir!=bos_dir: continue
 zone,_=pick_zone(window,bos_dir,"M5")
 if not zone or zone["dir"]!=bos_dir: continue
 if i+1>=len(candles): break
 entry_price=candles[i+1]["open"]
 if abs(entry_price-zone["mid"])>cfg["sl_major"]*2: continue
 if bos_dir==1: sl=entry_price-cfg["sl_major"]; tp=entry_price+cfg["tp_major"]
 else: sl=entry_price+cfg["sl_major"]; tp=entry_price-cfg["tp_major"]
 result="BE"
 for j in range(i+1,min(len(candles),i+7)):
 c=candles[j]
 if bos_dir==1:
 if c["low"]<=sl: result="LOSS"; break
 if c["high"]>=tp: result="WIN"; break
 else:
 if c["high"]>=sl: result="LOSS"; break
 if c["low"]<=tp: result="WIN"; break
 trades.append({"entry":round(entry_price,2),"dir":"BUY" if bos_dir==1 else "SELL","result":result,"time":str(candles[i]["time"]),"zone":zone["type"]})
 wins=sum(1 for t in trades if t["result"]=="WIN"); losses=sum(1 for t in trades if t["result"]=="LOSS"); total=len(trades)
 return {"pair":pair,"total_trades":total,"wins":wins,"losses":losses,"win_rate":round((wins/total*100) if total else 0,1),"trades":trades[-10:],"note":f"ALCHEMIST V13.17 NO MASTER RECURSIVE - TP {cfg['tp_major']} / SL {cfg['sl_major']}"}
def analyze(pair="XAUUSD"):
 if pair not in PAIRS: pair="XAUUSD"
 bucket=_current_m5_bucket()
 cache_key=f"{pair}_{bucket}"
 price_live, price_source_live = get_spot_price(pair)
 if price_live==0:
 m5_tmp=fetch_candles(pair,"5m",5)
 price_live=m5_tmp[-1]["close"] if m5_tmp else 0
 price_source_live="Fallback Binance Candle"
 now_ts=time.time()
 locked_pre=ACTIVE_SIGNALS.get(pair)
 if locked_pre:
 hit_pre=_check_tp_sl_hit(locked_pre, price_live)
 if hit_pre:
 ACTIVE_SIGNALS.pop(pair, None)
 elif _is_locked_expired(locked_pre, now_ts):
 ACTIVE_SIGNALS.pop(pair, None)
 locked_counter_pre=ACTIVE_COUNTERS.get(pair)
 if locked_counter_pre:
 hit_c_pre=_check_tp_sl_hit(locked_counter_pre, price_live)
 if hit_c_pre:
 ACTIVE_COUNTERS.pop(pair, None)
 elif _is_locked_expired(locked_counter_pre, now_ts):
 ACTIVE_COUNTERS.pop(pair, None)
 if cache_key in CACHED_ANALYSIS:
 cached=dict(CACHED_ANALYSIS[cache_key])
 cached["price"]=round(price_live,2)
 cached["price_source"]=price_source_live
 cached["live_price"]=round(price_live,2)
 cached["signal_frozen_until"]=f"Next signal update at next M5 candle close - {bucket} - Signal will NOT change every minute"
 if cached.get("is_locked"):
 locked_now=ACTIVE_SIGNALS.get(pair)
 if locked_now:
 mins_left=int(LOCK_MINUTES - (now_ts - locked_now.get("locked_at",0))/60)
 cached["lock_info"]=f"🔒 LOCKED - {mins_left} mins left - Entry {locked_now['entry']} will NOT delete"
 return cached
 price=price_live; price_source=price_source_live
 in_sess,sess_name=_in_session()
 in_news,news_t,news_bias=_in_news()
 locked=ACTIVE_SIGNALS.get(pair); locked_counter=ACTIVE_COUNTERS.get(pair)
 if locked:
 hit=_check_tp_sl_hit(locked, price)
 if hit:
 ACTIVE_SIGNALS.pop(pair, None); locked=None
 elif _is_locked_expired(locked, now_ts):
 ACTIVE_SIGNALS.pop(pair, None); locked=None
 if locked_counter:
 hit_c=_check_tp_sl_hit(locked_counter, price)
 if hit_c:
 ACTIVE_COUNTERS.pop(pair, None); locked_counter=None
 elif _is_locked_expired(locked_counter, now_ts):
 ACTIVE_COUNTERS.pop(pair, None); locked_counter=None
 major=build_signal(pair,"MAJOR",price,price_source,in_sess,sess_name,in_news,news_t,news_bias)
 minor=build_signal(pair,"MINOR",price,price_source,in_sess,sess_name,in_news,news_t,news_bias)
 if "SNIPER" in major["signal"]: fresh_main=major; fresh_main_type="MAJOR"
 elif "SNIPER" in minor["signal"]: fresh_main=minor; fresh_main_type="MINOR SCALP"
 else: fresh_main=major; fresh_main_type="MAJOR TREND WAITING"
 next_zones = major.get("next_zones", []) or minor.get("next_zones", [])
 fresh_counter = major.get("counter", {})
 if "COUNTER" not in fresh_counter.get("signal","") and "PULLBACK" not in fresh_counter.get("signal","") and ("COUNTER" in minor.get("counter",{}).get("signal","") or "PULLBACK" in minor.get("counter",{}).get("signal","")):
 fresh_counter = minor.get("counter", {})
 main=fresh_main; main_type=fresh_main_type
 is_locked=False; lock_info=""
 if locked:
 main={"signal": locked["signal"], "conf": locked["conf"], "reason": locked["reason"] + f" | 🔒 LOCKED {LOCK_MINUTES} mins - Entry will NOT disappear - Price now {price:.2f}", "trigger": locked["trigger"] + " | 🔒 LOCKED", "step": locked["step"] + " | 🔒 LOCKED", "alchemist": locked["alchemist"], "entry": locked["entry"], "sl": locked["sl"], "tp1": locked["tp1"], "tp2": locked["tp2"], "tp3": locked["tp3"], "entry_type": locked["entry_type"], "bias": locked["bias"], "alchemist_conf": locked.get("alchemist_conf",0), "reason_short": locked.get("reason_short",""), "reason_parts": locked.get("reason_parts",[])}
 main_type=locked.get("mode","MAJOR"); is_locked=True
 mins_left=int(LOCK_MINUTES - (now_ts - locked.get("locked_at",0))/60)
 lock_info=f"🔒 LOCKED - {mins_left} mins left - Entry {locked['entry']} will NOT delete"
 else:
 if "SNIPER" in fresh_main["signal"] and fresh_main.get("entry") is not None:
 ACTIVE_SIGNALS={"signal": fresh_main["signal"], "conf": fresh_main["conf"], "reason": fresh_main["reason"], "trigger": fresh_main["trigger"], "step": fresh_main["step"], "alchemist": fresh_main["alchemist"], "entry": fresh_main["entry"], "sl": fresh_main["sl"], "tp1": fresh_main["tp1"], "tp2": fresh_main["tp2"], "tp3": fresh_main["tp3"], "entry_type": fresh_main["entry_type"], "bias": fresh_main["bias"], "alchemist_conf": fresh_main.get("alchemist_conf",0), "reason_short": fresh_main.get("reason_short",""), "reason_parts": fresh_main.get("reason_parts",[]), "mode": fresh_main_type, "locked_at": now_ts}
 is_locked=True; lock_info=f"🔒 JUST LOCKED NOW - Entry {fresh_main['entry']} locked for {LOCK_MINUTES} mins"
 counter=fresh_counter; is_counter_locked=False
 if locked_counter:
 counter={**locked_counter, "reason": locked_counter.get("reason","") + f" | 🔒 COUNTER LOCKED - Price now {price:.2f}", "step": locked_counter.get("step","") + " | 🔒 LOCKED"}
 is_counter_locked=True
 else:
 if ("COUNTER" in fresh_counter.get("signal","") or "PULLBACK" in fresh_counter.get("signal","")) and fresh_counter.get("entry") is not None:
 ACTIVE_COUNTERS={**fresh_counter, "locked_at": now_ts}; is_counter_locked=True
 active_mode_label="MAJOR"
 if "SNIPER" in main["signal"]:
 active_mode_label="MAJOR - SNIPER ACTIVE"
 counter={"signal":"HIDDEN - MAJOR ACTIVE","conf":0,"reason":"Major SNIPER is active. Do NOT take Counter now. Wait for Major TP/SL or 60 mins.","entry":None,"sl":None,"tp1":None,"tp2":None,"tp3":None,"trigger":"MAJOR ACTIVE - NO COUNTER","step":"HIDDEN - MAJOR ACTIVE - NO COUNTER TRADE","entry_type":"--","bias":main["bias"],"is_counter":False}
 is_counter_locked=False
 elif "COUNTER" in counter.get("signal",""):
 active_mode_label="COUNTER - COUNTER ACTIVE"
 main={"signal": main["signal"], "conf": main["conf"], "reason": main["reason"] + " | ⏸️ COUNTER ACTIVE - Major is paused, take Counter only.", "trigger": main["trigger"], "step": "⏸️ COUNTER ACTIVE - Take Counter only, Major paused", "alchemist": main["alchemist"], "entry": main["entry"], "sl": main["sl"], "tp1": main["tp1"], "tp2": main["tp2"], "tp3": main["tp3"], "entry_type": main["entry_type"], "bias": main["bias"], "alchemist_conf": main.get("alchemist_conf",0), "reason_short": main.get("reason_short",""), "reason_parts": main.get("reason_parts",[])}
 else:
 active_mode_label="MAJOR - TREND WAITING"
 result = {
 "pair":pair,"price":round(price,2),"price_source":price_source,"bias":main["bias"],"signal":main["signal"],
 "type":f"ALCHEMIST V13.17 {main_type}" if "SNIPER" in main["signal"] or "TREND" in main["signal"] else "WAIT",
 "trigger":main["trigger"],"reason":main["reason"],"reason_short":main.get("reason_short",""),"reason_parts":main.get("reason_parts",[]),
 "conf":main["conf"],"step":main["step"] + (f" | {lock_info}" if lock_info else ""),"alchemist":main["alchemist"],"news":news_t if in_news else "No News",
 "news_active":in_news,"min_entry":main["entry"],"max_entry":main["entry"],"entry_level":main["entry"],
 "sl":main["sl"],"tp1":main["tp1"],"tp2":main["tp2"],"tp3":main["tp3"],
 "m30_signal":main["signal"],"m30_entry":main["entry"],"m30_sl":main["sl"],"m30_tp1":main["tp1"],"m30_tp2":main["tp2"],"m30_tp3":main["tp3"],
 "entry_type":major["entry_type"],"next_zones": next_zones,
 "next_buy": next((z for z in next_zones if z["dir"]==1), None),
 "next_sell": next((z for z in next_zones if z["dir"]==-1), None),
 "counter": counter, "counter_signal": counter.get("signal","WAIT"), "counter_entry": counter.get("entry"), "counter_sl": counter.get("sl"), "counter_tp1": counter.get("tp1"), "counter_tp2": counter.get("tp2"), "counter_reason": counter.get("reason",""), "counter_trigger": counter.get("trigger",""), "counter_step": counter.get("step",""),
 "is_locked": is_locked, "lock_info": lock_info, "is_counter_locked": is_counter_locked,
 "active_mode": active_mode_label, "one_signal_mode": True, "signal_frozen_until": f"Next signal update at next M5 candle close - {bucket}",
 "refined": main.get("refined","") if isinstance(main, dict) else "",
 "major":{"signal":major["signal"],"entry":major["entry"],"sl":major["sl"],"tp1":major["tp1"],"tp2":major["tp2"],"tp3":major["tp3"],"conf":major["conf"],"trigger":major["trigger"],"reason":major["reason"],"reason_short":major.get("reason_short",""),"step":major["step"],"entry_type":major["entry_type"],"alchemist":major["alchemist"],"next_zones":major.get("next_zones",[]),"counter":major.get("counter",{}),"refined":major.get("refined","")},
 "minor":{"signal":minor["signal"],"entry":minor["entry"],"sl":minor["sl"],"tp1":minor["tp1"],"tp2":minor["tp2"],"tp3":minor["tp3"],"conf":minor["conf"],"trigger":minor["trigger"],"reason":minor["reason"],"reason_short":minor.get("reason_short",""),"step":minor["step"],"entry_type":minor["entry_type"],"alchemist":minor["alchemist"],"next_zones":minor.get("next_zones",[]),"counter":minor.get("counter",{}),"refined":minor.get("refined","")},
 "active_mode":main_type,"alchemist_conf":main.get("alchemist_conf",0),
 }
 CACHED_ANALYSIS[cache_key]=result
 return result
```
