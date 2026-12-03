# TULL QUANT SI - main.py V9 - M30 SIGNAL FIRST + TP3 + CACHE
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import os, time
from brain import analyze
from trigger_tables import PAIRS

app = FastAPI()

if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

_cache = {}
CACHE_SECONDS = 30

HTML = """
<!DOCTYPE html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>TULL QUANT SI</title>
<style>
*{box-sizing:border-box;font-family:Inter,Arial}body{margin:0;background:#ffffff;color:#000;padding:16px 16px 100px}
.wrap{max-width:480px;margin:auto}
.banner{margin:-16px -16px 6px;overflow:hidden;border-radius:0 0 20px 20px;background:#f2f2f2}
.banner img{width:100%;display:block;max-height:240px;object-fit:cover}
.slogan{text-align:center;margin-bottom:14px}.slogan b{letter-spacing:3px;font-size:13px;color:#000}.slogan small{display:block;color:#666;font-size:11px;margin-top:2px}
.pairs{display:flex;gap:6px;flex-wrap:wrap;justify-content:center;margin-bottom:10px}
.pairs button{padding:8px 12px;border-radius:999px;border:1px solid #ddd;background:#fff;color:#000;font-weight:800;cursor:pointer}
.pairs button.active{background:#000;color:#fff}
.card{background:#fff;border:1px solid #ddd;border-radius:20px;padding:20px;box-shadow:0 4px 20px rgba(0,0,0,0.06)}
h1{text-align:center;margin:0;font-size:32px;color:#000}
.meta{background:#f5f5f5;border-radius:12px;padding:12px;font-size:13px;line-height:1.7;margin:12px 0;color:#000}
.ofbox{background:#f5f5f5;border:1px solid #000;border-radius:12px;padding:12px;font-size:13px;line-height:1.7;margin:12px 0;color:#000}
.sniper{background:#000;color:#fff;border-radius:12px;padding:12px;font-size:13px;line-height:1.7;margin:12px 0}
.btn{width:100%;padding:14px;border:0;border-radius:14px;font-weight:900;cursor:pointer;margin-top:10px;background:#000;color:#fff}
.btn2{background:#eee;color:#000}
.box{display:flex;gap:10px}.box div{flex:1;background:#f5f5f5;border:1px solid #ddd;border-radius:12px;padding:12px;text-align:center;color:#000}
.nav{position:fixed;left:50%;transform:translateX(-50%);bottom:12px;width:calc(100% - 24px);max-width:460px;background:#000;border-radius:999px;display:flex;justify-content:space-around;padding:8px;z-index:99}
.nav button{background:none;border:0;cursor:pointer;font-size:12px;padding:8px;color:#fff}
@keyframes pulse{0%{opacity:1}50%{opacity:0.3}100%{opacity:1}}
</style></head><body><div class='wrap'>
<div class='banner'><img src='/static/856c0fad-11e6-dd5c-c99b-034800609391.webp' onerror="this.style.display='none';document.getElementById('noLogo').style.display='block'"><div id='noLogo' style='display:none;text-align:center;padding:30px;font-weight:900;letter-spacing:2px;color:#000'>TULL QUANT SI<br><small style='color:#666'>Logo not found</small></div></div>
<div class='slogan'><b>Aura trades 🐐</b><small>6 PAIRS • ICT + MSNR + M30 SIGNAL • V9 SNIPER - NO GUESSING</small></div>
<div class='pairs' id='pairs'></div>
<div class='card'><h1 id='pairTitle'>XAUUSD</h1><div style='text-align:center;color:#666;font-size:12px' id='pairDesc'>Gold • Price: --</div>
<div style='text-align:center;font-size:12px;margin-top:6px'><span id='liveDot' style='display:inline-block;width:10px;height:10px;border-radius:50%;background:#22aa55;box-shadow:0 0 8px #22aa55;animation:pulse 1s infinite'></span> <span id='liveText' style='color:#22aa55;font-weight:800'>LIVE</span> <span id='lastUpdate' style='color:#666'></span></div>
<div class='box' style='margin-top:12px'><div><small>BIAS</small><b id='bias'>--</b></div><div><small>SIGNAL</small><b id='signal'>WAIT</b></div></div>
<div class='sniper' id='m30Box'><div style='font-weight:900'>⚡ M30 SIGNAL - VICKY MODE</div><div id='m30Text'>Waiting M30...</div></div>
<div class='meta'><div><b>TYPE:</b> <span id='type'>--</span></div><div><b>TRIGGER:</b> <span id='trigger'>--</span></div><div><b>REASON:</b> <span id='reason'>Waiting...</span></div><div><b>CONF:</b> <span id='conf'>--</span></div><div><b>STEP:</b> <span id='step'>GET READY</span></div><div><b>ICT:</b> <span id='ict'>--</span></div><div><b>MSNR:</b> <span id='msnr'>--</span></div></div>
<div class='ofbox'><div style='font-weight:900'>📊 ORDER FLOW - FOOTPRINT PROXY</div><div><b>Delta / CVD / Book:</b> <span id='of'>Not checked yet</span></div><div style='font-size:11px;color:#666'>TAP + ABSORPTION = Sellers absorbing buyers at old high. If TAP, we show SNIPER even before ChoCH.</div></div>
<div class='meta' id='levels'>Entry will show here when signal is SNIPER / ENTER NOW</div>
<button class='btn' onclick='check()'>CHECK SIGNAL NOW</button>
<button class='btn btn2' onclick='testICT()'>TEST ICT NOW</button>
<button class='btn btn2' onclick='testOF()'>TEST ORDER FLOW ONLY</button>
</div>
<div class='meta' id='log'>No test yet.</div>
</div>
<div class='nav'><button>🏠 Home</button><button>⚡ Auto</button><button>⬆️</button><button>📋 Plan</button><button>⚙️ Strategy</button></div>
<script>
let cur='XAUUSD'; const pairs=["XAUUSD","GBPUSD","EURUSD","GBPJPY","EURJPY","BTCUSD"];
const box=document.getElementById('pairs');
pairs.forEach(p=>{let b=document.createElement('button');b.textContent=p;b.onclick=()=>{cur=p;document.querySelectorAll('.pairs button').forEach(x=>x.classList.remove('active'));b.classList.add('active');document.getElementById('pairTitle').textContent=p;check();};box.appendChild(b);});
box.children[0].classList.add('active');
let lastPrice=0;
async function check(){try{let r=await fetch('/api/signal?pair='+cur).then(r=>r.json());let priceEl=document.getElementById('pairDesc');if(lastPrice>0){if(r.price>lastPrice){priceEl.style.color='#009944';}else if(r.price<lastPrice){priceEl.style.color='#cc0000';}}lastPrice=r.price;priceEl.textContent='Price: '+r.price;document.getElementById('bias').textContent=r.bias;document.getElementById('signal').textContent=r.signal;document.getElementById('type').textContent=r.type;document.getElementById('trigger').textContent=r.trigger;document.getElementById('reason').textContent=r.reason;document.getElementById('conf').textContent=r.conf+'%';document.getElementById('step').textContent=r.step;document.getElementById('ict').textContent=r.ict;document.getElementById('msnr').textContent=r.msnr;document.getElementById('of').textContent=r.orderflow;
let m30 = r.m30_signal || r.signal;
let m30Entry = r.m30_entry || r.entry_level;
let m30SL = r.m30_sl || r.sl;
let m30TP1 = r.m30_tp1 || r.tp1;
let m30TP2 = r.m30_tp2 || r.tp2;
let m30TP3 = r.m30_tp3 || r.tp3;
document.getElementById('m30Text').innerHTML = m30 + ' | Entry: ' + m30Entry + ' | SL: ' + m30SL + ' | TP1: ' + m30TP1 + ' | TP2: ' + m30TP2 + ' | TP3: ' + m30TP3;
document.getElementById('levels').innerHTML = r.signal=='WAIT' ? 'Waiting... - '+r.reason : 'Entry: '+r.min_entry+' - '+r.max_entry+' | SL: '+r.sl+' | TP1: '+r.tp1+' | TP2: '+r.tp2+' | TP3: '+(r.tp3||'--');
document.getElementById('lastUpdate').textContent=' • Updated '+new Date().toLocaleTimeString();}catch(e){document.getElementById('reason').textContent='Loading... retrying';}}
async function testICT(){await check();document.getElementById('log').innerHTML=new Date().toLocaleTimeString()+' - ICT Test: '+document.getElementById('step').textContent+' | '+document.getElementById('reason').textContent+'<br>'+document.getElementById('log').innerHTML;}
async function testOF(){await check();document.getElementById('log').innerHTML=new Date().toLocaleTimeString()+' - ORDER FLOW: '+document.getElementById('of').textContent+'<br>'+document.getElementById('log').innerHTML;}
check();
setInterval(check, 30000);
</script></body></html>
"""

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML

@app.get("/api/signal")
def signal(pair: str = "XAUUSD"):
    if pair not in PAIRS:
        pair = "XAUUSD"
    now = time.time()
    if pair in _cache and now - _cache[pair]["time"] < CACHE_SECONDS:
        return _cache[pair]["data"]
    try:
        data = analyze(pair)
    except Exception as e:
        data = {"pair": pair, "price": 0, "bias": "Error", "signal": "WAIT",
                "type": "--", "trigger": "--", "reason": f"Error: {e}",
                "conf": 0, "step": "GET READY", "ict": "Error", "msnr": "Error",
                "orderflow": "Error", "min_entry": None, "max_entry": None,
                "sl": None, "tp1": None, "tp2": None, "tp3": None}
    _cache[pair] = {"time": now, "data": data}
    return data

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
