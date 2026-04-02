from datetime import datetime, timezone
from flask import Flask, jsonify, request
import requests

app = Flask(__name__)

THRESHOLD = 80
last_memory = 0
last_metric_at = None
last_anomaly_at = None
anomalies_detected = 0

@app.route("/metrics", methods=["POST"])
def metrics():
    global last_memory, last_metric_at, last_anomaly_at, anomalies_detected
    data = request.json
    memory = data["memory"]
    now = datetime.now(timezone.utc)
    last_memory = memory
    last_metric_at = now.isoformat()

    print(f"Memory: {memory}")

    if memory > THRESHOLD:
        print("Anomaly Detected")
        anomalies_detected += 1
        last_anomaly_at = now.isoformat()
        try:
            requests.get("http://controller:5002/restart")
        except:
            pass

    return "OK"

@app.route("/status")
def status():
    return jsonify({
        "threshold": THRESHOLD,
        "last_memory_percent": last_memory,
        "anomalies_detected": anomalies_detected,
        "last_metric_at": last_metric_at,
        "last_anomaly_at": last_anomaly_at,
    })

app.run(host="0.0.0.0", port=5001)
