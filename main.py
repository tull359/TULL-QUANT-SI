# Tull SI - main.py V13.9 - FULL FILE - 3 TABS: Chart / Signal / Zone - Based on your file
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
try:
    from trigger_tables import PAIRS
except:
    PAIRS = ["XAUUSD", "BTCUSD"]
LOGO_FILE = "static/856c0fad-11e6-dd5c-c99b-034800609391.webp"
@app.get("/logo.png")
def logo():
    if os.path.exists(LOGO_FILE):
        return FileResponse(LOGO_FILE, media_type="image/webp")
    return {"error": "Logo not found"}
@app.get("/api/health")
def health():
    return {"status": "ok", "app": "Tull SI V13.9 Trend + Counter", "brain_ok": BRAIN_OK, "brain_error": BRAIN_ERROR, "logo_exists": os.path.exists(LOGO_FILE)}
@app.get("/api/price")
def api_price(pair: str = "XAUUSD"):
    p = pair.upper()
    if p not in PAIRS: p = "XAUUSD"
    if not BRAIN_OK: return {"pair": p, "price": 0, "price_source": f"Brain failed: {BRAIN_ERROR}"}
    try:
        price, src = brain.get_spot_price(p)
        return {"pair": p, "price": round(price, 2), "price_source": src}
    except Exception as e: return {"pair": p, "price": 0, "price_source": f"Error: {e}"}
@app.get("/api/analyze")
def api_analyze(pair: str = "XAUUSD"):
    p = pair.upper()
    if p not in PAIRS: p = "XAUUSD"
    if not BRAIN_OK:
        return {"pair": p, "price": 0, "signal": "WAIT", "reason": f"Brain failed: {BRAIN_ERROR}", "conf": 0, "bias": "NEUTRAL", "next_zones": [], "reason_short": "Brain error", "reason_parts": [BRAIN_ERROR], "alchemist": BRAIN_ERROR, "active_mode": "ERROR", "alchemist_conf": 0, "news": "No News", "counter": {"signal": "WAIT", "reason": BRAIN_ERROR}}
    try: return brain.analyze(p)
    except Exception as e: return {"pair": p, "price": 0, "signal": "WAIT", "reason": f"Error: {e}", "conf": 0, "bias": "NEUTRAL", "next_zones": [], "reason_short": "Error", "reason_parts": [str(e)], "alchemist": str(e), "active_mode": "ERROR", "alchemist_conf": 0, "news": "No News", "counter": {"signal": "WAIT", "reason": str(e)}}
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
    if not BRAIN_OK: return {"pair": p, "total_trades": 0, "wins": 0, "losses": 0, "win_rate": 0, "note": BRAIN_ERROR}
    try: return brain.backtest_best(p, lookback=100)
    except Exception as e: return {"pair": p, "total_trades": 0, "wins": 0, "losses": 0, "win_rate": 0, "note": str(e)}
@app.get("/api/news")
def api_news():
    return {"news": [
        {"time": "2026-12-04 13:30 UTC (16:30 Kampala)", "event": "NFP / Jobs", "impact": "HIGH", "pairs": "XAUUSD, BTCUSD", "signal": "30 mins before = 16:00 Kampala - NEWS POWER +10%"},
        {"time": "2026-12-10 13:30 UTC (16:30 Kampala)", "event": "CPI Inflation", "impact": "HIGH", "pairs": "XAUUSD, BTCUSD", "signal": "30 mins before = 16:00 Kampala - NEWS POWER +10%"},
        {"time": "2026-12-17 19:00 UTC (22:00 Kampala)", "event": "FOMC / Fed Rate", "impact": "HIGH", "pairs": "XAUUSD, BTCUSD", "signal": "30 mins before = 21:30 Kampala - NEWS POWER +10%"},
    ], "rule": "V13.9: TREND + COUNTER. Trend = with H1. Counter = against H1, to liquidity / key level, SMALL SIZE, TP = opposite zone."}
