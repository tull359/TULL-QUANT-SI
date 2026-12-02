# TULL QUANT SI - brain.py - DAILY BIAS + MINOR + TAKEPROFIT ALL PAIRS + 【entity-TRADINGVIEW¦canonical_name=TradingView】
import time as _time
from price_feed import get_price
from trigger_tables import PAIR_INFO
_locked_bias = {}
_tv_brain = None

def get_klines(pair, interval, limit=50):
    try:
        from tvDatafeed import TvDatafeed, Interval
        global _tv_brain
        if _tv_brain is None:
            _tv_brain = TvDatafeed()
        exch, sym = {"XAUUSD":("OANDA","XAUUSD"),"GBPUSD":("OANDA","GBPUSD"),"EURUSD":("OANDA","EURUSD"),"GBPJPY":("OANDA","GBPJPY"),"EURJPY":("OANDA","EURJPY"),"BTCUSD":(" BINANCE","BTCUSDT")}[pair]
        iv = {"1d":Interval.in_daily,"4h":Interval.in_4_hour,"1h":Interval.in_1_hour,"15m":Interval.in_15_minute,"5m":Interval.in_5_minute,"1m":Interval.in_1_minute}.get(interval, Interval.in_1_hour)
        df = _tv_brain.get_hist(symbol=sym, exchange=exch, interval=iv, n_bars=limit)
        if df is not None and len(df) > 0:
            return [{"open":float(r['open']),"high":float(r['high']),"low":float(r['low']),"close":float(r['close']),"volume":float(r['volume'])} for _, r in df.iterrows()]
    except Exception as e:
        print(f"TV klines fail {pair}:", e)
    return []

def get_footprint(pair):
    m5 = get_klines(pair, "5m", 12)
    if len(m5) < 8:
        return []
    foot=[]
    for c in m5[-8:]:
        total=c["volume"] if c["volume"]>0 else 1
        if c["close"]>c["open"]:
            buy=int(total*0.70); sell=int(total*0.30); color="buy"
        elif c["close"]<c["open"]:
            buy=int(total*0.30); sell=int(total*0.70); color="sell"
        else:
            buy=int(total*0.5); sell=int(total*0.5); color="flat"
        foot.append({"price":round(c["close"],2),"buy":buy,"sell":sell,"color":color,"vol":int(total)})
    return foot

def get_order_flow(pair, direction):
    # 1. TAKEPROFIT FIRST - ALL PAIRS - Real walls from Futures
    try:
        from takeprofit_feed import get_tp_order_flow
        price_now = get_price(pair)
        res = get_tp_order_flow(pair, direction, price_now)
        if res is not None:
            tp_ok, tp_reason, walls = res
            total_buy = sum(w.get("buy",0) or 0 for w in walls)
            total_sell = sum(w.get("sell",0) or 0 for w in walls)
            return tp_ok, tp_reason, f"{total_buy-total_sell:.0f}", f"{total_buy:.0f}", f"{total_sell:.0f}"
    except Exception as e:
        print("TP orderflow fail, fallback TV:", e)
    # 2. FALLBACK - 【entity-TradingView¦canonical_name=TradingView】 estimate
    m5 = get_klines(pair, "5m", 20)
    if len(m5) < 10:
        return False, "Waiting Order Flow Data", "0.00", "0.00", "1.00"
    buy_vol=sum(c["volume"] for c in m5 if c["close"]>c["open"])
    sell_vol=sum(c["volume"] for c in m5 if c["close"]<c["open"])
    total=buy_vol+sell_vol
    if total==0:
        return False, "No volume", "0.00", "0.00", "1.00"
    delta=buy_vol-sell_vol
    first_half=sum(c["volume"] if c["close"]>c["open"] else -c["volume"] for c in m5[:10])
    second_half=sum(c["volume"] if c["close"]>c["open"] else -c["volume"] for c in m5[10:])
    cvd=second_half-first_half
    imb=round(buy_vol/total,2) if direction=="BUY" else round(sell_vol/total,2)
    if direction=="BUY":
        if delta>0 and cvd>0 and imb>0.55:
            return True, f"Order Flow CONFIRMED ✅ Delta {delta:.2f} >0, CVD up, Bids {imb:.2f}", f"{delta:.2f}", f"{cvd:.2f}", f"{imb:.2f}"
        return False, f"Order Flow NO ❌ Delta {delta:.2f}, CVD {cvd:.2f}, Bids {imb:.2f} - Need Delta>0 + CVD up + Bids>0.55", f"{delta:.2f}", f"{cvd:.2f}", f"{imb:.2f}"
    else:
        if delta<0 and cvd<0 and imb>0.55:
            return True, f"Order Flow CONFIRMED ✅ Delta {delta:.2f} <0, CVD down, Asks {imb:.2f}", f"{delta:.2f}", f"{cvd:.2f}", f"{imb:.2f}"
        return False, f"Order Flow NO ❌ Delta {delta:.2f}, CVD {cvd:.2f}, Asks {imb:.2f} - Need Delta<0 + CVD down + Asks>0.55", f"{delta:.2f}", f"{cvd:.2f}", f"{imb:.2f}"

