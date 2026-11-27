import os
import threading
import time
from flask import Flask, request, jsonify
import requests

app = Flask(__name__)

DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK_URL", "")

def send_discord(msg):
    if not DISCORD_WEBHOOK:
        print("No webhook set, would send:", msg)
        return
    try:
        requests.post(DISCORD_WEBHOOK, json={"content": msg}, timeout=10)
    except Exception as e:
        print("【entity-Discord¦canonical_name=Discord】 error:", e)

@app.route("/")
def home():
    return "Tull Quant SI is ALIVE", 200

@app.route("/webhook", methods=["POST"])
def webhook():
    try:
        data = request.get_json(force=True, silent=True) or {}
        symbol = data.get("symbol", "UNKNOWN")
        price = data.get("price", "?")
        msg = f"🚨 **TRADINGVIEW ALERT**\nSymbol: `{symbol}`\nPrice: `{price}`\nTull is checking..."
        send_discord(msg)
        # Try to run brain if it exists
        try:
            from brain import analyze
            result = analyze(symbol, price)
            send_discord(result)
        except Exception as e:
            print("Brain error:", e)
        return jsonify({"status": "ok"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def watchlist_loop():
    # Sends a heartbeat every 6 hours so you know Tull is alive
    while True:
        time.sleep(6 * 60 * 60)
        send_discord("✅ **TULL WATCHLIST CHECK**\nTull is alive on Fly.io. Waiting for TradingView signals...")

if __name__ == "__main__":
    threading.Thread(target=watchlist_loop, daemon=True).start()
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port)
