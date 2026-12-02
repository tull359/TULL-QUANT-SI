# TULL QUANT SI - main.py WHITE + ICT + LIVE 5s - FINAL
import os
from flask import Flask, jsonify, render_template_string, request
from brain import analyze, analyze_all
from price_feed import get_all_prices

app = Flask(__name__)

HTML = """
<!DOCTYPE html><html><head><meta name='viewport' content='width=device-width, initial-scale=1'>
<title>TULL QUANT SI</title><style>
body{background:#f5f5f5;color:#111;font-family:Arial;padding:12px;margin:0}
.top{text-align:center;background:#fff;border-radius:16px;padding:16px 10px;box-shadow:0 2px 10px rgba(0,0,0,0.08)}
.logo{width:90px;height:90px;border-radius:50%;background:#000;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:28px;margin:0 auto 8px}
.logo img{width:90px;height:90px;border-radius:50%;object-fit:cover}
.live{background:#00c853;color:#fff;border:none;padding:10px 18px;border-radius:20px;font-weight:bold;font-size:14px;margin-top:8px}
.card{background:#fff;border-radius:16px;padding:16px;margin:12px 0;box-shadow:0 2px 10px rgba(0,0,0,0.08)}
.buy{color:#00c853}.sell{color:#ff1744}.wait{color:#ff9100}
.pill{display:inline-block;padding:8px 14px;border-radius:20px;background:#eee;font-weight:bold;margin:4px}
.pill.buy{background:#e6f9ed;color:#00a344}.pill.sell{background:#ffe8ec;color:#d50000}
button{padding:10px 12px;margin:4px;border-radius:20px;border:1px solid #ddd;background:#fff;font-size:13px;cursor:pointer}
button.active{background:#111;color:#fff;font-weight:bold}
.big{font-size:28px;font-weight:900;line-height:1.1}
.small{font-size:13px;color:#777;line-height:1.4}
.ictbox{background:#f8f9ff;border:1px solid #dfe3ff;border-radius:12px;padding:12px;margin-top:10px}
.ictstep{padding:8px 10px;border-radius:10px;background:#fff;margin:6px 0;border-left:4px solid #111}
.ictstep.done{border-left-color:#00c853;background:#e6f9ed}
.ictstep.wait{border-left-color:#ff9100}
.mainbtn{width:100%;padding:14px;border:none;border-radius:12px;background:#111;color:#fff;font-weight:bold;font-size:15px;margin-top:10px}
.bottom{position:fixed;bottom:10px;left:10px;right:10px;background:#111;color:#fff;border-radius:20px;display:flex;justify-content:space-around;padding:10px;font-size:13px}
</style></head><body>
<div class='top'>
<div class='logo'><img src='/logo.png' onerror="this.style.display='none';this.parentNode.innerHTML='TQ'"></div>
<h2 style='margin:4px'>TULL QUANT SI</h2>
<div class='small'>CHoCH/BOS = Direction | Bias LOCKED | WAIT for Retest | OCL/Hidden Zone = Entry</div>
<button class='live' id='liveBtn'>● LIVE • Loading...</button>
</div>
<div id='btns' style='text-align:center;margin-top:10px'></div>
<div id='out'>Loading...</div>
<div style='height:70px'></div>
<div class='bottom'><span>🏠 Home</span><span>⚡ Auto</span><span>⬆️ Plan</span><span>⚙️ Strategy</span></div>
<script>
let cur='XAUUSD';
const pairs=['XAUUSD','GBPUSD','EURUSD','GBPJPY','EURJPY','BTCUSD'];
function btns(){document.getElementById('btns').innerHTML=pairs.map(p=>`<button onclick="load('${p}')" class="${p==cur?'active':''}">${p}</button>`).join('')}
async function load(p){
cur=p;btns();
let r=await fetch('/api/signal?pair='+p);let d=await r.json();
let isBuy=d.bias=='BUY', isSell=d.bias=='SELL';
let biasClass=isBuy?'buy':isSell?'sell':'wait';
let biasTxt=d.bias.includes('WAIT')?'WAIT':d.bias;
let sigTxt=d.signal||'WAIT';
let sigClass=sigTxt=='ENTER NOW'?(isBuy?'buy':'sell'):'wait';
let ictSteps = `<div class='ictbox'><b>📚 ICT CONCEPTS - LADDER: Daily → H4 → H1 → M15</b>
<div class='ictstep ${d.bias.includes('WAIT')?'wait':'done'}'><b>1. LIQUIDITY SWEEP</b><br><span class='small'>${d.ict||'Waiting sweep'}</span></div>
<div class='ictstep ${d.bias.includes('WAIT')?'wait':'done'}'><b>2. M30 / H1 CHoCH</b><br><span class='small'>${d.reason||''}</span></div>
<div class='ictstep ${d.signal=='ENTER NOW'?'done':'wait'}'><b>3. M5 CHoCH + RETEST</b><br><span class='small'>${d.msnr||'Waiting retest'}</span></div>
<div class='ictstep ${d.signal=='ENTER NOW'?'done':'wait'}'><b>4. ZONE - OB / FVG / OCL / Hidden Zone</b><br><span class='small'>${d.msnr||''}</span></div>
<div class='ictstep ${d.signal=='ENTER NOW'?'done':'wait'}'><b>5. ENTER</b><br><span class='small'>${d.step||''} - CONF: ${d.conf||0}%</span></div></div>`;
document.getElementById('out').innerHTML=`<div class='card'>
<div class='big'>${d.pair}</div><div class='small'>Price: ${d.price}</div>
<div style='margin-top:10px'><span class='pill ${biasClass}'>BIAS ${biasTxt}</span> <span class='pill ${sigClass}'>SIGNAL ${sigTxt}</span></div><hr>
<div><b>TYPE:</b> ${d.type||'--'}</div><div><b>TRIGGER:</b> ${d.trigger||'--'}</div><div><b>REASON:</b> ${d.reason||''}</div><div><b>CONF:</b> ${d.conf||0}%</div><div><b>STEP:</b> ${d.step||''}</div>
${ictSteps}
<div class='ictbox'><b>📊 ORDER FLOW</b><br><span class='small'>${d.orderflow||''}<br>BUY needs Delta > 0 + CVD up + More Bids. SELL needs Delta < 0 + CVD down + More Asks.</span></div><hr>
<div><b>Entry:</b> ${d.min_entry||'--'} - ${d.max_entry||'--'} | <b>SL:</b> ${d.sl||'--'} | <b>TP1:</b> ${d.tp1||'--'} | <b>TP2:</b> ${d.tp2||'--'}</div>
<button class='mainbtn' onclick="load(cur)">CHECK SIGNAL NOW</button>
<div class='small' style='text-align:center;margin-top:8px'>TEST ORDER FLOW ONLY</div></div>`;
}
async function live(){
let r=await fetch('/api/prices');let d=await r.json();
let now=new Date().toLocaleTimeString();
document.getElementById('liveBtn').innerHTML=`● LIVE • ${cur} ${d[cur]||''} • Updated ${now}`;
}
btns();load(cur);live();
setInterval(()=>{load(cur);live();},5000);
</script></body></html>
"""

@app.route("/")
def home():
    return render_template_string(HTML)

@app.route("/api/signal")
def signal():
    pair = request.args.get("pair", "XAUUSD")
    return jsonify(analyze(pair))

@app.route("/api/all")
def all_signals():
    return jsonify(analyze_all())

@app.route("/api/prices")
def prices():
    return jsonify(get_all_prices())

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
