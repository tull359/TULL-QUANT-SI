# main.py - Tull SI V15.1 - MAJOR + PULLBACK + NOSTALGIA - NO SCALP
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, FileResponse
import os
app = FastAPI(title="Tull SI")
try:
    import brain; BRAIN_OK = True; BRAIN_ERROR = ""
except Exception as e:
    brain = None; BRAIN_OK = False; BRAIN_ERROR = str(e)
try:
    from trigger_tables import PAIRS
except:
    PAIRS = ["XAUUSD", "BTCUSD"]
LOGO_FILE = "static/856c0fad-11e6-dd5c-c99b-034800609391.webp"
@app.get("/logo.png")
def logo():
    return FileResponse(LOGO_FILE, media_type="image/webp") if os.path.exists(LOGO_FILE) else {"error":"Logo not found"}
@app.get("/api/health")
def health():
    return {"status":"ok","app":"Tull SI V15.1 Major+Pullback+Nostalgia","brain_ok":BRAIN_OK,"brain_error":BRAIN_ERROR,"logo_exists":os.path.exists(LOGO_FILE)}
@app.get("/api/price")
def api_price(pair: str = "XAUUSD"):
    p = pair.upper() if pair.upper() in PAIRS else "XAUUSD"
    if not BRAIN_OK: return {"pair":p,"price":0,"price_source":BRAIN_ERROR}
    try:
        price, src = brain.get_spot_price(p); return {"pair":p,"price":round(price,2),"price_source":src}
    except Exception as e: return {"pair":p,"price":0,"price_source":str(e)}
@app.get("/api/analyze")
def api_analyze(pair: str = "XAUUSD"):
    p = pair.upper() if pair.upper() in PAIRS else "XAUUSD"
    empty = {"signal":"WAIT","reason":BRAIN_ERROR}
    if not BRAIN_OK:
        return {"pair":p,"price":0,"signal":"WAIT","reason":BRAIN_ERROR,"conf":0,"bias":"NEUTRAL","next_zones":[],"reason_short":"Brain error","reason_parts":[BRAIN_ERROR],"alchemist":BRAIN_ERROR,"active_mode":"ERROR","alchemist_conf":0,"news":"No News","counter":empty,"nostalgia":{"signal":"WAIT - NOSTALGIA","reason":BRAIN_ERROR}}
    try:
        d = brain.analyze(p)
        if not d.get("nostalgia"):
            d["nostalgia"] = {"signal":"WAIT - NOSTALGIA","reason":"Update brain.py to V15.1","entry":"--","sl":"--","tp1":"--","tp2":"--","conf":0,"step":"CHILL","fresh":"WAITING FRESH"}
        return d
    except Exception as e:
        return {"pair":p,"price":0,"signal":"WAIT","reason":str(e),"conf":0,"bias":"NEUTRAL","next_zones":[],"reason_short":"Error","reason_parts":[str(e)],"alchemist":str(e),"active_mode":"ERROR","alchemist_conf":0,"news":"No News","counter":{"signal":"WAIT","reason":str(e)},"nostalgia":{"signal":"WAIT - NOSTALGIA","reason":str(e)}}
@app.get("/api/all")
def api_all():
    return {p:(brain.analyze(p) if BRAIN_OK else {"pair":p,"signal":"WAIT","reason":BRAIN_ERROR}) for p in PAIRS}
@app.get("/api/backtest")
def api_backtest(pair: str = "XAUUSD"):
    p = pair.upper() if pair.upper() in PAIRS else "XAUUSD"
    if not BRAIN_OK: return {"pair":p,"total_trades":0,"wins":0,"losses":0,"win_rate":0,"note":BRAIN_ERROR}
    try: return brain.backtest_best(p, lookback=100)
    except Exception as e: return {"pair":p,"total_trades":0,"wins":0,"losses":0,"win_rate":0,"note":str(e)}
@app.get("/api/news")
def api_news():
    return {"news":[{"time":"2026-12-10 13:30 UTC (16:30 Kampala)","event":"CPI Inflation","impact":"HIGH","pairs":"XAUUSD, BTCUSD","signal":"30 mins before = careful"},
                    {"time":"2026-12-17 19:00 UTC (22:00 Kampala)","event":"FOMC / Fed Rate","impact":"HIGH","pairs":"XAUUSD, BTCUSD","signal":"30 mins before = careful"}],
            "rule":"V15.1: MAJOR = Trend. PULLBACK = Counter small. NOSTALGIA = H4 trend + EMA20 pullback + RSI. NO SCALP."}
@app.get("/api/ask")
def api_ask(q: str = Query("")):
    if not BRAIN_OK: return {"answer":BRAIN_ERROR}
    d = brain.analyze("XAUUSD"); n = d.get("nostalgia",{}); c = d.get("counter",{})
    ql = q.lower()
    if "nostalgia" in ql: return {"answer":f"NOSTALGIA: {n.get('signal')} Entry {n.get('entry')} SL {n.get('sl')} TP {n.get('tp1')} - {n.get('reason')}"}
    if "counter" in ql or "pullback" in ql: return {"answer":f"PULLBACK: {c.get('signal')} Entry {c.get('entry')} SL {c.get('sl')} TP {c.get('tp1')} - {c.get('reason')}"}
    return {"answer":f"GOLD {d.get('price')} - MAJOR {d.get('signal')} - PULLBACK {c.get('signal')} - NOSTALGIA {n.get('signal')}"}
