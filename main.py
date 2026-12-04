# Tull SI - main.py V13.8.3 - FULL FILE - PASTE ALL - SCROLL FIX
# FIX: Page was hard to scroll because signal-box had touch-action:none + body user-select:none + long-press preventDefault
# NEW: touch-action: pan-y everywhere, long-press only fires if you HOLD still, swipe = scroll
# KEPT: V13.8.2 Crash-Proof + WHY THIS ZONE + NEXT ZONES + NO StaticFiles
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, FileResponse
import os
app = FastAPI(title="Tull SI")
try:
    import brain
    BRAIN_OK = True
    BRAIN_ERROR = ""
except Exception as e:
    brain = None
    BRAIN_OK = False
    BRAIN_ERROR = str(e)
    print(f"BRAIN LOAD FAILED: {e}")
try:
    from trigger_tables import PAIRS
except Exception as e:
    PAIRS = ["XAUUSD", "BTCUSD"]
    print(f"PAIRS LOAD FAILED: {e}")
LOGO_FILE = "static/856c0fad-11e6-dd5c-c99b-034800609391.webp"
@app.get("/logo.png")
def logo():
    if os.path.exists(LOGO_FILE):
        return FileResponse(LOGO_FILE, media_type="image/webp")
    return {"error": "Logo not found - check static folder"}
@app.get("/api/health")
def health():
    return {"status": "ok", "app": "Tull SI V13.8.3 Scroll Fix", "brain_ok": BRAIN_OK, "brain_error": BRAIN_ERROR, "logo_exists": os.path.exists(LOGO_FILE)}
@app.get("/api/price")
def api_price(pair: str = "XAUUSD"):
    p = pair.upper()
    if p not in PAIRS: p = "XAUUSD"
    if not BRAIN_OK:
        return {"pair": p, "price": 0, "price_source": f"Brain failed: {BRAIN_ERROR}"}
    try:
        price, src = brain.get_spot_price(p)
        return {"pair": p, "price": round(price, 2), "price_source": src}
    except Exception as e:
        return {"pair": p, "price": 0, "price_source": f"Error: {e}"}
@app.get("/api/analyze")
def api_analyze(pair: str = "XAUUSD"):
    p = pair.upper()
    if p not in PAIRS: p = "XAUUSD"
    if not BRAIN_OK:
        return {"pair": p, "price": 0, "signal": "WAIT", "reason": f"Brain failed to load: {BRAIN_ERROR}", "conf": 0, "bias": "NEUTRAL", "next_zones": [], "reason_short": "Brain error", "reason_parts": [BRAIN_ERROR], "alchemist": BRAIN_ERROR, "active_mode": "ERROR", "alchemist_conf": 0, "news": "No News"}
    try:
        return brain.analyze(p)
    except Exception as e:
        return {"pair": p, "price": 0, "signal": "WAIT", "reason": f"Analyze error: {e}", "conf": 0, "bias": "NEUTRAL", "next_zones": [], "reason_short": "Analyze error", "reason_parts": [str(e)], "alchemist": str(e), "active_mode": "ERROR", "alchemist_conf": 0, "news": "No News"}
@app.get("/api/all")
def api_all():
    out = {}
    for p in PAIRS:
        try: out[p] = brain.analyze(p) if BRAIN_OK else {"pair": p, "signal": "WAIT", "reason": BRAIN_ERROR}
        except Exception as e: out[p] = {"pair": p, "signal": "WAIT", "reason": f"Error: {e}", "price": 0}
    return out
@app.get("/api/backtest")
def api_backtest(pair: str = "XAUUSD"):
    p = pair.upper()
    if p not in PAIRS: p = "XAUUSD"
    if not BRAIN_OK:
        return {"pair": p, "total_trades": 0, "wins": 0, "losses": 0, "win_rate": 0, "note": f"Brain failed: {BRAIN_ERROR}"}
    try: return brain.backtest_best(p, lookback=100)
    except Exception as e: return {"pair": p, "total_trades": 0, "wins": 0, "losses": 0, "win_rate": 0, "note": f"Error: {e}"}
