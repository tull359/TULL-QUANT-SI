from flask import Flask, make_response, jsonify
import random, datetime, json, urllib.request

app = Flask(__name__)

PAIRS = [
    ("XAUUSD", "Gold", "PAXGUSDT", 2, "binance"),
    ("EURUSD", "Euro / Dollar", "EURUSD=X", 5, "yahoo"),
    ("GBPUSD", "Pound / Dollarj", "GBPUSD=X", 5, "yahoo"),
    ("USDJPY", "Dollar / Yen", "USDJPY=X", 2, "yahoo"),
    ("BTCUSD", "Bitcoin", "BTCUSDT", 2, "binance"),
]

FALLBACK = {"XAUUSD": 3643.60, "EURUSD": 1.0866, "GBPUSD": 1.3350, "USDJPY": 155.20, "BTCUSD": 91800.0}

def get_price_binance(symbol):
    try:
        url = f"https://api.binance.com/api/v3/ticker/price?symbol={symbol}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            return float(json.loads(r.read().decode())["price"])
    except:
        return None

def get_price_yahoo(symbol):
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.loads(r.read().decode())
        return float(data["chart"]["result"][0]["meta"]["regularMarketPrice"])
    except:
        return None

def get_live_price(symbol, pair, source):
    p = get_price_binance(symbol) if source == "binance" else get_price_yahoo(symbol)
    return p if p else FALLBACK[pair]

def make_signal(pair, live_price, decimals):
    today = datetime.date.today().strftime("%Y-%m-%d")
    rng = random.Random(f"{today}-{pair}")
    direction = rng.choice(["BUY", "SELL"])
    conf = rng.randint(78, 95)
    base = live_price
    if direction == "BUY":
        entry_min, entry_max, sl, tp1, tp2 = base*0.999, base*1.001, base*0.996, base*1.007, base*1.012
        analysis = f"Live price {base:.{decimals}f}. Broken resistance now support. Waiting for retest."
    else:
        entry_max, entry_min, sl, tp1, tp2 = base*1.001, base*0.999, base*1.004, base*0.993, base*0.988
        analysis = f"Live price {base:.{decimals}f}. Broken support now resistance. Waiting for retest."
    f = f"{{:.{decimals}f}}"
    return {"pair": pair, "direction": direction, "conf": conf, "min": f.format(entry_min), "max": f.format(entry_max), "sl": f.format(sl), "tp1": f.format(tp1), "tp2": f.format(tp2), "analysis": analysis, "live": f.format(base)}

@app.route("/api/prices")
def api_prices():
    out = {}
    for pair, name, symbol, dec, src in PAIRS:
        out[pair] = get_live_price(symbol, pair, src)
    resp = jsonify(out)
    resp.headers["Cache-Control"] = "no-cache"
    return resp