@app.get("/", response_class=HTMLResponse)
def home():
    return """
<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Tull SI V15.1 MAJOR + PULLBACK + NOSTALGIA</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:system-ui;background:#0b0e14;color:#e8ecf1}
.top{padding:12px 16px;display:flex;justify-content:space-between;align-items:center;background:#11151f;border-bottom:1px solid #222a3a;position:sticky;top:0;z-index:10}
.top-left{display:flex;align-items:center;gap:10px}.logo-img{width:46px;height:46px;border-radius:50%;object-fit:cover;border:2px solid #f5c518}
.top b{font-size:18px}.top b span{color:#f5c518}.sub{font-size:11px;color:#9aa7bd}.pill{font-size:12px;background:#1a2233;border:1px solid #2a3550;padding:6px 10px;border-radius:999px}
.wrap{max-width:700px;margin:0 auto;padding:14px;padding-bottom:110px}.tabs{display:flex;gap:8px;margin:8px 0 14px}
.tab{flex:1;text-align:center;padding:12px;border-radius:12px;background:#161c2a;border:1px solid #2a3550;cursor:pointer;font-weight:700}
.tab.active{background:#f5c518;color:#111}.page{display:none}.page.active{display:block}
.card{background:#131824;border:1px solid #222a3a;border-radius:16px;padding:16px;margin-bottom:14px}
.big{font-size:38px;font-weight:900}.mut{color:#9aa7bd;font-size:13px;line-height:1.5}
.sig{padding:14px;border-radius:12px;font-weight:900;text-align:center;margin:10px 0;font-size:22px;background:#1a1a1a;color:#f5c518;border:1px solid #4a3d10}
.buy{background:#0f2a1a;color:#2fe07a;border-color:#1f5a38}.sell{background:#2a1212;color:#ff6b6b;border-color:#5a2222}
.box{background:#161c2a;border:2px solid #2a3550;border-radius:20px;overflow:hidden;margin-bottom:14px}
.head{padding:16px;display:flex;justify-content:space-between;gap:12px}.row{display:flex;justify-content:space-between;padding:14px 16px;border-bottom:1px solid #222a3a;font-size:17px}
.row span{color:#9aa7bd}.btn{width:100%;padding:13px;border:0;border-radius:12px;background:#f5c518;font-weight:900;font-size:16px;color:#111}
.btn2{padding:10px 14px;border-radius:10px;background:#1a2233;color:#fff;border:1px solid #2a3550;font-weight:700}
input{width:100%;padding:12px;border-radius:12px;border:1px solid #2a3550;background:#0f1420;color:#fff}
.bottomnav{position:fixed;left:0;right:0;bottom:0;background:#0b0e14;border-top:1px solid #1f2937;display:flex;padding:10px}
.bnav{flex:1;background:transparent;border:0;color:#8696a0;font-size:14px;font-weight:700;cursor:pointer}.bnav.active{color:#fff}
.zone{padding:12px;border:1px solid #2a3550;border-radius:12px;margin-top:8px;background:#0f1420}
</style></head><body>
<div class="top"><div class="top-left"><img src="/logo.png" class="logo-img" onerror="this.style.display='none'">
<div><b>Tull SI <span>V15.1</span></b><div class="sub">Aura trades 🐐 • MAJOR + PULLBACK + NOSTALGIA</div></div></div>
<div class="pill" id="clock">Kampala --:--</div></div>
<div class="wrap">
<div class="tabs"><div class="tab active" id="tabXAU" onclick="setPair('XAUUSD')">🥇 GOLD<br><small>XAUUSD</small></div>
<div class="tab" id="tabBTC" onclick="setPair('BTCUSD')">₿ BTC<br><small>BTCUSD</small></div></div>

<div class="page active" id="page-signal">
<div class="box"><div class="head"><div><div class="mut" id="pairLabel">GOLD • LIVE</div><div class="big" id="price">--</div>
<div class="mut" id="priceSource">Source --</div><div class="mut" id="bias">Bias --</div></div>
<div style="text-align:right"><div class="mut">ACTIVE MODE</div><b id="activeMode">--</b><div class="mut" id="step">--</div></div></div>
<div class="sig" id="sigBox" style="margin:14px 16px 6px">WAIT</div>
<div style="text-align:center;font-size:12px;color:#9aa7bd">1) MAJOR / TREND — With H1 Trend — Full Size</div>
<div class="row"><span>MAJOR SIGNAL</span><b id="rowSignal">WAIT</b></div>
<div class="row"><span>Entry</span><b id="rowEntry">--</b></div><div class="row"><span>SL</span><b id="rowSL">--</b></div>
<div class="row"><span>TP1</span><b id="rowTP1">--</b></div><div class="row"><span>TP2</span><b id="rowTP2">--</b></div></div>

<div class="box" style="border:2px dashed #ea580c"><div class="head"><div><div class="mut">2) COUNTER / PULLBACK — Against H1 — SMALL SIZE</div>
<b id="counterTitle">Waiting...</b><div class="mut" id="counterStep">--</div></div><b id="counterConf">Conf --%</b></div>
<div class="sig" id="counterSigBox" style="margin:14px 16px 6px">WAIT</div>
<div class="row"><span>Entry</span><b id="rowCounterEntry">--</b></div><div class="row"><span>SL</span><b id="rowCounterSL">--</b></div>
<div class="row"><span>TP1</span><b id="rowCounterTP1">--</b></div><div class="row"><span>TP2</span><b id="rowCounterTP2">--</b></div>
<div class="mut" style="padding:14px 16px" id="counterReason"></div></div>

<div class="box" style="border:2px solid #a855f7"><div class="head"><div><div class="mut">3) 🌙 NOSTALGIA — H4 Trend + EMA20 Pullback + RSI</div>
<b id="nostTitle">Waiting...</b><div class="mut" id="nostStep">CHILL</div></div><b id="nostConf">Conf --%</b></div>
<div class="sig" id="nostSigBox" style="margin:14px 16px 6px">WAIT - NOSTALGIA</div>
<div class="row"><span>Entry</span><b id="rowNostEntry">--</b></div><div class="row"><span>SL</span><b id="rowNostSL">--</b></div>
<div class="row"><span>TP1</span><b id="rowNostTP1">--</b></div><div class="row"><span>TP2</span><b id="rowNostTP2">--</b></div>
<div class="mut" style="padding:14px 16px" id="nostReason"></div></div>

<div class="card" style="border:2px solid #2fe07a"><b>🧠 WHY?</b><div id="reasonShort" style="font-weight:900;color:#f5c518;margin-top:8px"></div>
<div class="mut" id="reasonParts"></div></div>
<button class="btn" onclick="refresh()">🔄 REFRESH SIGNAL</button></div>

<div class="page" id="page-zones">
<div class="card"><b>🎯 NEXT ZONES</b><div id="nextZones" class="mut">Loading...</div></div>
<div class="card"><b>📊 REASON</b><div class="mut" id="reason"></div></div>
<div class="card"><b>🧪 NOSTALGIA BACKTEST</b><div class="mut" id="backtest" style="margin:8px 0">Tap run</div>
<button class="btn2" onclick="loadBacktest()">Run Backtest</button></div>
<div class="card"><b>🤖 Ask Tull SI</b><div style="display:flex;gap:8px;margin-top:10px">
<input id="q" placeholder="Ask: NOSTALGIA? PULLBACK?"><button class="btn2" onclick="ask()">Ask</button></div>
<div class="mut" id="askAns" style="margin-top:10px"></div></div></div>

<div class="page" id="page-chart">
<div class="card"><b>📈 Chart <span id="chartPair">OANDA:XAUUSD</span></b>
<div style="height:420px;margin-top:10px"><iframe id="tvChart" src="https://s.tradingview.com/widgetembed/?symbol=OANDA%3AXAUUSD&interval=5&theme=dark&style=1&timezone=Africa%2FNairobi" style="width:100%;height:100%;border:0;border-radius:12px"></iframe></div></div>
<div class="card"><b>📰 News</b><div class="mut" id="news"></div></div></div>
<div class="mut" style="text-align:center">Tull SI V15.1 • Major + Pullback + Nostalgia • No Scalp</div></div>

<div class="bottomnav"><button class="bnav" id="nav-chart" onclick="showPage('chart')">📈 Chart</button>
<button class="bnav active" id="nav-signal" onclick="showPage('signal')">◎ Signal</button>
<button class="bnav" id="nav-zones" onclick="showPage('zones')">🎯 Zone</button></div>
<script>
let pair='XAUUSD';
function showPage(p){['signal','zones','chart'].forEach(x=>{document.getElementById('page-'+x).classList.toggle('active',x===p);document.getElementById('nav-'+x).classList.toggle('active',x===p);});}
function t(id,v){let e=document.getElementById(id);if(e)e.textContent=(v==null?'--':v);}
function setSig(id,s){let e=document.getElementById(id);e.textContent=s||'WAIT';e.className='sig '+((s||'').includes('BUY')?'buy':(s||'').includes('SELL')?'sell':'');e.style.margin='14px 16px 6px';}
function setPair(p){pair=p;document.getElementById('tabXAU').classList.toggle('active',p==='XAUUSD');document.getElementById('tabBTC').classList.toggle('active',p==='BTCUSD');
t('chartPair',p==='XAUUSD'?'OANDA:XAUUSD':'BINANCE:BTCUSD');
document.getElementById('tvChart').src='https://s.tradingview.com/widget
