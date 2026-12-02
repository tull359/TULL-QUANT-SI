# TULL QUANT SI - main.py - LOGO TOP + NO CHART + DOT PULSE + FOOTPRINT
import os
from flask import Flask, jsonify, render_template_string, request, send_from_directory
from brain import analyze, analyze_all
from price_feed import get_all_prices
app = Flask(__name__)
HTML = """
<!DOCTYPE html><html><head><meta name='viewport' content='width=device-width, initial-scale=1'>
<title>TULL QUANT SI</title><style>
*{box-sizing:border-box}
body{background:#fff;color:#111;font-family:Arial;padding:0;margin:0;padding-bottom:80px}
.top{text-align:center;padding:0 0 4px}
.logo-banner{width:100%;height:140px;overflow:hidden;background:#000}
.logo-banner img{width:100%;height:140px;object-fit:cover;display:block}
.pair{font-size:36px;font-weight:900;margin-top:12px}
.price{color:#00a344;font-size:16px;margin-top:6px;font-weight:500}
.live{color:#00c853;font-size:14px;margin-top:6px;font-weight:500}
.live-dot{display:inline-block;width:12px;height:12px;background:#00e676;border-radius:50%;box-shadow:0 0 8px #00e676}
.live-dot.pulse{animation:pulse 0.6s ease}
@keyframes pulse{0%{transform:scale(1)}50%{transform:scale(1.8);opacity:0.5}100%{transform:scale(1)}}
.boxes{display:flex;gap:10px;padding:14px}
.box{flex:1;background:#f2f2f2;border-radius:12px;padding:14px 10px;text-align:center;font-size:16px}
.box b{font-size:19px}
.content{padding:10px 18px;line-height:1.7;font-size:15px}
.orderbox{border:1px solid #ddd;border-radius:12px;padding:14px;margin:14px 18px;line-height:1.6}
.levels{padding:6px 18px;font-size:15px;line-height:1.7}
.mainbtn{margin:16px 18px 4px;background:#111;color:#fff;border:none;border-radius:12px;padding:16px;width:calc(100% - 36px);font-weight:bold;font-size:14px}
.pairbtns{display:flex;flex-wrap:wrap;justify-content:center;gap:6px;padding:8px}
.pairbtns button{padding:8px 12px;border-radius:20px;border:1px solid #ddd;background:#fff;font-size:12px}
.pairbtns button.active{background:#111;color:#fff}
.bottom{position:fixed;bottom:10px;left:12px;right:12px;background:#111;color:#fff;border-radius:25px;display:flex;justify-content:space-around;padding:13px 6px;font-size:13px}
.small{font-size:13px;color:#666;text-align:center;margin-top:8px}
</style></head><body>
<div class='top'>
<div class='logo-banner'><img src='/logo.png' onerror="this.style.display='none'"></div>
<div class='pair' id='pairTitle'>XAUUSD</div>
<div class='price' id='priceTop'>Price: --</div>
<div class='live'><span class='live-dot' id='liveDot'></span> LIVE • Updated <span id='liveTime'>--</span></div>
</div>
<div class='pairbtns' id='btns'></div>
<div class='boxes'><div class='box'>BIAS <b id='biasBox'>--</b></div><div class='box'>SIGNAL <b id='sigBox'>--</b></div></div>
<div class='content' id='out'>Loading...</div>
<div class='orderbox' id='orderBox'>Loading Order Flow...</div>
<div class='orderbox' id='footBox' style='background:#0a0a0a;color:#fff'>Loading Footprint...</div>
<div class='levels' id='levels'>--</div>
<button class='mainbtn' onclick="load(cur)">CHECK SIGNAL NOW</button>
<div class='small'>TEST ORDER FLOW ONLY</div>
<div class='bottom'><span>🏠 Home</span><span>⚡ Auto</span><span>⬆️ Plan</span><span>📋 Plan</span><span>⚙️ Strategy</span></div>
<script>
let cur='XAUUSD';
const pairs=['XAUUSD','GBPUSD','EURUSD','GBPJPY','EURJPY','BTCUSD'];
function btns(){document.getElementById('btns').innerHTML=pairs.map(p=>`<button onclick="load('${p}')" class="${p==cur?'active':''}">${p}</button>`).join('')}
async function load(p){
cur=p;btns();
let r=await fetch('/api/signal?pair='+p);let d=await r.json();
let now=new Date().toLocaleTimeString();
document.getElementById('pairTitle').innerText=d.pair;
document.getElementById('priceTop').innerText='Price: '+d.price;
document.getElementById('liveTime').innerText=now;
let dot=document.getElementById('liveDot');dot.classList.remove('pulse');void dot.offsetWidth;dot.classList.add('pulse');
document.getElementById('biasBox').innerText=d.bias_display||d.bias;
document.getElementById('sigBox').innerText=d.signal_display||d.signal;
document.getElementById('out').innerHTML=`<b>TYPE:</b> ${d.type||'--'}<br><b>TRIGGER:</b> ${d.trigger_display||d.trigger||'--'}<br><b>REASON:</b> ${d.reason||''}<br><b>CONF:</b> ${d.conf||0}%<br><b>STEP:</b> ${d.step||''}<br><b>ICT:</b> ${d.ict||''}<br><b>MSNR:</b> ${d.msnr_display||d.msnr||''}`;
document.getElementById('orderBox').innerHTML=`<b>📊 ORDER FLOW - CONFIRMATION</b><br><b>Delta / CVD / Book:</b> ${d.orderflow_status||'CONFIRMED ✅'}<br><span style='font-size:13px;color:#555'>Delta=${d.delta||'0.00'} CVD=${d.cvd||'0.00'} Imb=${d.imb||'1.00'}<br>BUY needs Delta > 0 + CVD up + More Bids. SELL needs Delta < 0 + CVD down + More Asks. If NO, we show WAIT even if ICT found.</span>`;
let foot=d.footprint||[];
let fhtml=`<b style='color:#fff'>🔥 FOOTPRINT + HEATMAP - TakeProfit Style</b><br><div style='font-size:12px;line-height:1.4'>`;
foot.slice().reverse().forEach(f=>{
let bg=f.color=='buy'?'#0a7a2e':f.color=='sell'?'#a31212':'#333';
let w=Math.min(100, f.vol/5+30);
fhtml+=`<div style='display:flex;justify-content:space-between;background:${bg};margin:2px 0;padding:4px 8px;border-radius:4px;width:${w}%'><span>${f.price}</span><span>🟢 ${f.buy} | 🔴 ${f.sell}</span></div>`;
});
fhtml+=`</div><span style='font-size:11px;color:#aaa'>Green = Buyers | Red = Sellers | Wide = Big Volume / Wall</span>`;
document.getElementById('footBox').innerHTML=fhtml;
document.getElementById('levels').innerHTML=`Entry: ${d.min_entry||'--'} - ${d.max_entry||'--'} | SL: ${d.sl||'--'} | TP1: ${d.tp1||'--'} | TP2: ${d.tp2||'--'}`;
}
btns();load(cur);
setInterval(()=>{load(cur);},5000);
</script></body></html>
"""
@app.route("/")
def home():
    return render_template_string(HTML)
@app.route("/logo.png")
def logo():
    return send_from_directory(".", "logo.png")
@app.route("/api/signal")
def signal():
    return jsonify(analyze(request.args.get("pair", "XAUUSD")))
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
