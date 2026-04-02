from datetime import datetime, timezone
import os

from flask import Flask, Response, jsonify
import docker
from kubernetes import client as k8s_client
from kubernetes import config as k8s_config
from kubernetes.client.exceptions import ApiException
import requests

app = Flask(__name__)

ORCHESTRATOR = os.environ.get("ORCHESTRATOR", "docker").lower()
SERVICE_NAME = os.environ.get("SERVICE_NAME", "service")
SERVICE_CONTAINER = os.environ.get("SERVICE_CONTAINER", "service_container")
DEPLOYMENT_NAME = os.environ.get("SERVICE_DEPLOYMENT", "service")
NAMESPACE = os.environ.get("POD_NAMESPACE", "default")

docker_client = None
apps_api = None
core_api = None
restart_count = 0
last_restart_at = None
last_restart_result = "none"

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Self-Healing Demo Control Room</title>
  <style>
    :root {
      --paper: #f6f1e8;
      --panel: rgba(255, 253, 249, 0.86);
      --ink: #14211f;
      --muted: #61706b;
      --accent: #ca5f2a;
      --good: #1f7a62;
      --warn: #a63d40;
      --line: rgba(20, 33, 31, 0.1);
      --shadow: 0 20px 44px rgba(37, 31, 25, 0.12);
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: "Avenir Next", "Segoe UI", sans-serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(202, 95, 42, 0.22), transparent 34%),
        radial-gradient(circle at top right, rgba(31, 122, 98, 0.16), transparent 28%),
        linear-gradient(135deg, #fbf6ee 0%, #ece2d3 100%);
    }
    .wrap {
      max-width: 1160px;
      margin: 0 auto;
      padding: 28px 18px 42px;
    }
    .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 26px;
      box-shadow: var(--shadow);
      backdrop-filter: blur(12px);
    }
    .hero { padding: 28px; }
    .eyebrow {
      margin: 0 0 10px;
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.18em;
      color: var(--good);
    }
    h1 {
      margin: 0;
      font-size: clamp(34px, 5vw, 62px);
      line-height: 0.94;
      max-width: 10ch;
    }
    .lead {
      max-width: 760px;
      margin: 18px 0 0;
      color: var(--muted);
      font-size: 18px;
      line-height: 1.5;
    }
    .statusbar {
      margin-top: 20px;
      display: inline-flex;
      align-items: center;
      gap: 10px;
      padding: 10px 14px;
      border-radius: 999px;
      background: rgba(20, 33, 31, 0.06);
      font-weight: 600;
    }
    .dot {
      width: 10px;
      height: 10px;
      border-radius: 999px;
      background: var(--good);
      box-shadow: 0 0 0 8px rgba(31, 122, 98, 0.12);
    }
    .layout {
      display: grid;
      grid-template-columns: 1.2fr 0.8fr;
      gap: 18px;
      margin-top: 18px;
    }
    .section { padding: 20px; }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 14px;
    }
    .card {
      padding: 18px;
      border-radius: 20px;
      background: rgba(255, 255, 255, 0.72);
      border: 1px solid rgba(20, 33, 31, 0.08);
    }
    .label {
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.14em;
      color: var(--muted);
      margin-bottom: 10px;
    }
    .value {
      margin: 0 0 6px;
      font-size: 34px;
      line-height: 1;
      font-weight: 700;
    }
    .hint {
      min-height: 36px;
      color: var(--muted);
      font-size: 14px;
      line-height: 1.4;
    }
    .actions {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }
    button {
      appearance: none;
      border: 0;
      border-radius: 18px;
      padding: 16px;
      font: inherit;
      font-weight: 700;
      cursor: pointer;
      transition: transform 120ms ease, opacity 120ms ease;
    }
    button:hover { transform: translateY(-1px); }
    button:disabled { opacity: 0.6; cursor: wait; transform: none; }
    .primary { background: var(--good); color: white; }
    .secondary { background: #18302d; color: white; }
    .accent { background: var(--accent); color: white; }
    .danger { background: var(--warn); color: white; }
    .eventlist {
      display: grid;
      gap: 12px;
      margin-top: 14px;
    }
    .event {
      padding: 14px 16px;
      border-radius: 16px;
      background: rgba(255, 255, 255, 0.72);
      border: 1px solid rgba(20, 33, 31, 0.08);
      display: flex;
      justify-content: space-between;
      gap: 12px;
    }
    .event strong {
      display: block;
      margin-bottom: 4px;
    }
    .event time {
      color: var(--muted);
      white-space: nowrap;
      font-size: 14px;
    }
    .banner {
      margin-top: 14px;
      padding: 12px 14px;
      border-radius: 14px;
      background: rgba(20, 33, 31, 0.06);
      color: var(--muted);
      min-height: 48px;
    }
    @media (max-width: 900px) {
      .layout { grid-template-columns: 1fr; }
    }
    @media (max-width: 600px) {
      .actions { grid-template-columns: 1fr; }
      .event { flex-direction: column; }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <section class="panel hero">
      <p class="eyebrow">Control room</p>
      <h1>Start it. Break it. Watch it recover.</h1>
      <p class="lead">
        This dashboard stays online while the service is stopped, restarted, or rescheduled, so the
        self-healing loop is easy to demonstrate in Docker or Kubernetes.
      </p>
      <div class="statusbar">
        <span class="dot"></span>
        <span id="headline">Connecting to live system...</span>
      </div>
    </section>

    <div class="layout">
      <section class="panel section">
        <div class="label">System Snapshot</div>
        <div class="grid">
          <article class="card">
            <div class="label">Service</div>
            <p class="value" id="service-status">--</p>
            <div class="hint" id="service-hint">Checking workload state.</div>
          </article>
          <article class="card">
            <div class="label">Uptime</div>
            <p class="value" id="service-uptime">--</p>
            <div class="hint">Resets whenever the service gets restarted.</div>
          </article>
          <article class="card">
            <div class="label">Leak Iterations</div>
            <p class="value" id="leak-count">--</p>
            <div class="hint">Higher numbers mean more intentional leak activity.</div>
          </article>
          <article class="card">
            <div class="label">Observed Memory</div>
            <p class="value" id="memory-value">--</p>
            <div class="hint">Latest telemetry received by the detector.</div>
          </article>
          <article class="card">
            <div class="label">Anomalies</div>
            <p class="value" id="anomaly-count">--</p>
            <div class="hint">How many times the detector flagged a breach.</div>
          </article>
          <article class="card">
            <div class="label">Restarts</div>
            <p class="value" id="restart-count">--</p>
            <div class="hint">Successful recoveries triggered by the controller.</div>
          </article>
        </div>
      </section>

      <section class="panel section">
        <div class="label">Live Controls</div>
        <div class="actions">
          <button class="primary" data-action="start">Start Service</button>
          <button class="danger" data-action="stop">Stop Service</button>
          <button class="secondary" data-action="restart">Restart Service</button>
          <button class="accent" data-action="trigger">Trigger Anomaly</button>
        </div>
        <div class="banner" id="action-status">Use the buttons to control the service without touching the terminal.</div>

        <div class="label" style="margin-top: 20px;">Live Story</div>
        <div class="eventlist" id="timeline"></div>
      </section>
    </div>
  </div>

  <script>
    function setText(id, value) {
      document.getElementById(id).textContent = value;
    }

    function formatAgo(iso) {
      if (!iso) return "--";
      const then = new Date(iso);
      const diff = Math.max(0, Date.now() - then.getTime());
      const secs = Math.floor(diff / 1000);
      if (secs < 5) return "just now";
      if (secs < 60) return secs + "s ago";
      const mins = Math.floor(secs / 60);
      if (mins < 60) return mins + "m ago";
      const hours = Math.floor(mins / 60);
      return hours + "h ago";
    }

    function formatDuration(secs) {
      if (secs === null || secs === undefined) return "--";
      const total = Math.max(0, Math.floor(secs));
      const mins = Math.floor(total / 60);
      const rem = total % 60;
      return mins ? mins + "m " + rem + "s" : rem + "s";
    }

    function renderTimeline(data) {
      const events = [];
      if (data.detector.last_metric_at) {
        events.push(["Telemetry reached detector", "Metrics are flowing through the pipeline.", data.detector.last_metric_at]);
      }
      if (data.detector.last_anomaly_at) {
        events.push(["Detector flagged an anomaly", "Memory crossed the threshold and recovery was requested.", data.detector.last_anomaly_at]);
      }
      if (data.controller.last_restart_at) {
        events.push(["Controller restarted the service", "The recovery action completed successfully.", data.controller.last_restart_at]);
      }
      if (data.service.started_at) {
        events.push(["Service currently running", "The app is live after the most recent start.", data.service.started_at]);
      }

      events.sort((a, b) => new Date(b[2]) - new Date(a[2]));
      const timeline = document.getElementById("timeline");
      if (!events.length) {
        timeline.innerHTML = '<div class="event"><div><strong>No events yet</strong><span>Start the service or trigger an anomaly to populate the story.</span></div></div>';
        return;
      }

      timeline.innerHTML = events.map((event) => `
        <div class="event">
          <div><strong>${event[0]}</strong><span>${event[1]}</span></div>
          <time>${formatAgo(event[2])}</time>
        </div>
      `).join("");
    }

    async function callAction(action) {
      const buttons = document.querySelectorAll("button");
      buttons.forEach((button) => { button.disabled = true; });
      setText("action-status", "Running " + action + "...");
      try {
        const response = await fetch("/api/action/" + action, { method: "POST" });
        const data = await response.json();
        setText("action-status", data.message);
        await refresh();
      } catch (error) {
        setText("action-status", "Action failed. Check that the controller is still running.");
      } finally {
        buttons.forEach((button) => { button.disabled = false; });
      }
    }

    async function refresh() {
      try {
        const response = await fetch("/api/dashboard");
        const data = await response.json();
        setText("service-status", data.service.status.toUpperCase());
        setText("service-uptime", formatDuration(data.service.uptime_seconds));
        setText("leak-count", String(data.service.leak_iterations));
        setText("memory-value", data.detector.last_memory_percent + "%");
        setText("anomaly-count", String(data.detector.anomalies_detected));
        setText("restart-count", String(data.controller.restart_count));
        setText(
          "headline",
          data.service.status === "running"
            ? "Dashboard online. Service is active and being watched."
            : "Dashboard online. Service is stopped, but you can start it from here."
        );
        setText(
          "service-hint",
          data.service.status === "running"
            ? "The app is alive and can be restarted without losing this page."
            : "The control room stays online because it runs separately from the leaking app."
        );
        renderTimeline(data);
      } catch (error) {
        setText("headline", "Controller dashboard lost contact with the system.");
      }
    }

    document.querySelectorAll("button").forEach((button) => {
      button.addEventListener("click", () => callAction(button.dataset.action));
    });

    refresh();
    setInterval(refresh, 1500);
  </script>
</body>
</html>"""


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def setup_clients():
    global docker_client, apps_api, core_api
    if ORCHESTRATOR == "kubernetes":
      k8s_config.load_incluster_config()
      apps_api = k8s_client.AppsV1Api()
      core_api = k8s_client.CoreV1Api()
    else:
      docker_client = docker.from_env()


def read_detector_state():
    fallback = {
        "threshold": 80,
        "last_memory_percent": 0,
        "anomalies_detected": 0,
        "last_metric_at": None,
        "last_anomaly_at": None,
    }
    try:
        response = requests.get("http://detector:5001/status", timeout=1)
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        return fallback


def read_service_state_docker():
    try:
        container = docker_client.containers.get(SERVICE_CONTAINER)
        container.reload()
    except docker.errors.NotFound:
        return {"status": "missing", "started_at": None, "uptime_seconds": None, "leak_iterations": 0}

    if container.status != "running":
        return {"status": container.status, "started_at": None, "uptime_seconds": None, "leak_iterations": 0}

    return read_service_http_status()


def read_service_state_kubernetes():
    try:
        deployment = apps_api.read_namespaced_deployment(name=DEPLOYMENT_NAME, namespace=NAMESPACE)
        desired = deployment.spec.replicas or 0
        ready = deployment.status.ready_replicas or 0
    except ApiException:
        return {"status": "missing", "started_at": None, "uptime_seconds": None, "leak_iterations": 0}

    if desired == 0:
        return {"status": "stopped", "started_at": None, "uptime_seconds": None, "leak_iterations": 0}

    if ready == 0:
        return {"status": "starting", "started_at": None, "uptime_seconds": None, "leak_iterations": 0}

    return read_service_http_status()


def read_service_http_status():
    try:
        response = requests.get(f"http://{SERVICE_NAME}:5000/api/service", timeout=1)
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        return {"status": "starting", "started_at": None, "uptime_seconds": None, "leak_iterations": 0}


def read_service_state():
    if ORCHESTRATOR == "kubernetes":
        return read_service_state_kubernetes()
    return read_service_state_docker()


def restart_service():
    global restart_count, last_restart_at, last_restart_result
    if ORCHESTRATOR == "kubernetes":
        pods = core_api.list_namespaced_pod(namespace=NAMESPACE, label_selector=f"app={DEPLOYMENT_NAME}")
        deleted = 0
        for pod in pods.items:
            core_api.delete_namespaced_pod(name=pod.metadata.name, namespace=NAMESPACE)
            deleted += 1
        if deleted == 0:
            raise RuntimeError("no service pod found to restart")
    else:
        docker_client.containers.get(SERVICE_CONTAINER).restart()

    restart_count += 1
    last_restart_at = now_iso()
    last_restart_result = "success"


def scale_service(replicas):
    if ORCHESTRATOR == "kubernetes":
        apps_api.patch_namespaced_deployment_scale(
            name=DEPLOYMENT_NAME,
            namespace=NAMESPACE,
            body={"spec": {"replicas": replicas}},
        )
        return

    container = docker_client.containers.get(SERVICE_CONTAINER)
    if replicas == 0:
        container.stop()
    else:
        container.start()


setup_clients()


@app.route("/")
def home():
    return Response(PAGE, mimetype="text/html")


@app.route("/restart")
def restart():
    global last_restart_result
    print(f"Restart requested via {ORCHESTRATOR} controller")
    try:
        restart_service()
        return "Restarted"
    except Exception as exc:
        last_restart_result = f"failed: {exc}"
        print(f"Restart failed: {exc}")
        return "Restart failed", 500


@app.route("/status")
def status():
    return jsonify({
        "orchestrator": ORCHESTRATOR,
        "restart_count": restart_count,
        "last_restart_at": last_restart_at,
        "last_restart_result": last_restart_result,
    })


@app.route("/api/dashboard")
def dashboard():
    return jsonify({
        "service": read_service_state(),
        "detector": read_detector_state(),
        "controller": {
            "orchestrator": ORCHESTRATOR,
            "restart_count": restart_count,
            "last_restart_at": last_restart_at,
            "last_restart_result": last_restart_result,
        },
    })


@app.route("/api/action/<action>", methods=["POST"])
def action(action):
    global last_restart_result
    try:
        if action == "start":
            scale_service(1)
            return jsonify({"message": f"Service start requested through {ORCHESTRATOR}."})
        if action == "stop":
            scale_service(0)
            return jsonify({"message": f"Service stopped through {ORCHESTRATOR}. Dashboard stays online."})
        if action == "restart":
            restart_service()
            return jsonify({"message": f"Service restarted through {ORCHESTRATOR}."})
        if action == "trigger":
            requests.post("http://detector:5001/metrics", json={"cpu": 1, "memory": 99}, timeout=1)
            return jsonify({"message": "Synthetic anomaly sent to detector."})
    except Exception as exc:
        last_restart_result = f"failed: {exc}"
        return jsonify({"message": f"Action failed: {exc}"}), 500

    return jsonify({"message": "Unknown action."}), 404


app.run(host="0.0.0.0", port=5002)