def get_locked_bias(pair, price):
    d1=get_klines(pair,"1d",20); h4=get_klines(pair,"4h",30)
    if len(d1)<10 or len(h4)<20:
        return "WAIT","Waiting Daily / H4 Data",None
    h4_high=max(c["high"] for c in h4[-15:-5]); h4_low=min(c["low"] for c in h4[-15:-5])
    curr_h4=h4[-1]["close"]; prev_h4=h4[-2]["close"]
    new_choch="BUY" if curr_h4>h4_high and prev_h4<=h4_high else "SELL" if curr_h4<h4_low and prev_h4>=h4_low else None
    old=_locked_bias.get(pair)
    if old and _time.time()-old["time"]<86400:
        return old["bias"],f"BIAS LOCKED {old['bias']} - DIRECTION OF THE DAY",old["level"]
    if old:
        _locked_bias.pop(pair,None)
    if new_choch:
        _locked_bias[pair]={"bias":new_choch,"level":curr_h4,"time":_time.time()}
        return new_choch,f"DAILY BIAS {new_choch} FOUND - Daily Sweep + H4 CHoCH",curr_h4
    return "WAIT",f"No Daily Bias Yet - Price {curr_h4:.2f} inside H4 {h4_low:.2f}-{h4_high:.2f}",None

def is_at_retest_level(pair, price, bias, level):
    if level is None:
        return False,"No CHoCH level"
    pip=PAIR_INFO.get(pair,{"pip":0.1})["pip"]
    dist=abs(price-level)/pip if pip else 999
    if dist<=15:
        return True,f"Price at Retest {level:.2f}"
    return False,f"Price {price:.2f} not at Retest {level:.2f} - {dist:.1f} pips away"

def check_ocl_and_hidden_zone(pair, direction):
    m5=get_klines(pair,"5m",20)
    if len(m5)<5:
        return False,"Waiting M5 OCL"
    last=m5[-1]; prev=m5[-2]
    if direction=="BUY" and last["close"]>last["open"] and last["close"]>prev["close"]:
        return True,"MSNR - Open/Close Slip + Hidden Zone + Pullback"
    if direction=="SELL" and last["close"]<last["open"] and last["close"]<prev["close"]:
        return True,"MSNR - Open/Close Slip + Hidden Zone + Pullback"
    return False,f"Waiting OCL - M5 close {last['close']:.2f} not confirming {direction}"

def get_levels(pair, price, bias):
    info=PAIR_INFO.get(pair,{"decimals":2,"pip":0.1,"sl_pips":120,"tp1_pips":300,"tp2_pips":450})
    pip=info["pip"]; dec=info["decimals"]
    if bias=="BUY":
        return {"min_entry":round(price-3*pip,dec),"max_entry":round(price+3*pip,dec),"sl":round(price-info["sl_pips"]*pip,dec),"tp1":round(price+info["tp1_pips"]*pip,dec),"tp2":round(price+info["tp2_pips"]*pip,dec)}
    return {"min_entry":round(price-3*pip,dec),"max_entry":round(price+3*pip,dec),"sl":round(price+info["sl_pips"]*pip,dec),"tp1":round(price-info["tp1_pips"]*pip,dec),"tp2":round(price-info["tp2_pips"]*pip,dec)}

