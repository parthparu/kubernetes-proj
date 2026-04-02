from datetime import datetime, timezone
from flask import Flask, jsonify
import threading
import time

app = Flask(__name__)

memory = []
started_at = datetime.now(timezone.utc)


def leak():
    while True:
        memory.append("leak" * 10000)
        time.sleep(1)


@app.route("/")
def home():
    return jsonify({"status": "running"})


@app.route("/health")
def health():
    return jsonify({"status": "running"})


@app.route("/api/service")
def service_status():
    uptime = (datetime.now(timezone.utc) - started_at).total_seconds()
    return jsonify({
        "status": "running",
        "started_at": started_at.isoformat(),
        "uptime_seconds": uptime,
        "leak_iterations": len(memory),
    })


if __name__ == "__main__":
    t = threading.Thread(target=leak)
    t.start()
    app.run(host="0.0.0.0", port=5000)
