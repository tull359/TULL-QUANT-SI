# TULL QUANT SI - main.py - FIXED
import os
from flask import Flask, jsonify, request, render_template_string
from price_feed import get_price, get_all_prices
from brain import analyze

app = Flask(__name__)

PAIRS = ["XAUUSD", "EURUSD", "GBPUSD", "EURJPY", "GBPJPY", "USDJPY", "BTCUSD"]

def load_html():
    if os.path.exists("index.html"):
        with open("index.html") as f:
            return f.read()
    return "<h1>TULL QUANT SI - index.html missing - re-upload index.html</h1>"

@app.route("/")
def home():
    return render_template_string(load_html())

@app.route("/api/signal")
def signal():
    pair = request.args.get("pair", "XAUUSD")
    return jsonify(analyze(pair))

@app.route("/api/all")
def all_signals():
    out = {}
    for p in PAIRS:
        try:
            out[p] = analyze(p)
        except Exception as e:
            out[p] = {"pair": p, "price": 0, "signal": "WAIT", "signal_display": "WAIT", "reason": str(e), "conf": 0, "entry_level": None}
    return jsonify(out)

@app.route("/api/prices")
def prices():
    return jsonify(get_all_prices())

@app.route("/api/price")
def price():
    pair = request.args.get("pair", "XAUUSD")
    return jsonify({"pair": pair, "price": get_price(pair)})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
