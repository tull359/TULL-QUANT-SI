# Tull SI - main.py V13.0 ALCHEMIST ONLY + BLINKING PRICE 2s
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
import brain
from trigger_tables import PAIRS

app = FastAPI(title="Tull SI")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/api/health")
def health():
    return {"status": "ok", "app": "Tull SI V13.0 Alchemist Only"}

@app.get("/api/price")
def api_price(pair: str = "XAUUSD"):
    # FAST LIGHT endpoint for blinking price - every 2s
    p = pair.upper()
    if p not in PAIRS: p = "XAUUSD"
    price, src = brain.get_spot_price(p)
    return {"pair": p, "price": round(price, 2), "price_source": src}

@app.get("/api/analyze")
def api_analyze(pair: str = "XAUUSD"):
    p = pair.upper()
    if p not in PAIRS: p = "XAUUSD"
    return brain.analyze(p)

@app.get("/api/all")
def api_all():
    out = {}
    for p in PAIRS:
        try: out[p] = brain.analyze(p)
        except Exception as e: out[p] = {"pair": p, "signal": "WAIT", "reason": f"Error: {e}", "price": 0}
    return out

@app.get("/api/backtest")
def api_backtest(pair: str = "XAUUSD"):
    p = pair.upper()
    if p not in PAIRS: p = "XAUUSD"
    return brain.backtest_best(p, lookback=100)

@app.get("/api/news")
def api_news():
    return {"news": [{"time": "2026-12-04 13:30 UTC", "event": "NFP / Jobs", "impact": "HIGH", "pairs": "XAUUSD, BTCUSD"}, {"time": "2026-12-04 15:00 UTC", "event": "ISM Services", "impact": "MEDIUM", "pairs": "XAUUSD"}, {"time": "2026-12-10 13:30 UTC", "event": "CPI Inflation", "impact": "HIGH", "pairs": "XAUUSD, BTCUSD"}], "rule": "No trade 30 mins before / after HIGH news"}

@app.get("/api/ask")
def api_ask(q: str = Query("")):
    ql = q.lower()
    if "alchemist" in ql or "sbr" in ql or "rbs" in ql or "3rd" in ql or "ocl" in ql or "bos" in ql:
        d = brain.analyze("XAUUSD")
        return {"answer": f"ALCHEMIST V13.0 NO ICT: Conf {d.get('alchemist_conf',0)}/7. SBR = Support becomes Resistance, RBS = Resistance becomes Support. BOS = Break of Structure. 3rd Tap = trendline touches 2x, entry on 3rd. Strong OB = Engulf + Sweep + Vol. OCL = High Vol candle close. Details: {d.get('alchemist','')}"}
    if "price" in ql:
        d = brain.analyze("XAUUSD"); b = brain.analyze("BTCUSD")
        return {"answer": f"GOLD {d.get('price')} ({d.get('price_source')}) | BTC {b.get('price')} ({b.get('price_source')}). V13.0 uses GoldPrice + Binance, NOT Yahoo."}
    if "backtest" in ql:
        bt = brain.backtest_best("XAUUSD", lookback=100)
        return {"answer": f"Backtest V13.0 Alchemist: {bt['total_trades']} trades, {bt['wins']} wins, Win Rate {bt['win_rate']}%. TP 8 / SL 4 MAJOR, TP 4 / SL 2 MINOR."}
    if "gold" in ql or "xau" in ql:
        d = brain.analyze("XAUUSD")
        return {"answer": f"GOLD Price {d.get('price')} ({d.get('price_source')}) - {d.get('signal')} Conf {d.get('conf')}% Alchemist Conf {d.get('alchemist_conf',0)}/7. MAJOR: {d.get('major',{}).get('signal')} @ {d.get('major',{}).get('entry')} | MINOR: {d.get('minor',{}).get('signal')} @ {d.get('minor',{}).get('entry')}."}
    if "btc" in ql:
        d = brain.analyze("BTCUSD")
        return {"answer": f"BTC Price {d.get('price')} ({d.get('price_source')}) - {d.get('signal')} Conf {d.get('conf')}%. MAJOR: {d.get('major',{}).get('signal')} @ {d.get('major',{}).get('entry')} | MINOR: {d.get('minor',{}).get('signal')} @ {d.get('minor',{}).get('entry')}."}
    return {"answer": "Ask me: GOLD? BTC? PRICE? ALCHEMIST? BOS? Backtest? V13.0 = Alchemist ONLY, NO ICT."}