@app.get("/api/ask")
def api_ask(q: str = Query("")):
    ql = q.lower()
    if not BRAIN_OK: return {"answer": f"Brain failed: {BRAIN_ERROR}"}
    if "counter" in ql:
        d = brain.analyze("XAUUSD")
        c = d.get("counter", {})
        return {"answer": f"COUNTER-TREND V13.9: {c.get('signal')} Entry {c.get('entry')} SL {c.get('sl')} TP {c.get('tp1')} / {c.get('tp2')} - {c.get('reason','')} - SMALL SIZE, TP = Liquidity, then flip to TREND."}
    if "zone" in ql or "next" in ql or "entry" in ql or "why" in ql:
        d = brain.analyze("XAUUSD")
        zones = d.get("next_zones", [])
        txt = " | ".join([f"{z['label']}: {z['price']} ({z['type']}) - WHY: {z.get('reason','')}" for z in zones]) if zones else "No zones"
        return {"answer": f"TREND: {d.get('signal')} WHY: {d.get('reason_short','')} - COUNTER: {d.get('counter_signal')} - NEXT ZONES: {txt}"}
    if "gold" in ql or "xau" in ql:
        d = brain.analyze("XAUUSD")
        return {"answer": f"GOLD {d.get('price')} - TREND {d.get('signal')} Conf {d.get('conf')}% - COUNTER {d.get('counter_signal')} Entry {d.get('counter_entry')} - WHY: {d.get('reason_short','')}"}
    if "btc" in ql:
        d = brain.analyze("BTCUSD")
        return {"answer": f"BTC {d.get('price')} - TREND {d.get('signal')} - COUNTER {d.get('counter_signal')} Entry {d.get('counter_entry')}"}
    return {"answer": "Ask me: TREND? COUNTER? ZONES? GOLD? BTC? V13.9 = Trend + Counter to liquidity."}
