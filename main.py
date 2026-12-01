from flask import Flask
from datetime import datetime

app = Flask(__name__)

@app.route("/")
def home():
    signal = {
        "pair": "XAUUSD",
        "direction": "BUY",
        "confidence": 92,
        "min_entry": "4170.50000",
        "max_entry": "4172.97000",
        "stop_loss": "4155.00000",
        "tp1": "4201.50000",
        "tp2": "4209.25000",
        "analysis": "Broken resistance now acting as support. A BUY LIMIT order is placed below current price waiting for a retest of the zone."
    }

    now = datetime.now().strftime("%m/%d/%Y, %I:%M:%S %p")
    color = "#22c55e" if signal["direction"] == "BUY" else "#ef4444"

    return f"""
    <html>
    <head><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>TULL QUANT SI - Signal of the Day</title>
    <style>
      body {{ font-family: sans-serif; background: #f2f2f7; margin:0; padding:12px; }}
      .card {{ background: white; border-radius: 20px; padding: 18px; max-width: 420px; margin: auto; box-shadow: 0 4px 20px rgba(0,0,0,0.08); overflow:hidden; }}
      .top {{ display:flex; flex-wrap:wrap; gap:10px; justify-content:space-between; align-items:center; }}
      .top h2 {{ margin:0; font-size:20px; line-height:1.2; }}
      .conf {{ background:#111; color:white; padding:6px 10px; border-radius:20px; font-size:12px; white-space:nowrap; }}
      .pair-row {{ display:flex; justify-content:space-between; align-items:center; margin-top:16px; }}
      .pair {{ font-size:28px; font-weight:800; }}
      .buy {{ background:#dcfce7; color:{color}; padding:8px 14px; border-radius:20px; font-weight:800; }}
      .label {{ font-weight:700; margin-top:22px; }}
      .box2 {{ display:flex; gap:10px; margin-top:8px; }}
      .box {{ background:#f8f9fb; flex:1; padding:12px; border-radius:12px; }}
      .box small {{ color:#666; }}
      .box b {{ font-size:15px; display:block; margin-top:4px; word-break:break-all; }}
      .sl {{ background:#fee2e2; padding:12px; border-radius:12px; margin-top:8px; }}
      .sl b {{ color:#dc2626; }}
      .tp {{ background:#dcfce7; padding:12px; border-radius:12px; margin-top:8px; }}
      .tp b {{ color:#16a34a; }}
    </style>
    </head>
    <body>
      <div class="card">
        <div class="top">
          <h2>✨ TULL QUANT SI</h2>
          <span class="conf">◉ {signal['confidence']}% Confidence</span>
        </div>
        <p style="color:#666; font-size:13px;">Signal of the Day • Generated on {now} • AI Engine: TULL QUANT SI V1.0</p>
        <div class="pair-row">
          <div><small style="color:#666;">Pair</small><div class="pair">{signal['pair']}</div></div>
          <div class="buy">↗ {signal['direction']}</div>
        </div>
        <div class="label">◎ Entry Zone</div>
        <div class="box2">
          <div class="box"><small>Min Entry</small><b>{signal['min_entry']}</b></div>
          <div class="box"><small>Max Entry</small><b>{signal['max_entry']}</b></div>
        </div>
        <div class="label">Targets</div>
        <div class="sl"><small>Stop Loss</small><br><b>{signal['stop_loss']}</b></div>
        <div class="tp"><small>Take Profit 1</small><br><b>{signal['tp1']}</b></div>
        <div class="tp"><small>Take Profit 2</small><br><b>{signal['tp2']}</b></div>
        <div class="label">AI Analysis</div>
        <p style="color:#444; line-height:1.5;">{signal['analysis']}</p>
        <p style="text-align:center; color:#999; font-size:12px;">TULL QUANT SI • Refresh page for latest signal</p>
      </div>
    </body>
    </html>
    """

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