@app.get("/", response_class=HTMLResponse)
def home():
    return """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tull SI - ALCHEMIST ONLY V13.0</title>
<style>
*{box-sizing:border-box} body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial;background:#0b0e14;color:#e8ecf1}
.top{padding:14px 16px;display:flex;justify-content:space-between;align-items:center;background:#11151f;border-bottom:1px solid #222a3a;position:sticky;top:0;z-index:10}
.top b{font-size:20px} .top b span{color:#f5c518}
.pill{font-size:12px;background:#1a2233;border:1px solid #2a3550;padding:6px 10px;border-radius:999px}
.wrap{max-width:1100px;margin:0 auto;padding:14px}
.tabs{display:flex;gap:8px;margin:8px 0 14px} .tab{flex:1;text-align:center;padding:12px;border-radius:12px;background:#161c2a;border:1px solid #2a3550;cursor:pointer;font-weight:700}
.tab.active{background:#f5c518;color:#111;border-color:#f5c518}
.card{background:#131824;border:1px solid #222a3a;border-radius:16px;padding:16px;margin-bottom:14px}
.card.major{border:2px solid #f5c518} .card.minor{border:2px solid #2fe07a}
.big{font-size:42px;font-weight:900;line-height:1;transition:color .3s} .mut{color:#9aa7bd;font-size:13px}
.grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-top:12px}
.box{background:#0f1420;border:1px solid #222a3a;border-radius:12px;padding:12px} .box b{font-size:12px;color:#9aa7bd} .box div{font-size:18px;font-weight:800;margin-top:4px}
.sig{padding:10px 12px;border-radius:12px;font-weight:900;text-align:center;margin:10px 0}
.buy{background:#0f2a1a;color:#2fe07a;border:1px solid #1f5a38} .sell{background:#2a1212;color:#ff6b6b;border:1px solid #5a2222} .wait{background:#1a1a1a;color:#f5c518;border:1px solid #4a3d10}
.btn{width:100%;padding:13px;border:0;border-radius:12px;background:#f5c518;font-weight:900;font-size:16px;cursor:pointer;color:#111}
.btn2{padding:10px 14px;border-radius:10px;background:#1a2233;color:#fff;border:1px solid #2a3550;cursor:pointer;font-weight:700}
input{width:100%;padding:12px;border-radius:12px;border:1px solid #2a3550;background:#0f1420;color:#fff;font-size:15px}
pre{white-space:pre-wrap;font-family:inherit;font-size:14px;line-height:1.5;margin:0}
.kv{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px dashed #222a3a;font-size:14px}
.kv b{color:#f5c518}
.badge{display:inline-block;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:800}
.badge-major{background:#f5c518;color:#111} .badge-minor{background:#0f2a1a;color:#2fe07a;border:1px solid #2fe07a}
/* BLINKING GREEN DOT - BACK */
.live-dot{width:12px;height:12px;background:#2fe07a;border-radius:50%;display:inline-block;animation:blink 1s infinite;box-shadow:0 0 10px #2fe07a}
@keyframes blink{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.3;transform:scale(.7)}}
.price-up{color:#2fe07a !important} .price-down{color:#ff6b6b !important}
@media(max-width:700px){.grid{grid-template-columns:1fr 1fr} .big{font-size:34px}}
</style>
</head>
<body>
<div class="top"><b>Tull SI <span>ALCHEMIST V13.0</span></b><div class="pill" id="clock">Kampala --:--</div></div>
<div class="wrap">
<div class="tabs">
<div class="tab active" id="tabXAU" onclick="setPair('XAUUSD')">🥇 GOLD<br><small>XAUUSD</small></div>
<div class="tab" id="tabBTC" onclick="setPair('BTCUSD')">₿ BTC<br><small>BTCUSD</small></div>
</div>
<div class="card"><div style="display:flex;justify-content:space-between"><div><div class="mut" id="pairLabel">GOLD • XAUUSD • <span class="live-dot"></span> LIVE</div><div class="big" id="price">--</div><div class="mut" id="priceSource">Source --</div><div class="mut" id="bias">Bias -- • Conf --%</div></div><div style="text-align:right"><div class="mut">ACTIVE MODE</div><div id="activeMode" style="font-weight:900">--</div><div class="mut" id="step">GET READY</div><div class="mut" id="alch">Alchemist Conf --/7</div></div></div><div id="sigBox" class="sig wait">WAIT</div></div>
<div class="card major"><div><span class="badge badge-major">🟢 MAJOR SIGNAL</span> <span class="mut">Alchemist M5 • BOS + SBR/RBS + Candle • SL 4 / TP 8 • NO ICT</span></div>
<div id="majorSig" class="sig wait" style="margin-top:10px">WAIT</div>
<div class="grid"><div class="box"><b>ENTRY ZONE</b><div id="majorEntry">--</div></div><div class="box"><b>STOP LOSS</b><div id="majorSL" style="color:#ff6b6b">--</div></div><div class="box"><b>TP1 / TP2 / TP3</b><div id="majorTP" style="color:#2fe07a">--</div></div></div>
<div style="margin-top:10px"><b>TRIGGER</b><div id="majorTrigger" class="mut">--</div></div><pre id="majorReason" style="margin-top:8px">--</pre></div>
<div class="card minor"><div><span class="badge badge-minor">⚡ MINOR SCALP</span> <span class="mut">Alchemist M1 • BOS + SBR/RBS + Candle • SL 2 / TP 4 • NO ICT</span></div>
<div id="minorSig" class="sig wait" style="margin-top:10px">WAIT</div>
<div class="grid"><div class="box"><b>ENTRY ZONE</b><div id="minorEntry">--</div></div><div class="box"><b>STOP LOSS</b><div id="minorSL" style="color:#ff6b6b">--</div></div><div class="box"><b>TP1 / TP2 / TP3</b><div id="minorTP" style="color:#2fe07a">--</div></div></div>
<div style="margin-top:10px"><b>TRIGGER</b><div id="minorTrigger" class="mut">--</div></div><pre id="minorReason" style="margin-top:8px">--</pre></div>
<div class="card"><b>📊 WHY? ALCHEMIST ONLY - NO ICT</b><pre id="reason" style="margin-top:8px">Loading...</pre>
<div class="box" style="margin-top:10px"><b>ALCHEMIST DETAILS</b><div id="alchemist" style="font-size:13px;font-weight:400;line-height:1.4">--</div></div></div>
<div class="card"><b>📈 TradingView Chart - <span id="chartPair">OANDA:XAUUSD</span></b>
<div style="height:420px;margin-top:10px"><iframe id="tvChart" src="https://s.tradingview.com/widgetembed/?frameElementId=tradingview&symbol=OANDA%3AXAUUSD&interval=5&hidesidetoolbar=1&symboledit=1&saveimage=1&toolbarbg=f1f3f6&studies=[]&theme=dark&style=1&timezone=Africa%2FNairobi&withdateranges=1&hidevolume=0&allow_symbol_change=1" style="width:100%;height:100%;border:0;border-radius:12px"></iframe></div>
<div class="mut" style="margin-top:6px">Top price = Real Spot - GOLD GoldPrice.org, BTC Binance. Blinks every 2s.</div></div>
<div class="card"><b>🧪 BACKTEST V13.0 Alchemist</b>
<div style="display:flex;gap:8px;margin:10px 0"><button class="btn2" onclick="loadBacktest()">Run Backtest</button></div>
<div id="backtest" class="mut">Click Run Backtest.</div></div>
<div class="card"><b>📰 NewsIQ</b><div id="news" class="mut" style="margin-top:8px">Loading news...</div></div>
<div class="card"><b>🤖 Ask Tull SI</b>
<div style="display:flex;gap:8px;margin-top:10px"><input id="q" placeholder="Ask: ALCHEMIST? PRICE?"><button class="btn2" onclick="ask()">Ask</button></div>
<div id="askAns" class="mut" style="margin-top:10px">Try: "ALCHEMIST?"</div></div>
<button class="btn" onclick="refresh()">🔄 REFRESH SIGNAL</button>
<div class="mut" style="text-align:center;margin-top:10px">Tull SI V13.0 • ALCHEMIST ONLY • NO ICT • SBR/RBS + BOS + OCL + 3rd Tap + Strong OB + Candle • Not financial advice</div>
</div>
<script>
let pair='XAUUSD';
let lastPrice=0;
function setPair(p){pair=p;lastPrice=0;document.getElementById('tabXAU').classList.toggle('active',p==='XAUUSD');document.getElementById('tabBTC').classList.toggle('active',p==='BTCUSD');document.getElementById('chartPair').innerText=p==='XAUUSD'?'OANDA:XAUUSD':'BINANCE:BTCUSD';document.getElementById('tvChart').src=p==='XAUUSD'?'https://s.tradingview.com/widgetembed/?frameElementId=tradingview&symbol=OANDA%3AXAUUSD&interval=5&hidesidetoolbar=1&symboledit=1&saveimage=1&toolbarbg=f1f3f6&studies=[]&theme=dark&style=1&timezone=Africa%2FNairobi&withdateranges=1&hidevolume=0&allow_symbol_change=1':'https://s.tradingview.com/widgetembed/?frameElementId=tradingview&symbol=BINANCE%3ABTCUSD&interval=5&hidesidetoolbar=1&symboledit=1&saveimage=1&toolbarbg=f1f3f6&studies=[]&theme=dark&style=1&timezone=Africa%2FNairobi&withdateranges=1&hidevolume=0&allow_symbol_change=1';refresh();}
function setSig(el, sig){el.innerText=sig||'WAIT'; el.className='sig '+(sig&&sig.includes('BUY')?'buy':sig&&sig.includes('SELL')?'sell':'wait');}
// FAST PRICE - EVERY 2 SECONDS + BLINK + FLASH
async function refreshPrice(){
  try{
    const r=await fetch('/api/price?pair='+pair); const d=await r.json();
    const el=document.getElementById('price');
    const newPrice=d.price;
    if(lastPrice!==0 && newPrice!==lastPrice){
      el.classList.remove('price-up','price-down');
      void el.offsetWidth;
      el.classList.add(newPrice>lastPrice?'price-up':'price-down');
      setTimeout(()=>el.classList.remove('price-up','price-down'),800);
    }
    el.innerText=newPrice ?? '--';
    document.getElementById('priceSource').innerText='Source: '+(d.price_source||'--')+' • LIVE ●';
    lastPrice=newPrice;
  }catch(e){}
}
async function refresh(){
  try{
    const r=await fetch('/api/analyze?pair='+pair); const d=await r.json();
    document.getElementById('pairLabel').innerHTML=(pair==='XAUUSD'?'GOLD • XAUUSD':'BITCOIN • BTCUSD')+' • <span class="live-dot"></span> LIVE';
    document.getElementById('bias').innerText='Bias '+(d.bias||'--')+' • Conf '+(d.conf||0)+'%';
    document.getElementById('activeMode').innerText=d.active_mode||'--';
    document.getElementById('alch').innerText='Alchemist Conf '+(d.alchemist_conf ?? '--')+'/7';
    document.getElementById('step').innerText=d.step||'--';
    setSig(document.getElementById('sigBox'), d.signal);
    const maj=d.major||{}; const mino=d.minor||{};
    setSig(document.getElementById('majorSig'), maj.signal);
    document.getElementById('majorEntry').innerText=maj.entry ?? '--';
    document.getElementById('majorSL').innerText=maj.sl ?? '--';
    document.getElementById('majorTP').innerText=(maj.tp1??'--')+' / '+(maj.tp2??'--')+' / '+(maj.tp3??'--');
    document.getElementById('majorTrigger').innerText=maj.trigger||'--';
    document.getElementById('majorReason').innerText=maj.reason||'--';
    setSig(document.getElementById('minorSig'), mino.signal);
    document.getElementById('minorEntry').innerText=mino.entry ?? '--';
    document.getElementById('minorSL').innerText=mino.sl ?? '--';
    document.getElementById('minorTP').innerText=(mino.tp1??'--')+' / '+(mino.tp2??'--')+' / '+(mino.tp3??'--');
    document.getElementById('minorTrigger').innerText=mino.trigger||'--';
    document.getElementById('minorReason').innerText=mino.reason||'--';
    document.getElementById('reason').innerText=d.reason||'--';
    document.getElementById('alchemist').innerText=d.alchemist||'--';
  }catch(e){document.getElementById('reason').innerText='Error loading: '+e}
}
async function loadBacktest(){document.getElementById('backtest').innerText='Running...';const r=await fetch('/api/backtest?pair='+pair);const d=await r.json();document.getElementById('backtest').innerHTML='<b>'+d.pair+' - '+d.total_trades+' trades • '+d.wins+' wins • '+d.losses+' losses • Win Rate '+d.win_rate+'%</b><br>'+d.note+'<br><br>'+(d.trades||[]).map(t=>t.time+' - '+t.dir+' @ '+t.entry+' = '+t.result+' ('+t.zone+')').join('<br>');}
async function ask(){const q=document.getElementById('q').value;if(!q) return;document.getElementById('askAns').innerText='Thinking...';const r=await fetch('/api/ask?q='+encodeURIComponent(q));const d=await r.json();document.getElementById('askAns').innerText=d.answer;}
async function loadNews(){try{const r=await fetch('/api/news');const d=await r.json();document.getElementById('news').innerHTML=d.news.map(n=>'<div class="kv"><span>'+n.time+' - '+n.event+'</span><b>'+n.impact+'</b></div>').join('')+'<div style="margin-top:8px">'+d.rule+'</div>'}catch(e){}}
function tick(){const n=new Date(new Date().toLocaleString('en-US',{timeZone:'Africa/Kampala'}));document.getElementById('clock').innerText='Kampala '+String(n.getHours()).padStart(2,'0')+':'+String(n.getMinutes()).padStart(2,'0');}
setInterval(tick,1000);tick();refresh();refreshPrice();loadNews();
// PRICE every 2s, SIGNAL every 15s
setInterval(refreshPrice,2000);
setInterval(refresh,15000);
</script>
</body>
</html>
    """

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
