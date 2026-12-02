# TULL QUANT SI - main.py - FULL FILE
import os
from flask import Flask, jsonify, request, render_template_string
from price_feed import get_price, get_all_prices
from brain import analyze

app = Flask(__name__)

def load_html():
    if os.path.exists("index.html"):
        with open("index.html") as f:
            return f.read()
    return "<h1>TULL QUANT SI - index.html missing - re-upload index.html</h1>"

HTML = load_html()

@app.route("/")
def home():
    return render_template_string(load_html())

@app.route("/api/signal")
def signal():
    pair = request.args.get("pair", "XAUUSD")
    return jsonify(analyze(pair))

@app.route("/api/prices")
def prices():
    return jsonify(get_all_prices())

@app.route("/api/price")
def price():
    pair = request.args.get("pair", "XAUUSD")
    return jsonify({"pair": pair, "price": get_price(pair)})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