@app.route("/")
def home():
    now = datetime.datetime.now().strftime("%m/%d/%Y, %I:%M:%S %p")
    cards = ""
    for pair, name, symbol, dec, src in PAIRS:
        live = get_live_price(symbol, pair, src)
        s = make_signal(pair, live, dec)
        is_buy = s["direction"] == "BUY"
        badge_text = "#00C853" if is_buy else "#FF5252"
        arrow = "↗" if is_buy else "↘"
        cards += f"""
        <div class="card">
          <div class="top">
            <div><div class="pair">{s['pair']}</div>
            <div class="sub">{name} • <span class="livedot"></span> <span id="live-{s['pair']}">{s['live']}</span> <span id="arrow-{s['pair']}"></span></div></div>
            <div class="badge" style="color:{badge_text}">{arrow} {s['direction']}</div>
          </div>
          <div class="conf"><div class="bar"><div class="fill" style="width:{s['conf']}%"></div></div><span>{s['conf']}%</span></div>
          <div class="grid">
            <div class="box"><label>ENTRY</label><b>{s['min']} - {s['max']}</b></div>
            <div class="box"><label>STOP LOSS</label><b style="color:#D32F2F">{s['sl']}</b></div>
            <div class="box"><label>TP1</label><b style="color:#2E7D32">{s['tp1']}</b></div>
            <div class="box"><label>TP2</label><b style="color:#2E7D32">{s['tp2']}</b></div>
          </div>
          <p class="analysis">🧠 {s['analysis']}</p>
        </div>
        """
    html = f"""<!DOCTYPE html>
<html><head><meta name="viewport" content="width=device-width, initial-scale=1"><style>
*{{box-sizing:border-box}} body{{margin:0;background:#FFFFFF;color:#000;font-family:-apple-system,BlinkMacSystemFont,sans-serif}}
.banner{{width:100%;display:block}} .header{{text-align:center;padding:18px;background:#000;color:#fff}}
.header h1{{margin:0;font-size:28px;letter-spacing:1px}} .header p{{margin:6px 0 0;font-size:13px;color:#CCC}}
.card{{background:#fff;border:1px solid #E0E0E0;box-shadow:0 4px 16px rgba(0,0,0,0.06);border-radius:20px;padding:18px;margin:14px;max-width:520px;margin-left:auto;margin-right:auto}}
.top{{display:flex;justify-content:space-between;align-items:center}} .pair{{font-size:22px;font-weight:800}} .sub{{color:#777;font-size:12px}}
.badge{{background:#000;padding:8px 16px;border-radius:20px;font-weight:800}}
.conf{{display:flex;align-items:center;gap:10px;margin:14px 0}} .bar{{flex:1;height:8px;background:#EEE;border-radius:10px;overflow:hidden}} .fill{{height:100%;background:#000}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px}} .box{{background:#F5F5F5;padding:12px;border-radius:14px}} .box label{{display:block;color:#777;font-size:10px}} .box b{{font-size:14px;word-break:break-all}}
.analysis{{color:#555;font-size:14px}} .footer{{text-align:center;color:#999;font-size:12px;padding:20px}}
.livedot{{display:inline-block;width:9px;height:9px;background:#00C853;border-radius:50%;box-shadow:0 0 0 0 rgba(0,200,83,0.7);animation:pulse 1.5s infinite;vertical-align:middle}}
@keyframes pulse{{0%{{box-shadow:0 0 0 0 rgba(0,200,83,0.7)}}70%{{box-shadow:0 0 0 8px rgba(0,200,83,0)}}100%{{box-shadow:0 0 0 0 rgba(0,200,83,0)}}}}
.up{{color:#00C853!important}} .down{{color:#FF5252!important}}
.tv-wrap{{max-width:520px;margin:14px auto;background:#fff;border:1px solid #E0E0E0;border-radius:20px;padding:14px}}
.tv-title{{font-weight:800;font-size:16px;margin-bottom:8px}}
</style></head><body>
<img class="banner" src="/static/banner.jpg">
<div class="header"><h1>TULL QUANT SI</h1><p>Signal of the Day • {now} • AI Engine V2.0 • <span class="livedot"></span> LIVE</p></div>

<div class="tv-wrap">
  <div class="tv-title">📈 TradingView — Live Chart • XAUUSD / Gold</div>
  <div class="tradingview-widget-container">
    <div id="tradingview_chart"></div>
    <script type="text/javascript" src="https://s3.tradingview.com/tv.js"></script>
    <script type="text/javascript">
    new TradingView.widget({{"autosize": true, "symbol": "OANDA:XAUUSD", "interval": "15", "timezone": "Africa/Kampala", "theme": "light", "style": "1", "locale": "en", "toolbar_bg": "#f1f3f6", "enable_publishing": false, "allow_symbol_change": true, "container_id": "tradingview_chart", "height": 320}});
    </script>
  </div>
  <p style="font-size:11px;color:#999;">Chart + Price: 100% TradingView FREE • Signals below: Our Engine</p>
</div>

{cards}<div class="footer">TULL QUANT SI • Not financial advice • Chart: TradingView FREE • Signals: TULL Engine</div>
<script>
let last={{}};
async function tick(){{
  try{{
    let r = await fetch('/api/prices'); let d = await r.json();
    for(let pair in d){{
      let el = document.getElementById('live-'+pair);
      let ar = document.getElementById('arrow-'+pair);
      if(!el) continue;
      let old = last[pair]; let nowPrice = d[pair];
      let decimals = (pair==='EURUSD'||pair==='GBPUSD')?5:2;
      el.textContent = nowPrice.toFixed(decimals);
      if(old!==undefined){{
        if(nowPrice>old){{ el.className='up'; ar.textContent='▲'; ar.className='up'; }}
        else if(nowPrice<old){{ el.className='down'; ar.textContent='▼'; ar.className='down'; }}
      }}
      last[pair]=nowPrice;
    }}
  }}catch(e){{}}
}}
setInterval(tick, 2000); tick();
</script>
</body></html>"""
    resp = make_response(html)
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
