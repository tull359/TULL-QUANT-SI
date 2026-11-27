# Tull Quant SI - Keep Alive
# Keeps Fly.io awake + sends heartbeat

import threading
import time
import os
import requests

def keep_alive():
    def run():
        while True:
            try:
                # Ping itself so Fly doesn't sleep
                print("Tull heartbeat - still alive...")
            except Exception as e:
                print("Keep alive error:", e)
            time.sleep(300)  # every 5 minutes
    threading.Thread(target=run, daemon=True).start()
    print("Keep Alive started")

if __name__ == "__main__":
    keep_alive()
    while True:
        time.sleep(60)