@app.get("/", response_class=HTMLResponse)
def home():
    return """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Tull SI - ALCHEMIST V13.9</title>
<style>
*{ -webkit-tap-highlight-color:transparent; box-sizing:border-box } html{scroll-behavior:smooth} body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial;background:#0b0e14;color:#e8ecf1;overscroll-behavior-y:auto;touch-action:pan-y;-webkit-overflow-scrolling:touch;overflow-y:auto;overflow-x:hidden}
.top{padding:12px 16px;display:flex;justify-content:space-between;align-items:center;background:#11151f;border-bottom:1px solid #222a3a;position:sticky;top:0;z-index:10}
.top-left{display:flex;align-items:center;gap:10px;min-width:0} .logo-img{width:46px;height:46px;border-radius:50%;object-fit:cover;border:2px solid #f5c518;flex-shrink:0}
.top b{font-size:18px} .top b span{color:#f5c518} .sub{font-size:11px;color:#9aa7bd} .pill{font-size:12px;background:#1a2233;border:1px solid #2a3550;padding:6px 10px;border-radius:999px;flex-shrink:0;white-space:nowrap}
.wrap{max-width:700px;margin:0 auto;padding:14px;padding-bottom:110px} .tabs{display:flex;gap:8px;margin:8px 0 14px} .tab{flex:1;text-align:center;padding:12px;border-radius:12px;background:#161c2a;border:1px solid #2a3550;cursor:pointer;font-weight:700} .tab.active{background:#f5c518;color:#111;border-color:#f5c518}
.page{display:none} .page.active{display:block}
.card{background:#131824;border:1px solid #222a3a;border-radius:16px;padding:16px;margin-bottom:14px;touch-action:pan-y;overflow-wrap:anywhere;word-break:break-word} .card.news-active{border:2px solid #ff6b6b;background:#2a1212}
.big{font-size:38px;font-weight:900;line-height:1.1;min-height:42px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-variant-numeric:tabular-nums;font-feature-settings:"tnum";transition:color .3s} .mut{color:#9aa7bd;font-size:13px;overflow-wrap:anywhere;word-break:break-word} .sig{padding:14px 12px;border-radius:12px;font-weight:900;text-align:center;margin:10px 0;font-size:22px;touch-action:pan-y;user-select:none;-webkit-user-select:none;overflow-wrap:anywhere;word-break:break-word} .buy{background:#0f2a1a;color:#2fe07a;border:1px solid #1f5a38} .sell{background:#2a1212;color:#ff6b6b;border:1px solid #5a2222} .wait{background:#1a1a1a;color:#f5c518;border:1px solid #4a3d10} .counter-buy{background:#1a2a0f;color:#a3e635;border:1px dashed #65a30d} .counter-sell{background:#2a1a0f;color:#fb923c;border:1px dashed #ea580c}
.btn{width:100%;padding:13px;border:0;border-radius:12px;background:#f5c518;font-weight:900;font-size:16px;cursor:pointer;color:#111;touch-action:manipulation} .btn2{padding:10px 14px;border-radius:10px;background:#1a2233;color:#fff;border:1px solid #2a3550;cursor:pointer;font-weight:700;touch-action:manipulation} input{width:100%;padding:12px;border-radius:12px;border:1px solid #2a3550;background:#0f1420;color:#fff;font-size:15px} pre{white-space:pre-wrap;font-family:inherit;font-size:14px;line-height:1.5;margin:0;overflow-wrap:anywhere;word-break:break-word} .kv{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-bottom:1px dashed #222a3a;font-size:14px} .kv b{color:#f5c518;flex-shrink:0}
.live-dot{width:12px;height:12px;background:#2fe07a;border-radius:50%;display:inline-block;animation:blink 1s infinite} @keyframes blink{0%,100%{opacity:1}50%{opacity:.3}}
.price-up{color:#2fe07a !important} .price-down{color:#ff6b6b !important} .signal-box{background:#161c2a;border:2px solid #2a3550;border-radius:20px;padding:0;overflow:hidden;touch-action:pan-y} .signal-box.buy-border{border-color:#2fe07a} .signal-box.sell-border{border-color:#ff6b6b} .signal-header{padding:16px;display:flex;justify-content:space-between;align-items:flex-start;gap:12px} .signal-header>div{min-width:0} .signal-header .left{flex:1 1 55%;min-width:0} .signal-header .right{flex:0 0 42%;min-width:0;text-align:right;overflow-wrap:anywhere;word-break:break-word} .signal-header .right .step-text{display:block;max-height:72px;overflow:hidden;line-height:1.35} .signal-row{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:14px 16px;border-bottom:1px solid #222a3a;font-size:17px} .signal-row:last-child{border-bottom:none} .signal-row span{color:#9aa7bd;flex-shrink:0} .signal-row b{font-size:19px;text-align:right;overflow-wrap:anywhere;word-break:break-word}
.zone-row{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding:12px;border-radius:12px;margin-top:8px;border:1px solid #2a3550;background:#0f1420;overflow-wrap:anywhere;word-break:break-word} .zone-row.buy{border-color:#1f5a38} .zone-row.sell{border-color:#5a2222}
.bottomnav{position:fixed;left:0;right:0;bottom:0;z-index:50;background:#0b0e14;border-top:1px solid #1f2937;display:flex;justify-content:space-between;align-items:flex-start;padding:8px 8px calc(10px + env(safe-area-inset-bottom));gap:2px}
.bnav{flex:1;background:transparent;border:0;cursor:pointer;padding:4px 2px 0;display:flex;flex-direction:column;align-items:center;gap:5px;color:#8696a0;font-size:13px;font-weight:500;line-height:1}
.bnav .ico{position:relative;width:30px;height:30px;display:flex;align-items:center;justify-content:center}
.bnav .ico svg{width:28px;height:28px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.bnav.active{color:#fff;font-weight:700}
.bnav.active .ico svg{stroke:#fff}
.overlay{position:fixed;inset:0;background:rgba(0,0,0,.7);backdrop-filter:blur(4px);display:none;z-index:100;align-items:center;justify-content:center;padding:20px;touch-action:pan-y} .overlay.show{display:flex} .popup{background:#1a1f2e;border:1px solid #2a3550;border-radius:20px;width:100%;max-width:360px;padding:16px} .reactions{display:flex;justify-content:space-between;background:#0f1420;border-radius:999px;padding:10px 14px;margin-bottom:14px;font-size:26px} .reactions span{cursor:pointer} .menu-item{display:flex;justify-content:space-between;align-items:center;padding:14px 10px;border-bottom:1px solid #222a3a;cursor:pointer;font-size:16px} .menu-item.delete{color:#ff6b6b} .toast{position:fixed;bottom:90px;left:50%;transform:translateX(-50%);background:#f5c518;color:#111;padding:10px 18px;border-radius:999px;font-weight:800;font-size:14px;display:none;z-index:200;max-width:90vw;text-align:center} .toast.show{display:block}
iframe{touch-action:pan-y}
</style>
</head>
<body>
<div class="top"><div class="top-left"><img src="/logo.png" class="logo-img" onerror="this.style.display='none'"><div><b>Tull SI <span>ALCHEMIST V13.9</span></b><div class="sub">Aura trades 🐐 • TULL QUANT SI</div></div></div><div class="pill" id="clock">Kampala --:--</div></div>
<div class="wrap">
<div class="tabs"><div class="tab active" id="tabXAU" onclick="setPair('XAUUSD')">🥇 GOLD<br><small>XAUUSD</small></div><div class="tab" id="tabBTC" onclick="setPair('BTCUSD')">₿ BTC<br><small>BTCUSD</small></div></div>

<!-- PAGE: SIGNAL -->
<div class="page active" id="page-signal">
<div class="card" id="newsCard"><b>📰 NEWS SIGNAL - 30 MINS BEFORE ONLY + NEWS POWER +10%</b><div id="newsBanner" class="mut" style="margin-top:6px">No News - Waiting 30 min before next news</div></div>
<div class="signal-box" id="signalBox">
  <div class="signal-header"><div class="left"><div class="mut" id="pairLabel">GOLD • XAUUSD • <span class="live-dot"></span> LIVE</div><div class="big" id="price">--</div><div class="mut" id="priceSource">Source --</div><div class="mut" id="bias">Bias -- • Conf --%</div></div><div class="right"><div class="mut">ACTIVE MODE</div><div id="activeMode" style="font-weight:900">--</div><div class="mut"><span class="step-text" id="step">GET READY</span></div><div class="mut" id="alch">Alchemist Conf --/7</div></div></div>
  <div id="sigBox" class="sig wait" style="margin:14px 16px 6px">WAIT — Hold to Copy</div>
  <div style="text-align:center;font-size:12px;color:#9aa7bd;margin-top:-2px">⬆️ TREND SIGNAL — With H1 Trend — Full Size</div>
  <div class="signal-row"><span>TREND SIGNAL</span><b id="rowSignal">WAIT</b></div>
  <div class="signal-row"><span>Entry</span><b id="rowEntry">--</b></div>
  <div class="signal-row"><span>SL</span><b id="rowSL" style="color:#ff6b6b">--</b></div>
  <div class="signal-row"><span>TP1</span><b id="rowTP1" style="color:#2fe07a">--</b></div>
  <div class="signal-row"><span>TP2</span><b id="rowTP2" style="color:#2fe07a">--</b></div>
</div>
<div class="signal-box" id="counterBox" style="border:2px dashed #ea580c">
  <div class="signal-header"><div class="left"><div class="mut">🔄 COUNTER-TREND SCALP — Against H1 Trend — SMALL SIZE</div><div style="font-weight:900;font-size:18px;margin-top:4px;overflow-wrap:anywhere;word-break:break-word" id="counterTitle">Waiting Counter...</div><div class="mut"><span class="step-text" id="counterStep">WAIT FOR TREND ZONE</span></div></div><div class="right"><div class="mut">TP = LIQUIDITY</div><div id="counterConf" style="font-weight:900">Conf --%</div></div></div>
  <div id="counterSigBox" class="sig wait" style="margin:14px 16px 6px">WAIT</div>
  <div class="signal-row"><span>COUNTER SIGNAL</span><b id="rowCounterSignal">WAIT</b></div>
  <div class="signal-row"><span>Counter Entry</span><b id="rowCounterEntry">--</b></div>
  <div class="signal-row"><span>Counter SL</span><b id="rowCounterSL" style="color:#ff6b6b">--</b></div>
  <div class="signal-row"><span>Counter TP1 (Half)</span><b id="rowCounterTP1" style="color:#fb923c">--</b></div>
  <div class="signal-row"><span>Counter TP2 (Liquidity 🎯)</span><b id="rowCounterTP2" style="color:#fb923c">--</b></div>
  <div class="mut" style="padding:0 16px 14px;overflow-wrap:anywhere;word-break:break-word" id="counterReason">Counter reason...</div>
</div>
<div class="card" style="border:2px solid #2fe07a"><b>🧠 WHY THIS ZONE? REASON</b><div id="reasonShort" style="font-weight:900;font-size:16px;margin-top:8px;color:#f5c518">Loading...</div><div id="reasonParts" class="mut" style="margin-top:6px;line-height:1.5">Loading reasons...</div></div>
<button class="btn" onclick="refresh()">🔄 REFRESH SIGNAL</button>
</div>

<!-- PAGE: ZONE -->
<div class="page" id="page-zones">
<div class="card" style="border:2px solid #f5c518"><b>🎯 NEXT ENTRY ZONES - Price Likely To Enter Here</b><div class="mut" style="margin-top:4px">Even on WAIT - Watch these zones. Trend = Buy at Buy Zone. Counter = Sell at Sell Zone to Buy Zone liquidity.</div><div id="nextZones">Loading zones...</div></div>
<div class="card"><b>📊 WHY? ALCHEMIST ONLY - NO ICT</b><pre id="reason" style="margin-top:8px">Loading...</pre><div style="margin-top:10px;background:#0f1420;border:1px solid #222a3a;border-radius:12px;padding:12px"><b>ALCHEMIST DETAILS</b><div id="alchemist" style="font-size:13px;line-height:1.4;margin-top:4px;overflow-wrap:anywhere;word-break:break-word">--</div></div></div>
<div class="card"><b>🧪 BACKTEST V13.9</b><div style="display:flex;gap:8px;margin:10px 0"><button class="btn2" onclick="loadBacktest()">Run Backtest</button></div><div id="backtest" class="mut">Click Run Backtest.</div></div>
<div class="card"><b>🤖 Ask Tull SI</b><div style="display:flex;gap:8px;margin-top:10px"><input id="q" placeholder="Ask: TREND? COUNTER? ZONES?"><button class="btn2" onclick="ask()">Ask</button></div><div id="askAns" class="mut" style="margin-top:10px">Try: "COUNTER?"</div></div>
</div>

<!-- PAGE: CHART -->
<div class="page" id="page-chart">
<div class="card"><b>📈 TradingView Chart - <span id="chartPair">OANDA:XAUUSD</span></b><div style="height:420px;margin-top:10px"><iframe id="tvChart" src="https://s.tradingview.com/widgetembed/?frameElementId=tradingview&symbol=OANDA%3AXAUUSD&interval=5&hidesidetoolbar=1&symboledit=1&saveimage=1&toolbarbg=f1f3f6&studies=[]&theme=dark&style=1&timezone=Africa%2FNairobi&withdateranges=1&hidevolume=0&allow_symbol_change=1" style="width:100%;height:100%;border:0;border-radius:12px"></iframe></div></div>
<div class="card"><b>📰 NewsIQ</b><div id="news" class="mut" style="margin-top:8px">Loading news...</div></div>
</div>

<div class="mut" style="text-align:center;margin-top:10px">Tull SI V13.9 • TULL QUANT SI • Aura trades 🐐 • TREND + COUNTER TO LIQUIDITY • Not financial advice</div>
</div>
<div class="bottomnav">
<button class="bnav" id="nav-chart" onclick="showPage('chart')"><span class="ico"><svg viewBox="0 0 24 24"><path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/></svg></span>Chart</button>
<button class="bnav active" id="nav-signal" onclick="showPage('signal')"><span class="ico"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3.2"/><path d="M20.5 12a8.5 8.5 0 1 1-2.5-6"/><path d="M18 3.5c.8 1.5 1.2 3 1.2 4.5"/><path d="M20.8 6.5c.4 1 .6 2 .6 3"/></svg></span>Signal</button>
<button class="bnav" id="nav-zones" onclick="showPage('zones')"><span class="ico"><svg viewBox="0 0 24 24"><path d="M3 17l6-6 4 4 8-8"/><path d="M14 7h7v7"/></svg></span>Zone</button>
</div>
<div class="overlay" id="overlay" onclick="closeMenu(event)"><div class="popup" onclick="event.stopPropagation()"><div class="reactions"><span onclick="react('👍')">👍</span><span onclick="react('❤️')">❤️</span><span onclick="react('😂')">😂</span><span onclick="react('😮')">😮</span><span onclick="react('😢')">😢</span><span onclick="react('🙏')">🙏</span><span onclick="react('🔥')">🔥</span></div><div class="menu-item" onclick="copyItem('signal')"><span>📋 Copy Trend Signal</span><span>↗️</span></div><div class="menu-item" onclick="copyItem('counter')"><span>📋 Copy Counter Signal</span><span>↗️</span></div><div class="menu-item" onclick="copyItem('all')"><span>📋 Copy Full Signal (Trend + Counter)</span><span>↗️</span></div><div class="menu-item" onclick="shareSignal()"><span>📤 Forward / Share</span><span>↗️</span></div><div class="menu-item" onclick="askWhy()"><span>🤖 Ask Tull SI - Why this signal?</span><span>✦</span></div><div class="menu-item delete" onclick="closeMenu()"><span>❌ Close</span><span>🗑️</span></div></div></div>
<div class="toast" id="toast">Copied ✅</div>
<script>
let pair='XAUUSD'; let lastPrice=0; let cur={signal:'WAIT',entry:'--',sl:'--',tp1:'--',tp2:'--',tp3:'--',conf:0,counter:{signal:'WAIT'}}; let priceTimer=null;
function showPage(p){ ['signal','zones','chart'].forEach(x=>{ const pg=document.getElementById('page-'+x); if(pg) pg.classList.toggle('active',x===p); const nv=document.getElementById('nav-'+x); if(nv) nv.classList.toggle('active',x===p); }); window.scrollTo({top:0,behavior:'smooth'}); }
function setText(id, v){ const el=document.getElementById(id); if(!el) return; const s=(v==null?'--':String(v)); if(el.textContent!==s) el.textContent=s; }
function setPair(p){pair=p;lastPrice=0;document.getElementById('tabXAU').classList.toggle('active',p==='XAUUSD');document.getElementById('tabBTC').classList.toggle('active',p==='BTCUSD');document.getElementById('chartPair').innerText=p==='XAUUSD'?'OANDA:XAUUSD':'BINANCE:BTCUSD';document.getElementById('tvChart').src=p==='XAUUSD'?'https://s.tradingview.com/widgetembed/?frameElementId=tradingview&symbol=OANDA%3AXAUUSD&interval=5&hidesidetoolbar=1&symboledit=1&saveimage=1&toolbarbg=f1f3f6&studies=[]&theme=dark&style=1&timezone=Africa%2FNairobi&withdateranges=1&hidevolume=0&allow_symbol_change=1':'https://s.tradingview.com/widgetembed/?frameElementId=tradingview&symbol=BINANCE%3ABTCUSD&interval=5&hidesidetoolbar=1&symboledit=1&saveimage=1&toolbarbg=f1f3f6&studies=[]&theme=dark&style=1&timezone=Africa%2FNairobi&withdateranges=1&hidevolume=0&allow_symbol_change=1';refresh();}
function showToast(t){const el=document.getElementById('toast');el.innerText=t;el.classList.add('show');setTimeout(()=>el.classList.remove('show'),1800);}
function setSig(el, sig, isCounter){ if(!el) return; const s=sig||'WAIT'; if(el.textContent===s && el.dataset.cls===String(isCounter)) return; el.textContent=s; el.dataset.cls=String(isCounter); if(isCounter){ el.className='sig '+(s.includes('COUNTER BUY')?'counter-buy':s.includes('COUNTER SELL')?'counter-sell':'wait'); } else { el.className='sig '+(s.includes('BUY')?'buy':s.includes('SELL')?'sell':'wait'); } }
async function refreshPrice(){try{const r=await fetch('/api/price?pair='+pair); const d=await r.json(); const el=document.getElementById('price'); const newPrice=d.price; const newTxt=String(newPrice ?? '--'); if(el.textContent!==newTxt){ if(lastPrice!==0 && newPrice!==lastPrice){ el.classList.remove('price-up','price-down'); el.classList.add(newPrice>lastPrice?'price-up':'price-down'); clearTimeout(priceTimer); priceTimer=setTimeout(()=>el.classList.remove('price-up','price-down'),800);} el.textContent=newTxt; } setText('priceSource','Source: '+(d.price_source||'--')+' • LIVE ●'); lastPrice=newPrice;}catch(e){}}
async function refresh(){
  try{
    const r=await fetch('/api/analyze?pair='+pair); const d=await r.json();
    const c=d.counter||{signal:'WAIT'};
    cur={signal:d.signal,entry:d.min_entry,sl:d.sl,tp1:d.tp1,tp2:d.tp2,tp3:d.tp3,conf:d.conf,pair:pair,reason:d.reason,reason_short:d.reason_short,next_zones:d.next_zones||[],counter:c};
    const pl=document.getElementById('pairLabel'); const plTxt=(pair==='XAUUSD'?'GOLD • XAUUSD':'BITCOIN • BTCUSD')+' • LIVE'; if(pl && pl.textContent!==plTxt){ pl.innerHTML=plTxt+' • <span class="live-dot"></span> LIVE'; }
    setText('bias','Bias '+(d.bias||'--')+' • Conf '+(d.conf||0)+'%');
    setText('activeMode',d.active_mode||'--');
    setText('alch','Alchemist Conf '+(d.alchemist_conf ?? '--')+'/7');
    setText('step',d.step||'--');
    setSig(document.getElementById('sigBox'), d.signal, false);
    setText('rowSignal',d.signal||'WAIT');
    setText('rowEntry',d.min_entry ?? '--');
    setText('rowSL',d.sl ?? '--');
    setText('rowTP1',d.tp1 ?? '--');
    setText('rowTP2',d.tp2 ?? '--');
    const box=document.getElementById('signalBox'); const wantBuy=(d.signal||'').includes('BUY'); const wantSell=(d.signal||'').includes('SELL'); if(box.dataset.buy!==String(wantBuy)){ box.classList.toggle('buy-border',wantBuy); box.dataset.buy=String(wantBuy); } if(box.dataset.sell!==String(wantSell)){ box.classList.toggle('sell-border',wantSell); box.dataset.sell=String(wantSell); }
    setText('counterTitle',c.signal||'WAIT');
    setText('counterStep',c.step||'--');
    setText('counterConf','Conf '+(c.conf||0)+'%');
    setSig(document.getElementById('counterSigBox'), c.signal, true);
    setText('rowCounterSignal',c.signal||'WAIT');
    setText('rowCounterEntry',c.entry ?? '--');
    setText('rowCounterSL',c.sl ?? '--');
    setText('rowCounterTP1',c.tp1 ?? '--');
    setText('rowCounterTP2',c.tp2 ?? '--');
    setText('counterReason',c.reason||'--');
    const cbox=document.getElementById('counterBox'); const cc=(c.signal||'').includes('COUNTER BUY')?'#65a30d':(c.signal||'').includes('COUNTER SELL')?'#ea580c':'#ea580c'; if(cbox.style.borderColor!==cc) cbox.style.borderColor=cc;
    setText('reason',d.reason||'--');
    setText('alchemist',d.alchemist||'--');
    setText('reasonShort',d.reason_short || '--');
    const rp=document.getElementById('reasonParts'); const rpHtml=(d.reason_parts||[]).map(p=>'• '+p).join('<br>'); if(rp && rp.innerHTML!==rpHtml) rp.innerHTML=rpHtml;
    const nz=document.getElementById('nextZones');
    if(d.next_zones && d.next_zones.length>0){
      const html=d.next_zones.map(z=>{
        const isBuy = (z.dir===1 || z.dir==='BUY');
        return `<div class="zone-row ${isBuy?'buy':'sell'}"><div><b>${z.label}</b><div class="mut">${z.type}</div><div style="font-size:12px;color:#f5c518;margin-top:4px">WHY: ${z.reason||z.type}</div><div class="mut">Confluence: ${z.confluence||1} reason(s) at same price 🔥</div></div><div style="text-align:right;flex-shrink:0"><b style="font-size:20px;color:${isBuy?'#2fe07a':'#ff6b6b'}">${z.price}</b><div class="mut">${z.distance} away from ${d.price}</div><div class="mut">${z.bottom} - ${z.top}</div></div></div>`;
      }).join('');
      if(nz.innerHTML!==html) nz.innerHTML=html;
    } else { if(nz.innerHTML!=='<div class="mut">No zones yet - waiting for candles...</div>') nz.innerHTML='<div class="mut">No zones yet - waiting for candles...</div>'; }
    const newsCard=document.getElementById('newsCard'); const newsBanner=document.getElementById('newsBanner');
    if(d.news_active){newsCard.classList.add('news-active'); const nb='<b style="color:#ff6b6b;font-size:16px">'+d.news+'</b><br>NEWS POWER MODE ACTIVE - Conf +10%'; if(newsBanner.innerHTML!==nb) newsBanner.innerHTML=nb;} else {newsCard.classList.remove('news-active'); setText('newsBanner',d.news||'No News');}
  }catch(e){setText('reason','Error loading: '+e)}
}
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
function copyItem(kind){if(kind==='signal') copyText(cur.signal||'WAIT'); if(kind==='counter') copyText((cur.counter.signal||'WAIT')+' | Entry '+cur.counter.entry+' | SL '+cur.counter.sl+' | TP1 '+cur.counter.tp1+' | TP2 (Liquidity) '+cur.counter.tp2+' - SMALL SIZE - Tull SI'); if(kind==='all'){copyText(pair+' TREND: '+cur.signal+' | Entry '+cur.entry+' | SL '+cur.sl+' | TP '+cur.tp1+' | COUNTER: '+cur.counter.signal+' | Entry '+cur.counter.entry+' | SL '+cur.counter.sl+' | TP Liquidity '+cur.counter.tp2+' - Tull SI');} closeMenu();}
async function shareSignal(){const txt=pair+' TREND: '+cur.signal+' Entry '+cur.entry+' SL '+cur.sl+' TP '+cur.tp1+' | COUNTER: '+cur.counter.signal+' Entry '+cur.counter.entry+' SL '+cur.counter.sl+' TP Liquidity '+cur.counter.tp2+' - Tull SI'; if(navigator.share){try{await navigator.share({text:txt});}catch(e){}} else copyText(txt); closeMenu();}
function askWhy(){closeMenu();showPage('zones');document.getElementById('q').value='Why this signal? '+cur.signal+' Entry '+cur.entry;ask();}
async function loadBacktest(){document.getElementById('backtest').innerText='Running...';const r=await fetch('/api/backtest?pair='+pair);const d=await r.json();document.getElementById('backtest').innerHTML='<b>'+d.pair+' - '+d.total_trades+' trades • '+d.wins+' wins • '+d.losses+' losses • Win Rate '+d.win_rate+'%</b><br>'+d.note+'<br><br>'+(d.trades||[]).map(t=>t.time+' - '+t.dir+' @ '+t.entry+' = '+t.result+' ('+t.zone+')').join('<br>');}
async function ask(){const q=document.getElementById('q').value;if(!q) return;document.getElementById('askAns').innerText='Thinking...';const r=await fetch('/api/ask?q='+encodeURIComponent(q));const d=await r.json();document.getElementById('askAns').innerText=d.answer;}
async function loadNews(){try{const r=await fetch('/api/news');const d=await r.json();document.getElementById('news').innerHTML=d.news.map(n=>'<div class="kv"><span>'+n.time+' - '+n.event+'</span><b>'+n.impact+'</b></div><div class="mut">'+n.signal+'</div>').join('')+'<div style="margin-top:8px">'+d.rule+'</div>'}catch(e){}}
function tick(){const n=new Date(new Date().toLocaleString('en-US',{timeZone:'Africa/Kampala'}));const t='Kampala '+String(n.getHours()).padStart(2,'0')+':'+String(n.getMinutes()).padStart(2,'0'); const el=document.getElementById('clock'); if(el.textContent!==t) el.textContent=t;}
setInterval(tick,1000);tick();refresh();refreshPrice();loadNews(); setInterval(refreshPrice,2000); setInterval(refresh,15000);
</script>
</body>
</html>
    """
if __name__ == "__main__":
    import uvicorn, os
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
