#!/usr/bin/env python3
import os
import threading
import time
from flask import Flask, jsonify, send_from_directory
from scanner import Scanner

app = Flask(__name__, static_folder="../frontend/build", static_url_path="")

scanner = Scanner(max_price_inr=5.0, batch_size=100)

def start_scanner():
    scanner.start_all()

t = threading.Thread(target=start_scanner, daemon=True)
t.start()

@app.route("/api/prices")
def api_prices():
    return jsonify(scanner.get_prices_snapshot())

@app.route("/api/hikes")
def api_hikes():
    return jsonify(scanner.get_hikes_report())

@app.route("/api/whales")
def api_whales():
    return jsonify(scanner.get_whale_alerts())

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    build_dir = os.path.join(os.path.dirname(__file__), "..", "frontend", "build")
    if path and os.path.exists(os.path.join(build_dir, path)):
        return send_from_directory(build_dir, path)
    index_path = os.path.join(build_dir, "index.html")
    if os.path.exists(index_path):
        return send_from_directory(build_dir, "index.html")
    return jsonify({"status":"backend running"})

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5001"))
    print("Starting Flask on port", port)
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