@app.get("/api/news")
def api_news():
    return {"news": [
        {"time": "2026-12-04 13:30 UTC (16:30 Kampala)", "event": "NFP / Jobs", "impact": "HIGH", "pairs": "XAUUSD, BTCUSD", "signal": "30 mins before = 16:00 Kampala - NEWS POWER +10%"},
        {"time": "2026-12-10 13:30 UTC (16:30 Kampala)", "event": "CPI Inflation", "impact": "HIGH", "pairs": "XAUUSD, BTCUSD", "signal": "30 mins before = 16:00 Kampala - NEWS POWER +10%"},
        {"time": "2026-12-17 19:00 UTC (22:00 Kampala)", "event": "FOMC / Fed Rate", "impact": "HIGH", "pairs": "XAUUSD, BTCUSD", "signal": "30 mins before = 21:30 Kampala - NEWS POWER +10%"},
    ], "rule": "V13.8.3: News = 30 mins BEFORE only. News Power +10%. Next Zones + WHY."}
@app.get("/api/ask")
def api_ask(q: str = Query("")):
    ql = q.lower()
    if not BRAIN_OK:
        return {"answer": f"Brain failed to load: {BRAIN_ERROR}."}
    if "zone" in ql or "next" in ql or "entry" in ql or "why" in ql:
        d = brain.analyze("XAUUSD")
        zones = d.get("next_zones", [])
        txt = " | ".join([f"{z['label']}: {z['price']} ({z['type']}) - WHY: {z.get('reason','')}" for z in zones]) if zones else "No zones yet"
        return {"answer": f"WHY THIS ZONE? {d.get('reason_short','')} - NEXT ZONES: Price {d.get('price')} - {txt}."}
    if "alchemist" in ql or "sbr" in ql or "bos" in ql or "fvg" in ql or "ocl" in ql:
        d = brain.analyze("XAUUSD")
        return {"answer": f"ALCHEMIST V13.8.3: Conf {d.get('alchemist_conf',0)}/7. WHY: {d.get('reason_short','')} - {d.get('alchemist','')}"}
    if "gold" in ql or "xau" in ql:
        d = brain.analyze("XAUUSD")
        return {"answer": f"GOLD {d.get('price')} - {d.get('signal')} Conf {d.get('conf')}% - WHY: {d.get('reason_short','')}"}
    if "btc" in ql:
        d = brain.analyze("BTCUSD")
        return {"answer": f"BTC {d.get('price')} - {d.get('signal')} Conf {d.get('conf')}% - WHY: {d.get('reason_short','')}"}
    return {"answer": "Ask me: WHY? ZONES? GOLD? BTC? ALCHEMIST?"}
