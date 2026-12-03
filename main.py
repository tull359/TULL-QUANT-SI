# Tull SI - main.py V12.1 - BEST + 【entity-TRADINGVIEW¦canonical_name=TradingView】 PRICE - GOLD + BTC ONLY
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import os, time, requests
from datetime import datetime, timezone
from brain import analyze, fetch_candles, tv_price
from trigger_tables import PAIRS

app = FastAPI()
if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

_cache = {}
CACHE_SECONDS = 30
STATS = {"analyses_today": 0, "signals_generated": 0, "charts_analyzed": 0, "last_reset_day": datetime.now().day}

NEWS_EVENTS = [
    {"title": "US Non-Farm Employment Change", "type": "NFP", "impact": "High", "date": "2026-12-04T13:30:00Z", "consensus": "92K", "previous": "165K", "affects": "XAUUSD / USD"},
    {"title": "US Unemployment Rate", "type": "NFP", "impact": "High", "date": "2026-12-04T13:30:00Z", "consensus": "4.1%", "previous": "4.1%", "affects": "XAUUSD / USD"},
    {"title": "US Average Hourly Earnings m/m", "type": "NFP", "impact": "High", "date": "2026-12-04T13:30:00Z", "consensus": "0.3%", "previous": "0.4%", "affects": "XAUUSD / USD"},
    {"title": "US Prelim UoM Consumer Sentiment", "type": "CPI", "impact": "Medium", "date": "2026-12-04T15:00:00Z", "consensus": "53.4", "previous": "51.0", "affects": "XAUUSD / USD"},
    {"title": "US CPI m/m", "type": "CPI", "impact": "High", "date": "2026-12-10T13:30:00Z", "consensus": "0.2%", "previous": "0.3%", "affects": "XAUUSD / USD"},
    {"title": "US Core CPI m/m", "type": "CPI", "impact": "High", "date": "2026-12-10T13:30:00Z", "consensus": "0.2%", "previous": "0.2%", "affects": "XAUUSD / USD"},
]

STRATEGIES = {
    "TULL BEST": {"desc": "BEST V12.1 - Sweep + ChoCH + FVG 50% + SMA + TAP + Session + News", "sl": "8 GOLD / 150 BTC", "tp": "12 GOLD / 300 BTC", "tf": "M30"},
}

