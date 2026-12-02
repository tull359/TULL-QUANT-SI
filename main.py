# TULL QUANT SI - main.py - FULL FILE
from flask import Flask, jsonify, request, render_template_string
from price_feed import get_price, get_all_prices
from brain import analyze

app = Flask(__name__)

HTML = open("index.html").read() if __import__("os").path.exists("index.html") else "<h1>TULL QUANT SI - index.html missing</h1>"

@app.route("/")
def home():
    return render_template_string(HTML)

@app.route("/api/signal")
def signal():
    pair = request.args.get("pair", "XAUUSD")
    data = analyze(pair)
    return jsonify(data)

@app.route("/api/prices")
def prices():
    return jsonify(get_all_prices())

@app.route("/api/price")
def price():
    pair = request.args.get("pair", "XAUUSD")
    p = get_price(pair)
    return jsonify({"pair": pair, "price": p})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