def analyze(pair):
    price=get_price(pair)
    bias,bias_reason,level=get_locked_bias(pair, price)
    foot=get_footprint(pair)
    if bias=="WAIT":
        return {"pair":pair,"price":price,"bias":"WAIT - No CHoCH/BOS","bias_display":"Waiting","signal":"WAIT","signal_display":"WAIT","type":"WAIT FOR DAILY BIAS","trigger":"--","trigger_display":"--","reason":bias_reason,"conf":0,"step":"WAIT FOR DAILY BIAS","ict":bias_reason,"msnr":"Waiting Bias","msnr_display":"Waiting Bias","orderflow":"Not checked","orderflow_status":"WAIT","delta":"0.00","cvd":"0.00","imb":"1.00","footprint":foot,"min_entry":None,"max_entry":None,"sl":None,"tp1":None,"tp2":None}
    h4=get_klines(pair,"4h",30)
    minor_dir="SELL" if bias=="BUY" else "BUY"
    minor_found=False; minor_reason=""
    if len(h4)>=20:
        h4_high=max(c["high"] for c in h4[-10:]); h4_low=min(c["low"] for c in h4[-10:]); rng=h4_high-h4_low
        if bias=="BUY" and price>=h4_high-rng*0.15:
            minor_found=True; minor_reason=f"Price {price:.2f} AT H4 Order Block / Supply {h4_high:.2f} - MINOR SELL valid"
        elif bias=="SELL" and price<=h4_low+rng*0.15:
            minor_found=True; minor_reason=f"Price {price:.2f} AT H4 Order Block / Demand {h4_low:.2f} - MINOR BUY valid"
    if minor_found:
        ocl_ok,ocl_reason=check_ocl_and_hidden_zone(pair, minor_dir)
        if ocl_ok:
            of_ok,of_reason,d_s,c_s,i_s=get_order_flow(pair, minor_dir)
            if of_ok:
                lv=get_levels(pair, price, minor_dir)
                return {"pair":pair,"price":price,"bias":bias,"bias_display":"Bullish" if bias=="BUY" else "Bearish","signal":"ENTER NOW","signal_display":minor_dir,"type":"MINOR ENTRY","trigger":"HIDDEN ZONE","trigger_display":"HIDDEN ZONE","reason":f"MINOR {minor_dir} - {minor_reason} | {ocl_reason}","conf":72,"step":"ENTER NOW - MINOR - SMALL TP - CONFIRMED","ict":"Sweep done. Price at H4 OB - Minor Entry","msnr":"MSNR FOUND","msnr_display":"MSNR FOUND","orderflow":"Confirmed Minor","orderflow_status":"CONFIRMED ✅","delta":d_s,"cvd":c_s,"imb":i_s,"footprint":foot,"min_entry":lv["min_entry"],"max_entry":lv["max_entry"],"sl":lv["sl"],"tp1":lv["tp1"],"tp2":lv["tp2"]}
            return {"pair":pair,"price":price,"bias":bias,"bias_display":"Bullish" if bias=="BUY" else "Bearish","signal":"WAIT","signal_display":"WAIT","type":"MINOR - WAIT ORDER FLOW","trigger":"--","trigger_display":"--","reason":of_reason,"conf":0,"step":"WAIT ORDER FLOW","ict":minor_reason,"msnr":ocl_reason,"msnr_display":ocl_reason,"orderflow":of_reason,"orderflow_status":"WAIT ❌","delta":d_s,"cvd":c_s,"imb":i_s,"footprint":foot,"min_entry":None,"max_entry":None,"sl":None,"tp1":None,"tp2":None}
    at_level,retest_reason=is_at_retest_level(pair, price, bias, level)
    if not at_level:
        return {"pair":pair,"price":price,"bias":bias,"bias_display":"Bullish" if bias=="BUY" else "Bearish","signal":"WAIT","signal_display":"WAIT","type":f"MAIN {bias} + MINOR {minor_dir} - WAIT","trigger":"--","trigger_display":"--","reason":f"{retest_reason} | Minor: Wait for price to reach H4 OB for MINOR {minor_dir}","conf":0,"step":"WAIT FOR RETEST / OB","ict":bias_reason,"msnr":"Waiting Retest / OB","msnr_display":"Waiting Retest / OB","orderflow":"Not checked","orderflow_status":"WAIT","delta":"0.00","cvd":"0.00","imb":"1.00","footprint":foot,"min_entry":None,"max_entry":None,"sl":None,"tp1":None,"tp2":None}
    ocl_ok,ocl_reason=check_ocl_and_hidden_zone(pair, bias)
    if not ocl_ok:
        return {"pair":pair,"price":price,"bias":bias,"bias_display":"Bullish" if bias=="BUY" else "Bearish","signal":"WAIT","signal_display":"WAIT","type":"AT LEVEL - WAIT FOR OCL","trigger":"--","trigger_display":"--","reason":ocl_reason,"conf":0,"step":"AT LEVEL - WAIT FOR OCL","ict":bias_reason,"msnr":ocl_reason,"msnr_display":ocl_reason,"orderflow":"Waiting OCL","orderflow_status":"WAIT","delta":"0.00","cvd":"0.00","imb":"1.00","footprint":foot,"min_entry":None,"max_entry":None,"sl":None,"tp1":None,"tp2":None}
    of_ok,of_reason,d_s,c_s,i_s=get_order_flow(pair, bias)
    if not of_ok:
        return {"pair":pair,"price":price,"bias":bias,"bias_display":"Bullish" if bias=="BUY" else "Bearish","signal":"WAIT","signal_display":"WAIT","type":"ICT OK - WAIT ORDER FLOW","trigger":"--","trigger_display":"--","reason":of_reason,"conf":0,"step":"WAIT ORDER FLOW - ICT found but Order Flow NO","ict":bias_reason,"msnr":ocl_reason,"msnr_display":ocl_reason,"orderflow":of_reason,"orderflow_status":"WAIT ❌","delta":d_s,"cvd":c_s,"imb":i_s,"footprint":foot,"min_entry":None,"max_entry":None,"sl":None,"tp1":None,"tp2":None}
    lv=get_levels(pair, price, bias)
    return {"pair":pair,"price":price,"bias":bias,"bias_display":"Bullish" if bias=="BUY" else "Bearish","signal":"ENTER NOW","signal_display":bias,"type":"MAIN ENTRY","trigger":"HIDDEN ZONE","trigger_display":"HIDDEN ZONE","reason":f"MAIN {bias} - {bias_reason} | {retest_reason} | {ocl_reason} | {of_reason}","conf":92,"step":"ENTER NOW - CONFIRMED","ict":"Sweep done. Waiting M30 CHoCH","msnr":"MSNR FOUND","msnr_display":"MSNR FOUND","orderflow":"Confirmed","orderflow_status":"CONFIRMED ✅","delta":d_s,"cvd":c_s,"imb":i_s,"footprint":foot,"min_entry":lv["min_entry"],"max_entry":lv["max_entry"],"sl":lv["sl"],"tp1":lv["tp1"],"tp2":lv["tp2"]}

def analyze_all():
    out={}
    for p in ["XAUUSD","GBPUSD","EURUSD","GBPJPY","EURJPY","BTCUSD"]:
        try:
            out[p]=analyze(p)
        except Exception as e:
            out[p]={"pair":p,"price":0,"bias":"WAIT","bias_display":"Waiting","signal":"WAIT","signal_display":"WAIT","type":"ERROR","trigger":"--","trigger_display":"--","reason":str(e),"conf":0,"step":"ERROR","ict":"","msnr":"","msnr_display":"","orderflow":"","orderflow_status":"WAIT","delta":"0.00","cvd":"0.00","imb":"1.00","footprint":[],"min_entry":None,"max_entry":None,"sl":None,"tp1":None,"tp2":None}
    return out