HTML = """
<!DOCTYPE html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>Tull SI</title>
<style>
*{box-sizing:border-box;font-family:Inter,Arial}body{margin:0;background:#ffffff;color:#000;padding:16px 16px 100px}
.wrap{max-width:480px;margin:auto}
.banner{margin:-16px -16px 6px;overflow:hidden;border-radius:0 0 20px 20px;background:#f2f2f2}
.banner img{width:100%;display:block;max-height:240px;object-fit:cover}
.slogan{text-align:center;margin-bottom:14px}.slogan b{letter-spacing:3px;font-size:13px;color:#000}.slogan small{display:block;color:#666;font-size:11px;margin-top:2px}
.pairs{display:flex;gap:6px;flex-wrap:wrap;justify-content:center;margin-bottom:10px}
.pairs button{padding:8px 12px;border-radius:999px;border:1px solid #ddd;background:#fff;color:#000;font-weight:800;cursor:pointer}
.pairs button.active{background:#000;color:#fff}
.card{background:#fff;border:1px solid #ddd;border-radius:20px;padding:20px;box-shadow:0 4px 20px rgba(0,0,0,0.06);margin-bottom:12px}
h1{text-align:center;margin:0;font-size:32px;color:#000}h2{font-size:16px;margin:18px 0 8px}h3{font-size:14px;margin:0 0 6px}
.meta{background:#f5f5f5;border-radius:12px;padding:12px;font-size:13px;line-height:1.7;margin:12px 0;color:#000}
.ofbox{background:#f5f5f5;border:1px solid #000;border-radius:12px;padding:12px;font-size:13px;line-height:1.7;margin:12px 0;color:#000}
.sniper{background:#000;color:#fff;border-radius:12px;padding:12px;font-size:13px;line-height:1.7;margin:12px 0}
.btn{width:100%;padding:14px;border:0;border-radius:14px;font-weight:900;cursor:pointer;margin-top:10px;background:#000;color:#fff}
.btn2{background:#eee;color:#000}
.btnSmall{padding:8px 12px;border-radius:999px;border:1px solid #ddd;background:#fff;font-weight:800;cursor:pointer}
.btnSmall.active{background:#000;color:#fff}
.box{display:flex;gap:10px}.box div{flex:1;background:#f5f5f5;border:1px solid #ddd;border-radius:12px;padding:12px;text-align:center;color:#000}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}.grid div{background:#f5f5f5;border-radius:12px;padding:12px}.grid small{color:#666;font-size:11px}.grid b{font-size:18px;display:block}
.news{border-left:4px solid #e11d48;background:#fff5f5;border-radius:12px;padding:12px;margin-bottom:10px;font-size:13px;line-height:1.6}
.news.med{border-color:#f59e0b;background:#fffbeb}
input,select{width:100%;padding:10px;border:1px solid #ddd;border-radius:10px;margin:6px 0}
.askBox{display:flex;gap:6px}.askBox input{flex:1}.askBox button{padding:10px 14px;border:0;background:#000;color:#fff;border-radius:10px;font-weight:800;cursor:pointer}
.nav{position:fixed;left:50%;transform:translateX(-50%);bottom:12px;width:calc(100% - 24px);max-width:460px;background:#000;border-radius:999px;display:flex;justify-content:space-around;padding:8px;z-index:99}
.nav button{background:none;border:0;cursor:pointer;font-size:12px;padding:8px;color:#fff}
.nav button.active{font-weight:900;text-decoration:underline}
.tab{display:none}.tab.active{display:block}
.badge{display:inline-block;padding:3px 8px;border-radius:999px;font-size:11px;font-weight:800;background:#000;color:#fff}
.badge.red{background:#e11d48}.badge.orange{background:#f59e0b;color:#000}
</style></head><body><div class='wrap'>
<div class='banner'><img src='/static/856c0fad-11e6-dd5c-c99b-034800609391.webp' onerror="this.style.display='none'"></div>
<div class='slogan'><b>Tull SI 🐐</b><small>Tull SI • GOLD + BTC ONLY • BEST V12.1 • TradingView Price</small></div>
<div style='display:flex;gap:6px;justify-content:center;margin-bottom:10px'>
<button class='btnSmall active' onclick="showTab('home')">🏠 Home</button>
<button class='btnSmall' onclick="showTab('strategy')">⚡ Strategy</button>
<button class='btnSmall' onclick="showTab('news')">📰 NewsIQ</button>
<button class='btnSmall' onclick="showTab('ask')">🤖 Ask Tull SI</button>
</div>
<div id='tab-home' class='tab active'>
<div class='card'><h3>📊 Quick Performance Snapshot</h3><div class='grid'>
<div><small>AI Analyses Today</small><b id='statAnalyses'>0</b></div>
<div><small>Signals Generated</small><b id='statSignals'>0</b></div>
<div><small>Charts Analyzed</small><b id='statCharts'>0</b></div>
<div><small>Strategy</small><b id='statStrategy' style='font-size:13px'>TULL BEST</b></div>
<div><small>AI Confidence (Avg)</small><b id='statConf'>--</b></div>
<div><small>Price Source</small><b style='font-size:13px'>TradingView</b></div>
</div><button class='btn' onclick='check()'>▶ Start AI Trading - Check Now</button></div>
<div class='card'><h3>⚡ Market Pulse <span class='badge red'>LIVE - TradingView</span></h3><div id='marketPulse'>Loading...</div><small style='color:#666'>Real-time TradingView price - same as chart</small></div>
<div class='card'><h3>⭐ Signal of the Day</h3><div id='signalDay'>Loading today's high-precision signal...</div></div>
<div class='card'><h1 id='pairTitle'>XAUUSD</h1><div style='text-align:center;color:#666;font-size:12px' id='pairDesc'>Gold • Price: -- (TradingView)</div>
<div class='pairs' id='pairs'></div>
<div class='box' style='margin-top:12px'><div><small>BIAS</small><b id='bias'>--</b></div><div><small>SIGNAL</small><b id='signal'>WAIT</b></div></div>
<div class='sniper' id='m30Box'><div style='font-weight:900'>⚡ M30 SIGNAL - TULL BEST 🐐 + SMA FILTER</div><div id='m30Text'>Waiting M30...</div></div>
<div class='meta'><div><b>TYPE:</b> <span id='type'>--</span></div><div><b>TRIGGER:</b> <span id='trigger'>--</span></div><div><b>REASON:</b> <span id='reason'>Waiting...</span></div><div><b>CONF:</b> <span id='conf'>--</span></div><div><b>STEP:</b> <span id='step'>GET READY</span></div><div><b>ICT:</b> <span id='ict'>--</span></div><div><b>MSNR:</b> <span id='msnr'>--</span></div></div>
<div class='ofbox'><div style='font-weight:900'>📊 ORDER FLOW + SMA FILTER</div><div><b>Delta / TAP:</b> <span id='of'>Not checked yet</span></div></div>
<div class='meta' id='levels'>Entry will show here when signal is SNIPER / ENTER NOW</div>
<button class='btn' onclick='check()'>CHECK SIGNAL NOW</button></div>
<div class='card'><h3>📈 Live Chart - TradingView</h3>
<div style='height:320px'><div id='tvchart' style='height:100%'></div></div>
<small style='color:#666'>TradingView - OANDA:XAUUSD / BINANCE:BTCUSD - Same price as signal</small></div>
</div>
<div id='tab-strategy' class='tab'>
<div class='card'><h3>🧠 AI Strategy - TULL BEST V12.1</h3><p style='font-size:13px;color:#666'>BEST strategy: Sweep + ChoCH + FVG 50% + SMA 20/50 + TAP + Session + News Filter. All must pass = ENTER NOW.</p>
<div class='meta' id='presetDesc'>Sweep + ChoCH + FVG 50% + SMA 20/50 + TAP + London/NY Session + News Filter | SL 8 GOLD / 150 BTC | TP 12 GOLD / 300 BTC | M30</div>
<label>Indicators (BEST - All ON)</label>
<div style='font-size:13px;line-height:2'><label><input type='checkbox' checked disabled> Sweep / Liquidity</label><br><label><input type='checkbox' checked disabled> ChoCH</label><br><label><input type='checkbox' checked disabled> FVG 50% Entry</label><br><label><input type='checkbox' checked disabled> SMA 20/50 Filter</label><br><label><input type='checkbox' checked disabled> TAP + Absorption</label><br><label><input type='checkbox' checked disabled> Session Filter (London + NY)</label><br><label><input type='checkbox' checked disabled> News Filter (NFP/CPI)</label></div>
<label>Price Source</label><select disabled><option>【entity-TradingView¦canonical_name=TradingView】 - OANDA:XAUUSD / BINANCE:BTCUSD</option></select>
<div class='meta' id='savedStr'>✅ Active: <b>TULL BEST V12.1</b> | TF: M30 | Price: TradingView</div></div>
</div>
<div id='tab-news' class='tab'>
<div class='card'><h3>📰 NewsIQ — Upcoming Macro Events</h3><p style='font-size:13px;color:#666'>NFP & CPI releases affecting XAUUSD & USD pairs</p><div id='newsList'>Loading news...</div></div>
<div class='card'><h3>🚨 News Signal (NFP/CPI)</h3><div class='meta' id='newsSignal'>If NFP is in less than 1 hour: <b>DO NOT TRADE - WAIT AFTER NEWS.</b> GOLD will sweep both sides. Your Tull SI bot will auto stay WAIT during high news.</div></div>
</div>
<div id='tab-ask' class='tab'>
<div class='card'><h3>🤖 Ask Tull SI AI</h3><p style='font-size:13px;color:#666'>Ask about XAUUSD / BTCUSD - BEST strategy logic</p>
<div style='display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px'>
<button class='btnSmall' onclick="askQ('Why is it WAIT?')">Why is it WAIT?</button>
<button class='btnSmall' onclick="askQ('What is bias now?')">What is bias?</button>
<button class='btnSmall' onclick="askQ('Should I trade now?')">Should I trade?</button>
<button class='btnSmall' onclick="askQ('What is SMA saying?')">What is SMA?</button>
</div>
<div class='askBox'><input id='askInput' placeholder='Ask about chart... e.g. Why no signal?'><button onclick='askCustom()'>Send</button></div>
<div class='meta' id='askAnswer'>Ready to help. Ask about XAUUSD / BTCUSD.</div></div>
</div>
<div class='meta' id='log'>No test yet.</div>
</div>
<div class='nav'><button onclick="showTab('home')" id='nav-home' class='active'>🏠 Home</button><button onclick="showTab('strategy')">⚡ Strategy</button><button onclick="showTab('news')">📰 News</button><button onclick="showTab('ask')">🤖 Ask</button></div>
<script src='https://s3.tradingview.com/tv.js'></script>
<script>
let cur='XAUUSD';
const pairs=["XAUUSD","BTCUSD"];
const box=document.getElementById('pairs');
pairs.forEach(p=>{let b=document.createElement('button');b.textContent=p;b.onclick=()=>{cur=p;document.querySelectorAll('.pairs button').forEach(x=>x.classList.remove('active'));b.classList.add('active');document.getElementById('pairTitle').textContent=p;check();loadChart();};box.appendChild(b);});
box.children[0].classList.add('active');
function showTab(t){document.querySelectorAll('.tab').forEach(e=>e.classList.remove('active'));document.getElementById('tab-'+t).classList.add('active');document.querySelectorAll('.btnSmall').forEach(b=>b.classList.remove('active'));document.querySelectorAll('.nav button').forEach(b=>b.classList.remove('active'));if(t=='news')loadNews();if(t=='home')loadMarket();}
async function check(){try{let r=await fetch('/api/signal?pair='+cur).then(r=>r.json());document.getElementById('pairDesc').textContent='Price: '+r.price+' (【entity-TradingView¦canonical_name=TradingView】)';document.getElementById('bias').textContent=r.bias;document.getElementById('signal').textContent=r.signal;document.getElementById('type').textContent=r.type;document.getElementById('trigger').textContent=r.trigger;document.getElementById('reason').textContent=r.reason;document.getElementById('conf').textContent=r.conf+'%';document.getElementById('step').textContent=r.step;document.getElementById('ict').textContent=r.ict;document.getElementById('msnr').textContent=r.msnr;document.getElementById('of').textContent=r.orderflow;document.getElementById('m30Text').innerHTML=r.m30_signal+' | Entry: '+r.m30_entry+' | SL: '+r.m30_sl+' | TP1: '+r.m30_tp1+' | TP2: '+r.m30_tp2+' | TP3: '+r.m30_tp3;document.getElementById('levels').innerHTML=r.signal=='WAIT'?'Waiting... - '+r.reason:'Entry: '+r.min_entry+' | SL: '+r.sl+' | TP1: '+r.tp1+' | TP2: '+r.tp2+' | TP3: '+(r.tp3||'--');document.getElementById('signalDay').innerHTML='<b>'+cur+' - '+r.signal+'</b><br>Entry: '+(r.min_entry||'--')+' | SL: '+(r.sl||'--')+' | TP1: '+(r.tp1||'--')+'<br>'+r.reason;document.getElementById('statConf').textContent=r.conf+'%';document.getElementById('log').textContent='Last check: '+new Date().toLocaleTimeString()+' | Strategy: TULL BEST V12.1 | Price: TradingView';}catch(e){document.getElementById('reason').textContent='Loading... retrying';}}
async function loadMarket(){try{let d=await fetch('/api/market').then(r=>r.json());let h='';d.forEach(m=>{h+="<div style='display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #eee'><b>"+m.pair+"</b><span>"+m.price+" <small style='color:"+(m.change>=0?'green':'red')+"'>"+(m.change>=0?'+':'')+m.change+"%</small></span></div>";});document.getElementById('marketPulse').innerHTML=h;let s=await fetch('/api/stats').then(r=>r.json());document.getElementById('statAnalyses').textContent=s.analyses_today;document.getElementById('statSignals').textContent=s.signals_generated;document.getElementById('statCharts').textContent=s.charts_analyzed;}catch(e){}}
async function loadNews(){try{let d=await fetch('/api/news').then(r=>r.json());let h='';d.forEach(n=>{h+="<div class='news "+(n.impact=='Medium'?'med':'')+"'><span class='badge "+(n.impact=='High'?'red':'orange')+"'>"+n.impact+" • "+n.type+"</span> <b>"+n.title+"</b><br>⏰ "+n.countdown+" | "+n.date+"<br>Consensus: "+n.consensus+" | Previous: "+n.previous+"<br>Affects: "+n.affects+"</div>";});document.getElementById('newsList').innerHTML=h;document.getElementById('newsSignal').innerHTML=d.length&&d[0].hours_left<1?'<b style="color:red">⚠️ NEWS IN <1 HOUR - DO NOT TRADE. WAIT AFTER NEWS.</b>':'Next news in '+d[0].countdown+'. Safe to trade, but be careful near news.';}catch(e){}}
async function askQ(q){document.getElementById('askInput').value=q;askCustom();}
async function askCustom(){let q=document.getElementById('askInput').value||'Why is it WAIT?';document.getElementById('askAnswer').textContent='Tull SI is thinking...';let d=await fetch('/api/ask?q='+encodeURIComponent(q)+'&pair='+cur).then(r=>r.json());document.getElementById('askAnswer').innerHTML=d.answer;}
function loadChart(){try{new TradingView.widget({autosize:true,symbol:cur=='XAUUSD'?'OANDA:XAUUSD':'BINANCE:BTCUSD',interval:'30',timezone:'Africa/Kampala',theme:'light',style:'1',locale:'en',toolbar_bg:'#f1f3f6',enable_publishing:false,container_id:'tvchart'});}catch(e){document.getElementById('tvchart').innerHTML='Chart loading...';}}
check(); loadMarket(); loadNews(); loadChart(); setInterval(()=>{check();loadMarket();},30000);
</script></body></html>
"""
@app.get("/", response_class=HTMLResponse)
def home(): return HTML

