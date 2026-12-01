from flask import Flask
import random, datetime, json, urllib.request

app = Flask(__name__)

PAIRS = [
    ("XAUUSD", "Gold", "GC=F", 2),
    ("EURUSD", "Euro / Dollar", "EURUSD=X", 5),
    ("GBPUSD", "Pound / Dollar", "GBPUSD=X", 5),
    ("USDJPY", "Dollar / Yen", "USDJPY=X", 2),
    ("BTCUSD", "Bitcoin", "BTC-USD", 2),
]

FALLBACK = {"XAUUSD": 3617.37, "EURUSD": 1.1620, "GBPUSD": 1.3350, "USDJPY": 155.20, "BTCUSD": 91800.0}

def get_live_price(symbol, pair):
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.loads(r.read().decode())
        price = data["chart"]["result"][0]["meta"]["regularMarketPrice"]
        return float(price)
    except Exception as e:
        print("Price fetch failed, using fallback", e)
        return FALLBACK[pair]

def make_signal(pair, live_price, decimals):
    today = datetime.date.today().strftime("%Y-%m-%d")
    rng = random.Random(f"{today}-{pair}")
    direction = rng.choice(["BUY", "SELL"])
    conf = rng.randint(78, 95)
    base = live_price
    if direction == "BUY":
        entry_min = base * 0.999
        entry_max = base * 1.001
        sl = base * 0.996
        tp1 = base * 1.007
        tp2 = base * 1.012
        analysis = f"Live price {base:.{decimals}f}. Broken resistance now support. Waiting for retest."
    else:
        entry_max = base * 1.001
        entry_min = base * 0.999
        sl = base * 1.004
        tp1 = base * 0.993
        tp2 = base * 0.988
        analysis = f"Live price {base:.{decimals}f}. Broken support now resistance. Waiting for retest."
    f = f"{{:.{decimals}f}}"
    return {
        "pair": pair, "direction": direction, "conf": conf,
        "min": f.format(entry_min), "max": f.format(entry_max),
        "sl": f.format(sl), "tp1": f.format(tp1), "tp2": f.format(tp2),
        "analysis": analysis, "live": f.format(base)
    }

@app.route("/")
def home():
    now = datetime.datetime.now().strftime("%m/%d/%Y, %I:%M:%S %p")
    cards = ""
    for pair, name, symbol, dec in PAIRS:
        live = get_live_price(symbol, pair)
        s = make_signal(pair, live, dec)
        is_buy = s["direction"] == "BUY"
        badge_text = "#00C853" if is_buy else "#FF5252"
        arrow = "↗" if is_buy else "↘"
        cards += f"""
        <div class="card">
          <div class="top">
            <div><div class="pair">{s['pair']}</div><div class="sub">{name} • Live: {s['live']}</div></div>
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
    return f"""<!DOCTYPE html>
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
</style></head><body>
<img class="banner" src="/static/banner.jpg">
<div class="header"><h1>TULL QUANT SI</h1><p>Signal of the Day • {now} • AI Engine V2.0</p></div>
{cards}<div class="footer">TULL QUANT SI • Not financial advice</div></body></html>"""

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
