# main.py - Tull SI V16.1 - NOSTALGIA TOP + MAJOR + COUNTER - REFINED UNMITIGATED - NO SCALP
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, FileResponse
import os
app = FastAPI(title="Tull SI")
try:
    import brain; BRAIN_OK=True; BRAIN_ERROR=""
except Exception as e:
    brain=None; BRAIN_OK=False; BRAIN_ERROR=str(e)
try:
    from trigger_tables import PAIRS
except:
    PAIRS=["XAUUSD","BTCUSD"]
LOGO_FILE="static/856c0fad-11e6-dd5c-c99b-034800609391.webp"
@app.get("/logo.png")
def logo():
    return FileResponse(LOGO_FILE,media_type="image/webp") if os.path.exists(LOGO_FILE) else {"error":"Logo not found"}
@app.get("/api/health")
def health():
    return {"status":"ok","app":"Tull SI V16.1","brain_ok":BRAIN_OK,"brain_error":BRAIN_ERROR}
@app.get("/api/price")
def api_price(pair:str="XAUUSD"):
    p=pair.upper() if pair.upper() in PAIRS else "XAUUSD"
    if not BRAIN_OK: return {"pair":p,"price":0,"price_source":BRAIN_ERROR}
    price,src=brain.get_spot_price(p); return {"pair":p,"price":round(price,2),"price_source":src}
@app.get("/api/analyze")
def api_analyze(pair:str="XAUUSD"):
    p=pair.upper() if pair.upper() in PAIRS else "XAUUSD"
    if not BRAIN_OK:
        return {"pair":p,"price":0,"signal":"WAIT - TREND BUY","reason":BRAIN_ERROR,"conf":0,"bias":"NEUTRAL","next_zones":[],"counter":{"signal":"WAIT - PULLBACK SELL"},"nostalgia":{"signal":"WAIT - NOSTALGIA BUY","reason":BRAIN_ERROR}}
    try:
        d=brain.analyze(p)
        if not d.get("nostalgia"):
            d["nostalgia"]={"signal":"WAIT - NOSTALGIA BUY","reason":"Update brain.py V16.1","entry":"--","sl":"--","tp1":"--","tp2":"--","conf":0,"step":"CHILL"}
        if not d.get("major"):
            d["major"]={"signal":d.get("signal"),"entry":d.get("min_entry"),"sl":d.get("sl"),"tp1":d.get("tp1"),"tp2":d.get("tp2"),"conf":d.get("conf"),"step":d.get("step"),"reason":d.get("reason")}
        return d
    except Exception as e:
        return {"pair":p,"price":0,"signal":"WAIT - TREND BUY","reason":str(e),"conf":0,"bias":"NEUTRAL","next_zones":[],"counter":{"signal":"WAIT - PULLBACK SELL"},"nostalgia":{"signal":"WAIT - NOSTALGIA BUY","reason":str(e)}}
@app.get("/api/backtest")
def api_backtest(pair:str="XAUUSD"):
    p=pair.upper() if pair.upper() in PAIRS else "XAUUSD"
    return brain.backtest_best(p) if BRAIN_OK else {"pair":p,"total_trades":0,"wins":0,"losses":0,"win_rate":0,"note":BRAIN_ERROR}
@app.get("/api/news")
def api_news():
    return {"news":[],"rule":"V16.1 Nostalgia+Major+Counter Refined Unmitigated No Scalp"}
@app.get("/api/ask")
def api_ask(q:str=Query("")):
    if not BRAIN_OK: return {"answer":BRAIN_ERROR}
    d=brain.analyze("XAUUSD"); n=d.get("nostalgia",{}); c=d.get("counter",{}); m=d.get("major",{})
    return {"answer":f"GOLD {d.get('price')} NOSTALGIA {n.get('signal')} MAJOR {m.get('signal') or d.get('signal')} COUNTER {c.get('signal')} - {n.get('reason')}"}