@app.get("/api/signal")
def signal(pair: str = "XAUUSD"):
    if pair not in PAIRS: pair = "XAUUSD"
    if STATS["last_reset_day"] != datetime.now().day:
        STATS["analyses_today"]=0; STATS["signals_generated"]=0; STATS["charts_analyzed"]=0; STATS["last_reset_day"]=datetime.now().day
    STATS["analyses_today"]+=1; STATS["charts_analyzed"]+=1
    now = time.time()
    if pair in _cache and now - _cache[pair]["time"] < CACHE_SECONDS:
        return _cache[pair]["data"]
    try: data = analyze(pair)
    except Exception as e:
        data = {"pair": pair, "price": 0, "bias": "Error", "signal": "WAIT", "type": "--", "trigger": "--", "reason": f"Error: {e}", "conf": 0, "step": "GET READY", "ict": "Error", "msnr": "Error", "orderflow": "Error", "min_entry": None, "max_entry": None, "sl": None, "tp1": None, "tp2": None, "tp3": None, "m30_signal": "WAIT", "m30_entry": None, "m30_sl": None, "m30_tp1": None, "m30_tp2": None, "m30_tp3": None}
    if "SNIPER" in str(data.get("signal","")) or "ENTER" in str(data.get("signal","")):
        STATS["signals_generated"]+=1
    # Force 【entity-TradingView¦canonical_name=TradingView】 price - safety if brain didn't
    try:
        tvp = tv_price(pair)
        if tvp and tvp > 0:
            data["price"] = round(tvp, 2)
    except Exception:
        pass
    _cache[pair] = {"time": now, "data": data}
    return data

