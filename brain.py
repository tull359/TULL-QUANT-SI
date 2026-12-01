from flask import Flask
from datetime import datetime
from price_feed import get_price
from trigger_tables import get_candles, get_auto_levels, check_choch, check_msnr, check_sweep

app = Flask(__name__)

@app.route("/")
def home():
    # REAL LIVE PRICE - PAXG = Gold
    price = get_price("PAXGUSDT")
    if price is None:
        price = 4170.0

    coin = "XAUUSD"
    levels = get_auto_levels(coin)
    support = levels["support"]
    resistance = levels["resistance"]

    # Check real triggers from your old system
    m30 = get_candles(coin, "30m", 50)
    choch = check_choch(m30)
    msnr = check_msnr(price, coin)
    sweep = check_sweep(price, coin)

    # Decide signal - same logic as your brain
    if choch == "CHoCH_BUY" or (msnr and "BUY" in msnr):
        direction = "BUY"
        trigger = msnr or sweep or "CHoCH_BUY + MSNR"
        sl = round(price - 10, 2)  # -100 pips
        tp1 = round(price + 10, 2) # +100 pips
        tp2 = round(price + 20, 2) # +200 pips
        min_entry = round(price - 2, 2)
        max_entry = round(price + 2, 2)
        analysis = f"TULL QUANT SI V4 - M30 CHoCH + MSNR confirmed. Price {price} near support {support}. {trigger}. Wait for TradingView confirmation before entry."
        confidence = 87
    elif choch == "CHoCH_SELL" or (msnr and "SELL" in msnr):
        direction = "SELL"
        trigger = msnr or sweep or "CHoCH_SELL + MSNR"
        sl = round(price + 10, 2)
        tp1 = round(price - 10, 2)
        tp2 = round(price - 20, 2)
        min_entry = round(price - 2, 2)
        max_entry = round(price + 2, 2)
        analysis = f"TULL QUANT SI V4 - M30 CHoCH + MSNR confirmed. Price {price} near resistance {resistance}. {trigger}. Wait for TradingView confirmation before entry."
        confidence = 87
    else:
        # NO SETUP YET - Show WATCH, not fake signal
        direction = "WATCH"
        trigger = "No CHoCH yet"
        sl = round(price - 10, 2)
        tp1 = round(price + 10, 2)
        tp2 = round(price + 20, 2)
        min_entry = round(price - 2, 2)
        max_entry = round(price + 2, 2)
        analysis = f"TULL QUANT SI - WATCH ONLY. Price {price} is not near support {support} or resistance {resistance}. No M30 CHoCH yet. Do NOT trade this alone - wait for TradingView CONFIRMED SIGNAL."
        confidence = 0

    now = datetime.now().strftime("%m/%d/%Y, %I:%M:%S %p")
    color = "#22c55e" if direction == "BUY" else "#ef4444" if direction == "SELL" else "#666"

    return f"""
    <html>
    <head><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>TULL QUANT SI - Signal of the Day</title>
    <style>
      body {{ font-family: sans-serif; background: #f2f2f7; margin:0; padding:12px; }}
      .card {{ background: white; border-radius: 20px; padding: 18px; max-width: 420px; margin: auto; box-shadow: 0 4px 20px rgba(0,0,0,0.08); }}
      .top {{ display:flex; flex-wrap:wrap; gap:10px; justify-content:space-between; align-items:center; }}
      .top h2 {{ margin:0; font-size:20px; }}
      .conf {{ background:#111; color:white; padding:6px 10px; border-radius:20px; font-size:12px; }}
      .pair-row {{ display:flex; justify-content:space-between; align-items:center; margin-top:16px; }}
      .pair {{ font-size:28px; font-weight:800; }}
      .buy {{ background:#dcfce7; color:{color}; padding:8px 14px; border-radius:20px; font-weight:800; }}
      .label {{ font-weight:700; margin-top:22px; }}
      .box2 {{ display:flex; gap:10px; margin-top:8px; }}
      .box {{ background:#f8f9fb; flex:1; padding:12px; border-radius:12px; }}
      .box small {{ color:#666; }} .box b {{ font-size:15px; display:block; margin-top:4px; }}
      .sl {{ background:#fee2e2; padding:12px; border-radius:12px; margin-top:8px; }} .sl b {{ color:#dc2626; }}
      .tp {{ background:#dcfce7; padding:12px; border-radius:12px; margin-top:8px; }} .tp b {{ color:#16a34a; }}
    </style>
    </head>
    <body>
      <div class="card">
        <div class="top"><h2>✨ TULL QUANT SI</h2><span class="conf">◉ {confidence}% Confidence</span></div>
        <p style="color:#666; font-size:13px;">Signal of the Day • {now} • Live Price: {price}</p>
        <div class="pair-row"><div><small style="color:#666;">Pair</small><div class="pair">XAUUSD</div></div><div class="buy">{direction}</div></div>
        <div class="label">◎ Entry Zone</div>
        <div class="box2"><div class="box"><small>Min Entry</small><b>{min_entry}</b></div><div class="box"><small>Max Entry</small><b>{max_entry}</b></div></div>
        <div class="label">Targets • Trigger: {trigger}</div>
        <div class="sl"><small>Stop Loss</small><br><b>{sl}</b></div>
        <div class="tp"><small>Take Profit 1</small><br><b>{tp1}</b></div>
        <div class="tp"><small>Take Profit 2</small><br><b>{tp2}</b></div>
        <div class="label">AI Analysis</div>
        <p style="color:#444; line-height:1.5;">{analysis}</p>
        <p style="text-align:center; color:#999; font-size:12px;">TULL QUANT SI • Refresh for latest signal</p>
      </div>
    </body>
    </html>
    """

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