@app.get("/",response_class=HTMLResponse)
def home():
    return """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tull SI V16.1</title><style>
body{margin:0;font-family:system-ui;background:#0b0e14;color:#e8ecf1}.wrap{max-width:700px;margin:0 auto;padding:14px;padding-bottom:90px}
.top{padding:12px 16px;display:flex;gap:10px;align-items:center;background:#11151f;border-bottom:1px solid #222a3a}
.logo{width:46px;height:46px;border-radius:50%;object-fit:cover;border:2px solid #f5c518}.top b{font-size:18px}.top span{color:#f5c518}
.mut{color:#9aa7bd;font-size:13px;line-height:1.5}.tabs{display:flex;gap:8px;margin:14px 0}
.tab{flex:1;text-align:center;padding:12px;border-radius:12px;background:#161c2a;border:1px solid #2a3550;font-weight:800;cursor:pointer}
.tab.active{background:#f5c518;color:#111}.card{background:#161c2a;border:2px solid #2a3550;border-radius:20px;padding:16px;margin-bottom:14px}
.big{font-size:38px;font-weight:900}.sig{padding:14px;border-radius:12px;font-weight:900;text-align:center;margin:10px 0;font-size:22px;background:#1a1a1a;color:#f5c518}
.buy{background:#0f2a1a;color:#2fe07a}.sell{background:#2a1212;color:#ff6b6b}
.row{display:flex;justify-content:space-between;padding:10px 0;border-bottom:1px dashed #222a3a}.row span{color:#9aa7bd}
.btn{width:100%;padding:14px;border:0;border-radius:12px;background:#f5c518;font-weight:900;font-size:16px}
.page{display:none}.page.active{display:block}.nav{position:fixed;left:0;right:0;bottom:0;background:#0b0e14;border-top:1px solid #222;display:flex;padding:12px}
.nav button{flex:1;background:none;border:0;color:#8696a0;font-weight:800}.nav button.active{color:#fff}
</style></head><body>
<div class="top"><img src="/logo.png" class="logo" onerror="this.style.display='none'"><div><b>Tull SI <span>V16.1</span></b><div class="mut">NOSTALGIA + MAJOR + COUNTER • REFINED UNMITIGATED • NO SCALP</div></div></div>
<div class="wrap">
<div class="tabs"><div class="tab active" id="tabXAU" onclick="setPair('XAUUSD')">🥇 GOLD</div><div class="tab" id="tabBTC" onclick="setPair('BTCUSD')">₿ BTC</div></div>
<div class="page active" id="page-signal">
<div class="card"><div class="mut" id="pairLabel">GOLD LIVE</div><div class="big" id="price">--</div><div class="mut" id="bias">--</div></div>
<div class="card" style="border:2px solid #a855f7"><b>1) 🌙 NOSTALGIA - Daily/H4 Storyline, Refined Unmitigated</b><div class="sig" id="nsig">WAIT - NOSTALGIA BUY</div>
<div class="row"><span>Entry Refined</span><b id="nentry">--</b></div><div class="row"><span>SL</span><b id="nsl">--</b></div>
<div class="row"><span>TP1</span><b id="ntp1">--</b></div><div class="row"><span>TP2</span><b id="ntp2">--</b></div>
<div class="row"><span>Conf</span><b id="nconf">--</b></div><div class="mut" id="nstep"></div><div class="mut" id="nreason"></div></div>
<div class="card"><b>2) MAJOR / TREND - H1, Refined Unmitigated, Full Size</b><div class="sig" id="sig">WAIT - TREND BUY</div>
<div class="row"><span>Entry Refined</span><b id="entry">--</b></div><div class="row"><span>SL</span><b id="sl">--</b></div>
<div class="row"><span>TP1</span><b id="tp1">--</b></div><div class="row"><span>TP2</span><b id="tp2">--</b></div>
<div class="row"><span>Conf</span><b id="mconf">--</b></div><div class="mut" id="step"></div><div class="mut" id="mreason"></div></div>
<div class="card" style="border:2px dashed #ea580c"><b>3) COUNTER / PULLBACK - Against H1, Refined Unmitigated, Small Size</b><div class="sig" id="csig">WAIT - PULLBACK SELL</div>
<div class="row"><span>Entry Refined</span><b id="centry">--</b></div><div class="row"><span>SL</span><b id="csl">--</b></div>
<div class="row"><span>TP1</span><b id="ctp1">--</b></div><div class="row"><span>TP2</span><b id="ctp2">--</b></div>
<div class="row"><span>Conf</span><b id="cconf">--</b></div><div class="mut" id="cstep"></div><div class="mut" id="creason"></div></div>
<div class="card"><b>🧠 WHY?</b><div class="mut" id="reason"></div></div>
<button class="btn" onclick="refresh()">🔄 REFRESH</button></div>
<div class="page" id="page-zones"><div class="card"><b>🎯 NEXT ZONES UNMITIGATED</b><div class="mut" id="zones"></div></div>
<div class="card"><b>🧪 BACKTEST</b><div class="mut" id="backtest">Tap run</div><br><button class="btn" onclick="loadBacktest()">Run Backtest</button></div></div>
<div class="page" id="page-chart"><div class="card"><b>📈 Chart</b><div style="height:420px;margin-top:10px">
<iframe id="tv" src="https://s.tradingview.com/widgetembed/?symbol=OANDA%3AXAUUSD&interval=5&theme=dark" style="width:100%;height:100%;border:0;border-radius:12px"></iframe></div></div></div>
</div>
<div class="nav"><button id="nav-chart" onclick="showPage('chart')">📈 Chart</button><button class="active" id="nav-signal" onclick="showPage('signal')">◎ Signal</button><button id="nav-zones" onclick="showPage('zones')">🎯 Zone</button></div>
<script>
let pair='XAUUSD';
function showPage(p){['signal','zones','chart'].forEach(x=>{document.getElementById('page-'+x).classList.toggle('active',x===p);document.getElementById('nav-'+x).classList.toggle('active',x===p);});}
function t(id,v){document.getElementById(id).textContent=(v==null?'--':v);}
function setSig(id,s){let e=document.getElementById(id);e.textContent=s||'WAIT';e.className='sig '+((s||'').includes('BUY')?'buy':(s||'').includes('SELL')?'sell':'');}
function setPair(p){pair=p;document.getElementById('tabXAU').classList.toggle('active',p==='XAUUSD');document.getElementById('tabBTC').classList.toggle('active',p==='BTCUSD');
document.getElementById('tv').src='https://s.tradingview.com/widgetembed/?symbol='+(p==='XAUUSD'?'OANDA%3AXAUUSD':'BINANCE%3ABTCUSD')+'&interval=5&theme=dark';refresh();}
async function refresh(){try{let d=await(await fetch('/api/analyze?pair='+pair)).json();
t('pairLabel',(pair==='XAUUSD'?'GOLD XAUUSD':'BTC BTCUSD')+' LIVE');t('price',d.price);t('bias','Bias '+d.bias+' '+(d.price_source||''));
let n=d.nostalgia||{};setSig('nsig',n.signal);t('nentry',n.entry);t('nsl',n.sl);t('ntp1',n.tp1);t('ntp2',n.tp2);t('nconf',(n.conf||0)+'%');t('nstep',n.step||'');t('nreason',n.reason||'');
let m=d.major||{signal:d.signal,entry:d.min_entry,sl:d.sl,tp1:d.tp1,tp2:d.tp2,conf:d.conf,step:d.step,reason:''};
setSig('sig',m.signal);t('entry',m.entry);t('sl',m.sl);t('tp1',m.tp1);t('tp2',m.tp2);t('mconf',(m.conf||0)+'%');t('step',m.step||'');t('mreason',m.reason||'');
let c=d.counter||{};setSig('csig',c.signal);t('centry',c.entry);t('csl',c.sl);t('ctp1',c.tp1);t('ctp2',c.tp2);t('cconf',(c.conf||0)+'%');t('cstep',c.step||'');t('creason',c.reason||'');
t('reason',d.reason||'');document.getElementById('zones').innerHTML=(d.next_zones||[]).map(z=>z.label+': <b>'+z.price+'</b> '+z.distance+' away<br>'+(z.reason||'')+'<br><br>').join('');
}catch(e){t('reason','Error '+e);}}
async function loadBacktest(){let d=await(await fetch('/api/backtest?pair='+pair)).json();
document.getElementById('backtest').innerHTML='<b>'+d.total_trades+' trades '+d.wins+' wins '+d.losses+' losses Win '+d.win_rate+'%</b><br>'+d.note;}
refresh();setInterval(refresh,15000);
</script></body></html>"""
if __name__=="__main__":
    import uvicorn; uvicorn.run(app,host="0.0.0.0",port=int(os.environ.get("PORT",8000)))