@app.get("/api/market")
def market():
    out=[]
    mapping = {"XAUUSD": "OANDA:XAUUSD", "BTCUSD": "BINANCE:BTCUSD"}
    for pair in ["XAUUSD","BTCUSD"]:
        try:
            # TradingView price ONLY like PipNex
            p = tv_price(pair)
            change = 0
            if p == 0:
                candles = fetch_candles(pair, "30m", 2)
                if candles and len(candles)>=2:
                    p = candles[-1]["close"]
                    prev = candles[-2]["close"]
                    change = round((p-prev)/prev*100,2) if prev else 0
            out.append({"pair": pair, "price": round(p,2), "change": change})
        except Exception:
            out.append({"pair": pair, "price": 0, "change": 0})
    return out

@app.get("/api/stats")
def stats(): return STATS

@app.get("/api/news")
def news():
    out=[]
    now=datetime.now(timezone.utc)
    for e in NEWS_EVENTS:
        dt=datetime.fromisoformat(e["date"].replace("Z","+00:00"))
        diff=dt-now
        hours=diff.total_seconds()/3600
        if diff.total_seconds()<0: cd="Passed"
        else:
            d=diff.days; h=int(diff.seconds//3600); m=int((diff.seconds%3600)//60)
            cd=f"{d}d {h}h {m}m left" if d>0 else f"{h}h {m}m left"
        out.append({**e, "countdown": cd, "hours_left": round(hours,2)})
    out=sorted(out, key=lambda x: x["hours_left"])
    return out

@app.get("/api/ask")
def ask(q: str = "Why is it WAIT?", pair: str = "XAUUSD"):
    if pair not in PAIRS: pair="XAUUSD"
    try: d=analyze(pair)
    except Exception as e: return {"answer": f"Error getting data: {e}"}
    ql=q.lower()
    price=d.get("price",0); sig=d.get("signal","WAIT"); bias=d.get("bias","--"); reason=d.get("reason",""); conf=d.get("conf",0); ict=d.get("ict","")
    if "why" in ql and "wait" in ql:
        ans=f"<b>{pair} is WAIT because:</b><br>{reason}<br><br>Price: {price} (TradingView) | Bias: {bias} | Conf: {conf}%<br>WAIT means BEST V12.1 needs Sweep + ChoCH + FVG 50% + SMA + TAP all together. Don't force it."
    elif "bias" in ql:
        ans=f"<b>Bias for {pair}:</b> {bias}<br>Price: {price} (TradingView)<br>{ict}<br>Signal: {sig}"
    elif "should i trade" in ql or "trade now" in ql:
        if "SNIPER" in sig or "ENTER" in sig: ans=f"<b>YES - {sig}</b><br>Entry: {d.get('min_entry')} | SL: {d.get('sl')} | TP1: {d.get('tp1')} | TP2: {d.get('tp2')}<br>Only if price is still near entry. If price moved far, WAIT - expired."
        else: ans=f"<b>NO - WAIT.</b><br>Signal is {sig}. Reason: {reason}<br>Don't chase. Wait for next Sweep."
    elif "sma" in ql:
        ans=f"<b>SMA Filter:</b><br>{ict}<br>SMA decides direction. If SMA is Bullish, only BUYs allowed. If Bearish, only SELLs."
    elif "news" in ql or "nfp" in ql or "cpi" in ql:
        ans=f"<b>NewsIQ:</b> Check News tab. If NFP/CPI is in <1 hour, DO NOT TRADE GOLD. It sweeps both sides. Wait 30 mins after news."
    else:
        ans=f"<b>{pair} - {sig}</b><br>Price: {price} (TradingView) | Bias: {bias} | Conf: {conf}%<br>Reason: {reason}<br>Strategy: BEST V12.1 - Sweep + ChoCH + FVG 50% + SMA + TAP. Ask me 'Why is it WAIT?' or 'Should I trade now?'"
    return {"answer": ans}

@app.get("/api/strategies")
def strategies(): return STRATEGIES

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
