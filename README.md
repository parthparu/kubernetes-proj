# Self-Healing Infrastructure Demo

This project demonstrates a simple self-healing system using Python services, Docker, and Kubernetes.

The idea is:

- a service intentionally leaks memory
- telemetry collects runtime metrics
- a detector checks whether memory crosses a threshold
- a controller triggers recovery
- a browser dashboard shows the whole flow live

## Architecture

The project has 4 services:

1. `service`
   - Flask app that intentionally leaks memory over time
   - exposes a small API so the dashboard can read its uptime and leak count

2. `telemetry`
   - collects system CPU and memory stats periodically
   - sends those metrics to the detector

3. `detector`
   - receives metrics
   - checks whether memory is above the configured threshold
   - if the threshold is crossed, it calls the controller

4. `controller`
   - serves the UI dashboard
   - shows service state, anomalies, and restarts
   - can start, stop, restart, and trigger an anomaly
   - works in both Docker mode and Kubernetes mode

## What This Proves

This demo shows a basic self-healing loop:

1. the application becomes unhealthy because memory usage rises
2. telemetry observes the problem
3. detector identifies the anomaly
4. controller triggers recovery
5. the application comes back online

In a real production system, Kubernetes would typically handle recovery more natively through probes and pod management, but this project makes the flow easy to see and explain.

## Run With Docker Compose

This is the easiest way to run the demo locally.

### Start

```bash
cd /Users/parth/Desktop/dc
docker compose down --remove-orphans
docker rm -f telemetry detector controller service_container 2>/dev/null || true
docker compose up --build -d
```

### Open the UI

Open:

`http://localhost:8000`

### What you can do in the UI

- Start Service
- Stop Service
- Restart Service
- Trigger Anomaly

The dashboard stays alive because it runs in the `controller` service, not in the leaking app itself.

### Stop

```bash
cd /Users/parth/Desktop/dc
docker compose down
```

## Run With Kubernetes

This project also includes Kubernetes manifests in the `k8s/` folder.

### Prerequisites

- Docker Desktop with Kubernetes enabled, or another local Kubernetes cluster
- `kubectl` configured to talk to that cluster

Check your cluster:

```bash
kubectl cluster-info
kubectl get nodes
```

### Build images

```bash
cd /Users/parth/Desktop/dc
docker build -t dc-service:latest ./service
docker build -t dc-detector:latest ./analyzer
docker build -t dc-controller:latest ./controller
docker build -t dc-telemetry:latest ./telemetry
```

If your cluster does not automatically see local Docker images, load them into the cluster.

Examples:

```bash
kind load docker-image dc-service:latest dc-detector:latest dc-controller:latest dc-telemetry:latest
```

```bash
minikube image load dc-service:latest dc-detector:latest dc-controller:latest dc-telemetry:latest
```

### Deploy

```bash
cd /Users/parth/Desktop/dc
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/rbac.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/detector.yaml
kubectl apply -f k8s/telemetry.yaml
kubectl apply -f k8s/controller.yaml
```

### Open the UI

```bash
kubectl port-forward -n self-healing-demo svc/controller 8000:5002
```

Then open:

`http://localhost:8000`

### Cleanup

```bash
kubectl delete namespace self-healing-demo
```

## Useful Commands

### Watch Docker containers

```bash
cd /Users/parth/Desktop/dc
docker compose ps
docker compose logs -f
```

### Watch Kubernetes pods

```bash
kubectl get pods -n self-healing-demo -w
```

### Watch detector logs

```bash
kubectl logs -n self-healing-demo deploy/detector -f
```

### Watch controller logs

```bash
kubectl logs -n self-healing-demo deploy/controller -f
```

## Demo Flow

A clean way to demonstrate the project:

1. open the UI
2. show that the service is running
3. trigger an anomaly
4. show the anomaly count increasing
5. show the restart count increasing
6. explain that the service recovered automatically

## Repo Structure

```text
service/      leaking Flask app
telemetry/    metrics collector
analyzer/     anomaly detector
controller/   dashboard and recovery controller
k8s/          Kubernetes manifests
```