@app.get("/", response_class=HTMLResponse)
def home():
    return """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Tull SI - ALCHEMIST V13.8.3</title>
<style>
/* SCROLL FIX V13.8.3 - touch-action pan-y everywhere, no touch-action:none */
*{-webkit-tap-highlight-color:transparent}
html{scroll-behavior:smooth}
body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial;background:#0b0e14;color:#e8ecf1;overscroll-behavior-y:auto;touch-action:pan-y;-webkit-overflow-scrolling:touch;overflow-y:auto}
.top{padding:12px 16px;display:flex;justify-content:space-between;align-items:center;background:#11151f;border-bottom:1px solid #222a3a;position:sticky;top:0;z-index:10}
.top-left{display:flex;align-items:center;gap:10px} .logo-img{width:46px;height:46px;border-radius:50%;object-fit:cover;border:2px solid #f5c518;flex-shrink:0}
.top b{font-size:18px} .top b span{color:#f5c518} .sub{font-size:11px;color:#9aa7bd} .pill{font-size:12px;background:#1a2233;border:1px solid #2a3550;padding:6px 10px;border-radius:999px}
.wrap{max-width:700px;margin:0 auto;padding:14px;padding-bottom:40px} .tabs{display:flex;gap:8px;margin:8px 0 14px} .tab{flex:1;text-align:center;padding:12px;border-radius:12px;background:#161c2a;border:1px solid #2a3550;cursor:pointer;font-weight:700} .tab.active{background:#f5c518;color:#111;border-color:#f5c518}
.card{background:#131824;border:1px solid #222a3a;border-radius:16px;padding:16px;margin-bottom:14px;touch-action:pan-y} .card.news-active{border:2px solid #ff6b6b;background:#2a1212}
.big{font-size:42px;font-weight:900;line-height:1} .mut{color:#9aa7bd;font-size:13px} .sig{padding:14px 12px;border-radius:12px;font-weight:900;text-align:center;margin:10px 0;font-size:22px;touch-action:pan-y;user-select:none;-webkit-user-select:none} .buy{background:#0f2a1a;color:#2fe07a;border:1px solid #1f5a38} .sell{background:#2a1212;color:#ff6b6b;border:1px solid #5a2222} .wait{background:#1a1a1a;color:#f5c518;border:1px solid #4a3d10}
.btn{width:100%;padding:13px;border:0;border-radius:12px;background:#f5c518;font-weight:900;font-size:16px;cursor:pointer;color:#111;touch-action:manipulation} .btn2{padding:10px 14px;border-radius:10px;background:#1a2233;color:#fff;border:1px solid #2a3550;cursor:pointer;font-weight:700;touch-action:manipulation} input{width:100%;padding:12px;border-radius:12px;border:1px solid #2a3550;background:#0f1420;color:#fff;font-size:15px} pre{white-space:pre-wrap;font-family:inherit;font-size:14px;line-height:1.5;margin:0} .kv{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px dashed #222a3a;font-size:14px} .kv b{color:#f5c518}
.live-dot{width:12px;height:12px;background:#2fe07a;border-radius:50%;display:inline-block;animation:blink 1s infinite} @keyframes blink{0%,100%{opacity:1}50%{opacity:.3}}
.price-up{color:#2fe07a !important} .price-down{color:#ff6b6b !important} .signal-box{background:#161c2a;border:2px solid #2a3550;border-radius:20px;padding:0;overflow:hidden;touch-action:pan-y} .signal-box.buy-border{border-color:#2fe07a} .signal-box.sell-border{border-color:#ff6b6b} .signal-header{padding:16px 16px 0;display:flex;justify-content:space-between;align-items:center} .signal-row{display:flex;justify-content:space-between;align-items:center;padding:14px 16px;border-bottom:1px solid #222a3a;font-size:17px} .signal-row:last-child{border-bottom:none} .signal-row span{color:#9aa7bd} .signal-row b{font-size:19px}
.zone-row{display:flex;justify-content:space-between;align-items:center;padding:12px;border-radius:12px;margin-top:8px;border:1px solid #2a3550;background:#0f1420} .zone-row.buy{border-color:#1f5a38} .zone-row.sell{border-color:#5a2222}
.overlay{position:fixed;inset:0;background:rgba(0,0,0,.7);backdrop-filter:blur(4px);display:none;z-index:100;align-items:center;justify-content:center;padding:20px;touch-action:pan-y} .overlay.show{display:flex} .popup{background:#1a1f2e;border:1px solid #2a3550;border-radius:20px;width:100%;max-width:360px;padding:16px} .reactions{display:flex;justify-content:space-between;background:#0f1420;border-radius:999px;padding:10px 14px;margin-bottom:14px;font-size:26px} .reactions span{cursor:pointer} .menu-item{display:flex;justify-content:space-between;align-items:center;padding:14px 10px;border-bottom:1px solid #222a3a;cursor:pointer;font-size:16px} .menu-item.delete{color:#ff6b6b} .toast{position:fixed;bottom:30px;left:50%;transform:translateX(-50%);background:#f5c518;color:#111;padding:10px 18px;border-radius:999px;font-weight:800;font-size:14px;display:none;z-index:200} .toast.show{display:block}
iframe{touch-action:pan-y}
</style>
</head>
<body>
<div class="top"><div class="top-left"><img src="/logo.png" class="logo-img" onerror="this.style.display='none'"><div><b>Tull SI <span>ALCHEMIST V13.8.3</span></b><div class="sub">Aura trades 🐐 • TULL QUANT SI</div></div></div><div class="pill" id="clock">Kampala --:--</div></div>
<div class="wrap">
<div class="tabs"><div class="tab active" id="tabXAU" onclick="setPair('XAUUSD')">🥇 GOLD<br><small>XAUUSD</small></div><div class="tab" id="tabBTC" onclick="setPair('BTCUSD')">₿ BTC<br><small>BTCUSD</small></div></div>
<div class="card" id="newsCard"><b>📰 NEWS SIGNAL - 30 MINS BEFORE ONLY + NEWS POWER +10%</b><div id="newsBanner" class="mut" style="margin-top:6px">No News - Waiting 30 min before next news</div></div>
<div class="signal-box" id="signalBox">
  <div class="signal-header"><div><div class="mut" id="pairLabel">GOLD • XAUUSD • <span class="live-dot"></span> LIVE</div><div class="big" id="price">--</div><div class="mut" id="priceSource">Source --</div><div class="mut" id="bias">Bias -- • Conf --%</div></div><div style="text-align:right"><div class="mut">ACTIVE MODE</div><div id="activeMode" style="font-weight:900">--</div><div class="mut" id="step">GET READY</div><div class="mut" id="alch">Alchemist Conf --/7</div></div></div>
  <div id="sigBox" class="sig wait" style="margin:14px 16px 6px">WAIT — Hold to Copy</div>
  <div class="signal-row"><span>SIGNAL</span><b id="rowSignal">WAIT</b></div>
  <div class="signal-row"><span>Entry</span><b id="rowEntry">--</b></div>
  <div class="signal-row"><span>SL</span><b id="rowSL" style="color:#ff6b6b">--</b></div>
  <div class="signal-row"><span>TP1</span><b id="rowTP1" style="color:#2fe07a">--</b></div>
  <div class="signal-row"><span>TP2</span><b id="rowTP2" style="color:#2fe07a">--</b></div>
</div>
<div class="card" style="border:2px solid #2fe07a"><b>🧠 WHY THIS ZONE? REASON</b><div id="reasonShort" style="font-weight:900;font-size:16px;margin-top:8px;color:#f5c518">Loading...</div><div id="reasonParts" class="mut" style="margin-top:6px;line-height:1.5">Loading reasons...</div></div>
<div class="card" style="border:2px solid #f5c518"><b>🎯 NEXT ENTRY ZONES - Price Likely To Enter Here</b><div class="mut" style="margin-top:4px">Even on WAIT - Watch these zones. When price reaches zone + BOS + Candle = SNIPER. Each zone shows WHY: H1 RBS / M5 FVG / OCL / Support.</div><div id="nextZones">Loading zones...</div></div>
<div class="card"><b>📊 WHY? ALCHEMIST ONLY - NO ICT</b><pre id="reason" style="margin-top:8px">Loading...</pre><div style="margin-top:10px;background:#0f1420;border:1px solid #222a3a;border-radius:12px;padding:12px"><b>ALCHEMIST DETAILS</b><div id="alchemist" style="font-size:13px;line-height:1.4;margin-top:4px">--</div></div></div>
<div class="card"><b>📈 TradingView Chart - <span id="chartPair">OANDA:XAUUSD</span></b><div style="height:420px;margin-top:10px"><iframe id="tvChart" src="https://s.tradingview.com/widgetembed/?frameElementId=tradingview&symbol=OANDA%3AXAUUSD&interval=5&hidesidetoolbar=1&symboledit=1&saveimage=1&toolbarbg=f1f3f6&studies=[]&theme=dark&style=1&timezone=Africa%2FNairobi&withdateranges=1&hidevolume=0&allow_symbol_change=1" style="width:100%;height:100%;border:0;border-radius:12px"></iframe></div></div>
<div class="card"><b>🧪 BACKTEST V13.8.3</b><div style="display:flex;gap:8px;margin:10px 0"><button class="btn2" onclick="loadBacktest()">Run Backtest</button></div><div id="backtest" class="mut">Click Run Backtest.</div></div>
<div class="card"><b>📰 NewsIQ</b><div id="news" class="mut" style="margin-top:8px">Loading news...</div></div>
<div class="card"><b>🤖 Ask Tull SI</b><div style="display:flex;gap:8px;margin-top:10px"><input id="q" placeholder="Ask: WHY? ZONES? GOLD? BTC?"><button class="btn2" onclick="ask()">Ask</button></div><div id="askAns" class="mut" style="margin-top:10px">Try: "WHY?"</div></div>
<button class="btn" onclick="refresh()">🔄 REFRESH SIGNAL</button>
<div class="mut" style="text-align:center;margin-top:10px">Tull SI V13.8.3 • TULL QUANT SI • Aura trades 🐐 • ALCHEMIST ONLY • NEXT ZONES + WHY • Not financial advice</div>
</div>
<div class="overlay" id="overlay" onclick="closeMenu(event)"><div class="popup" onclick="event.stopPropagation()"><div class="reactions"><span onclick="react('👍')">👍</span><span onclick="react('❤️')">❤️</span><span onclick="react('😂')">😂</span><span onclick="react('😮')">😮</span><span onclick="react('😢')">😢</span><span onclick="react('🙏')">🙏</span><span onclick="react('🔥')">🔥</span></div><div class="menu-item" onclick="copyItem('signal')"><span>📋 Copy Signal</span><span>↗️</span></div><div class="menu-item" onclick="copyItem('entry')"><span>📋 Copy Entry</span><span>↗️</span></div><div class="menu-item" onclick="copyItem('sl')"><span>📋 Copy SL</span><span>↗️</span></div><div class="menu-item" onclick="copyItem('tp')"><span>📋 Copy TP1 + TP2</span><span>↗️</span></div><div class="menu-item" onclick="copyItem('all')"><span>📋 Copy Full Signal</span><span>↗️</span></div><div class="menu-item" onclick="shareSignal()"><span>📤 Forward / Share</span><span>↗️</span></div><div class="menu-item" onclick="askWhy()"><span>🤖 Ask Tull SI - Why this signal?</span><span>✦</span></div><div class="menu-item delete" onclick="closeMenu()"><span>❌ Close</span><span>🗑️</span></div></div></div>
<div class="toast" id="toast">Copied ✅</div>
<script>
let pair='XAUUSD'; let lastPrice=0; let cur={signal:'WAIT',entry:'--',sl:'--',tp1:'--',tp2:'--',tp3:'--',conf:0};
function setPair(p){pair=p;lastPrice=0;document.getElementById('tabXAU').classList.toggle('active',p==='XAUUSD');document.getElementById('tabBTC').classList.toggle('active',p==='BTCUSD');document.getElementById('chartPair').innerText=p==='XAUUSD'?'OANDA:XAUUSD':'BINANCE:BTCUSD';document.getElementById('tvChart').src=p==='XAUUSD'?'https://s.tradingview.com/widgetembed/?frameElementId=tradingview&symbol=OANDA%3AXAUUSD&interval=5&hidesidetoolbar=1&symboledit=1&saveimage=1&toolbarbg=f1f3f6&studies=[]&theme=dark&style=1&timezone=Africa%2FNairobi&withdateranges=1&hidevolume=0&allow_symbol_change=1':'https://s.tradingview.com/widgetembed/?frameElementId=tradingview&symbol=BINANCE%3ABTCUSD&interval=5&hidesidetoolbar=1&symboledit=1&saveimage=1&toolbarbg=f1f3f6&studies=[]&theme=dark&style=1&timezone=Africa%2FNairobi&withdateranges=1&hidevolume=0&allow_symbol_change=1';refresh();}
function showToast(t){const el=document.getElementById('toast');el.innerText=t;el.classList.add('show');setTimeout(()=>el.classList.remove('show'),1800);}
function setSig(el, sig){el.innerText=(sig||'WAIT')+' — Hold to Copy'; el.className='sig '+(sig&&sig.includes('BUY')?'buy':sig&&sig.includes('SELL')?'sell':'wait');}
async function refreshPrice(){try{const r=await fetch('/api/price?pair='+pair); const d=await r.json(); const el=document.getElementById('price'); const newPrice=d.price; if(lastPrice!==0 && newPrice!==lastPrice){el.classList.remove('price-up','price-down'); void el.offsetWidth; el.classList.add(newPrice>lastPrice?'price-up':'price-down'); setTimeout(()=>el.classList.remove('price-up','price-down'),800);} el.innerText=newPrice ?? '--'; document.getElementById('priceSource').innerText='Source: '+(d.price_source||'--')+' • LIVE ●'; lastPrice=newPrice;}catch(e){}}
async function refresh(){
  try{
    const r=await fetch('/api/analyze?pair='+pair); const d=await r.json();
    cur={signal:d.signal,entry:d.min_entry,sl:d.sl,tp1:d.tp1,tp2:d.tp2,tp3:d.tp3,conf:d.conf,pair:pair,reason:d.reason,reason_short:d.reason_short,next_zones:d.next_zones||[]};
    document.getElementById('pairLabel').innerHTML=(pair==='XAUUSD'?'GOLD • XAUUSD':'BITCOIN • BTCUSD')+' • <span class="live-dot"></span> LIVE';
    document.getElementById('bias').innerText='Bias '+(d.bias||'--')+' • Conf '+(d.conf||0)+'%';
    document.getElementById('activeMode').innerText=d.active_mode||'--';
    document.getElementById('alch').innerText='Alchemist Conf '+(d.alchemist_conf ?? '--')+'/7';
    document.getElementById('step').innerText=d.step||'--';
    setSig(document.getElementById('sigBox'), d.signal);
    document.getElementById('rowSignal').innerText=d.signal||'WAIT';
    document.getElementById('rowEntry').innerText=d.min_entry ?? '--';
    document.getElementById('rowSL').innerText=d.sl ?? '--';
    document.getElementById('rowTP1').innerText=d.tp1 ?? '--';
    document.getElementById('rowTP2').innerText=d.tp2 ?? '--';
    const box=document.getElementById('signalBox'); box.classList.remove('buy-border','sell-border'); if((d.signal||'').includes('BUY')) box.classList.add('buy-border'); if((d.signal||'').includes('SELL')) box.classList.add('sell-border');
    document.getElementById('reason').innerText=d.reason||'--';
    document.getElementById('alchemist').innerText=d.alchemist||'--';
    document.getElementById('reasonShort').innerText=d.reason_short || '--';
    document.getElementById('reasonParts').innerHTML=(d.reason_parts||[]).map(p=>'• '+p).join('<br>');
    const nz=document.getElementById('nextZones');
    if(d.next_zones && d.next_zones.length>0){
      nz.innerHTML=d.next_zones.map(z=>{
        const isBuy = (z.dir===1 || z.dir==='BUY');
        return `<div class="zone-row ${isBuy?'buy':'sell'}"><div><b>${z.label}</b><div class="mut">${z.type}</div><div style="font-size:12px;color:#f5c518;margin-top:4px">WHY: ${z.reason||z.type}</div><div class="mut">Confluence: ${z.confluence||1} reason(s) at same price 🔥</div></div><div style="text-align:right"><b style="font-size:20px;color:${isBuy?'#2fe07a':'#ff6b6b'}">${z.price}</b><div class="mut">${z.distance} away from ${d.price}</div><div class="mut">${z.bottom} - ${z.top}</div></div></div>`;
      }).join('');
    } else { nz.innerHTML='<div class="mut">No zones yet - waiting for candles...</div>'; }
    const newsCard=document.getElementById('newsCard'); const newsBanner=document.getElementById('newsBanner');
    if(d.news_active){newsCard.classList.add('news-active'); newsBanner.innerHTML='<b style="color:#ff6b6b;font-size:16px">'+d.news+'</b><br>NEWS POWER MODE ACTIVE - Conf +10%';} else {newsCard.classList.remove('news-active'); newsBanner.innerText=d.news||'No News';}
  }catch(e){document.getElementById('reason').innerText='Error loading: '+e}
}
// SCROLL FIX: Long-press only if you HOLD STILL and DON'T MOVE. Swipe = scroll, never blocks.
let pressTimer=null, longPressed=false, startX=0, startY=0, moved=false;
const sigEl=document.getElementById('sigBox');
function onTouchStart(e){moved=false; longPressed=false; const t=e.touches ? e.touches[0] : e; startX=t.clientX; startY=t.clientY; pressTimer=setTimeout(()=>{ if(!moved){ longPressed=true; if(navigator.vibrate) navigator.vibrate(50); document.getElementById('overlay').classList.add('show'); } },500);}
function onTouchMove(e){ const t=e.touches ? e.touches[0] : e; if(Math.abs(t.clientX-startX)>10 || Math.abs(t.clientY-startY)>10){ moved=true; clearTimeout(pressTimer); } }
function onTouchEnd(e){ clearTimeout(pressTimer); if(longPressed){ e.preventDefault(); } }
sigEl.addEventListener('touchstart',onTouchStart,{passive:true});
sigEl.addEventListener('touchmove',onTouchMove,{passive:true});
sigEl.addEventListener('touchend',onTouchEnd);
sigEl.addEventListener('touchcancel',()=>clearTimeout(pressTimer));
sigEl.addEventListener('mousedown',onTouchStart);
sigEl.addEventListener('mousemove',onTouchMove);
sigEl.addEventListener('mouseup',onTouchEnd);
sigEl.addEventListener('contextmenu',e=>{ e.preventDefault(); document.getElementById('overlay').classList.add('show'); });
function closeMenu(e){document.getElementById('overlay').classList.remove('show');} function react(emoji){showToast(emoji+' Reaction saved');closeMenu();}
async function copyText(t){try{await navigator.clipboard.writeText(t);showToast('Copied ✅ '+t);}catch(e){showToast(t);}}
function copyItem(kind){if(kind==='signal') copyText(cur.signal||'WAIT'); if(kind==='entry') copyText(String(cur.entry ?? '--')); if(kind==='sl') copyText(String(cur.sl ?? '--')); if(kind==='tp') copyText('TP1 '+cur.tp1+' | TP2 '+cur.tp2); if(kind==='all'){let z=(cur.next_zones||[]).map(x=>x.label+': '+x.price+' WHY: '+(x.reason||'')).join(' | '); copyText(pair+' '+cur.signal+' | Entry '+cur.entry+' | SL '+cur.sl+' | TP1 '+cur.tp1+' | TP2 '+cur.tp2+' | Conf '+cur.conf+'% | WHY: '+cur.reason_short+' | NEXT ZONES: '+z+' - Tull SI');} closeMenu();}
async function shareSignal(){const txt=pair+' '+cur.signal+' | Entry '+cur.entry+' | SL '+cur.sl+' | TP1 '+cur.tp1+' | TP2 '+cur.tp2+' | Conf '+cur.conf+'% | WHY: '+cur.reason_short+' - Tull SI'; if(navigator.share){try{await navigator.share({text:txt});}catch(e){}} else copyText(txt); closeMenu();}
function askWhy(){closeMenu();document.getElementById('q').value='Why this signal? '+cur.signal+' Entry '+cur.entry;ask();}
async function loadBacktest(){document.getElementById('backtest').innerText='Running...';const r=await fetch('/api/backtest?pair='+pair);const d=await r.json();document.getElementById('backtest').innerHTML='<b>'+d.pair+' - '+d.total_trades+' trades • '+d.wins+' wins • '+d.losses+' losses • Win Rate '+d.win_rate+'%</b><br>'+d.note+'<br><br>'+(d.trades||[]).map(t=>t.time+' - '+t.dir+' @ '+t.entry+' = '+t.result+' ('+t.zone+')').join('<br>');}
async function ask(){const q=document.getElementById('q').value;if(!q) return;document.getElementById('askAns').innerText='Thinking...';const r=await fetch('/api/ask?q='+encodeURIComponent(q));const d=await r.json();document.getElementById('askAns').innerText=d.answer;}
async function loadNews(){try{const r=await fetch('/api/news');const d=await r.json();document.getElementById('news').innerHTML=d.news.map(n=>'<div class="kv"><span>'+n.time+' - '+n.event+'</span><b>'+n.impact+'</b></div><div class="mut">'+n.signal+'</div>').join('')+'<div style="margin-top:8px">'+d.rule+'</div>'}catch(e){}}
function tick(){const n=new Date(new Date().toLocaleString('en-US',{timeZone:'Africa/Kampala'}));document.getElementById('clock').innerText='Kampala '+String(n.getHours()).padStart(2,'0')+':'+String(n.getMinutes()).padStart(2,'0');}
setInterval(tick,1000);tick();refresh();refreshPrice();loadNews(); setInterval(refreshPrice,2000); setInterval(refresh,15000);
</script>
</body>
</html>
    """
if __name__ == "__main__":
    import uvicorn, os
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
