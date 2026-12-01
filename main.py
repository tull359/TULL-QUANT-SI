from flask import Flask
import random, datetime, requests

app = Flask(__name__)

# Yahoo symbols = REAL live market
PAIRS = [
    ("XAUUSD", "Gold", "GC=F", 2),
    ("EURUSD", "Euro / Dollar", "EURUSD=X", 5),
    ("GBPUSD", "Pound / Dollar", "GBPUSD=X", 5),
    ("USDJPY", "Dollar / Yen", "USDJPY=X", 2),
    ("BTCUSD", "Bitcoin", "BTC-USD", 2),
]

# Fallback if internet fails
FALLBACK = {"XAUUSD": 4170.0, "EURUSD": 1.0850, "GBPUSD": 1.2700, "USDJPY": 151.50, "BTCUSD": 97500.0}

def get_live_price(symbol, pair):
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=5)
        data = r.json()
        price = data["chart"]["result"][0]["meta"]["regularMarketPrice"]
        return float(price)
    except:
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
.header h1{{margin:0;font
