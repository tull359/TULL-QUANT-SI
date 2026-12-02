# TULL QUANT SI - main.py V4.4 FINAL
import os
from flask import Flask, jsonify, render_template_string
from brain import analyze, analyze_all
from price_feed import get_all_prices

app = Flask(__name__)

HTML = """
<!DOCTYPE html><html><head><meta name='viewport' content='width=device-width, initial-scale=1'>
<title>TULL QUANT SI</title><style>
body{background:#0a0a0a;color:#fff;font-family:Arial;padding:12px;margin:0}
.card{background:#111;border:1px solid #222;border-radius:12px;padding:14px;margin:10px 0}
.buy{color:#00e676}
.sell{color:#ff5252}
.wait{color:#ffb300}
button{padding:10px 14px;margin:4px;border-radius:8px;border:none;background:#222;color:#fff;font-size:14px;cursor:pointer}
button.active{background:#00e676;color:#000;font-weight:bold}
.big{font-size:28px;font-weight:bold;line-height:1.2}
.small{font-size:13px;color:#aaa;line-height:1.4}
</style></head><body>
<h2>TULL QUANT SI - V4.4</h2><p class='small'>CHoCH/BOS = Direction | Bias LOCKED | WAIT for Retest (1x SL Zone) | OCL/Hidden Zone = Entry</p>
<div id='btns'></div><div id='out'>Loading...</div>
<script>
let cur='XAUUSD';
const pairs=['XAUUSD','GBPUSD','EURUSD','GBPJPY','EURJPY','BTCUSD'];
function btns(){document.getElementById('btns').innerHTML=pairs.map(p=>`<button onclick="load('${p}')" class="${p==cur?'active':''}">${p}</button>`).join('')}
async function load(p){cur=p;btns();
let r=await fetch('/api/signal?pair='+p);let d=await r.json();
let c=d.signal=='ENTER NOW'?(d.bias=='BUY'?'buy':'sell'):'wait';
document.getElementById('out').innerHTML=`<div class='card'>
<div class='big ${c}'>${d.pair} - ${d.signal}</div>
<div>Price: ${d.price} | Bias: ${d.bias}</div>
<div>Type: ${d.type||'--'}</div><hr>
<div><b>ICT:</b> ${d.ict||''}</div><div><b>MSNR / OCL:</b> ${d.msnr||''}</div>
<div><b>OrderFlow:</b> ${d.orderflow||''}</div><div><b>Reason:</b> ${d.reason||''}</div><hr>
<div>Entry: ${d.min_entry||'--'} - ${d.max_entry||'--'} | SL: ${d.sl||'--'} | TP1: ${d.tp1||'--'} | TP2: ${d.tp2||'--'}</div>
<div class='small'>${d.step||''} - If it says WAIT FOR RETEST, WAIT 2-3 hours. Do not force trade.</div></div>`}
btns();load(cur);setInterval(()=>load(cur),30000);
</script></body></html>
"""

@app.route("/")
def home():
    return render_template_string(HTML)

@app.route("/api/signal")
def signal():
    from flask import request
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
