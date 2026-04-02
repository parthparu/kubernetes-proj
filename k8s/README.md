# Kubernetes Runbook

This folder runs the same demo on Kubernetes instead of Docker Compose.

## What changes in Kubernetes

- `service` stays the intentionally leaking Flask app.
- `telemetry` still pushes memory samples into `detector`.
- `detector` still decides when memory crosses the threshold.
- `controller` now talks to the Kubernetes API instead of the Docker socket.
- A restart in Kubernetes means deleting the `service` pod so the Deployment recreates it.
- Start and stop actions scale the `service` Deployment between `1` and `0`.

## Build images

Build the same images first:

```bash
cd /Users/parth/Desktop/dc
docker build -t dc-service:latest ./service
docker build -t dc-detector:latest ./analyzer
docker build -t dc-controller:latest ./controller
docker build -t dc-telemetry:latest ./telemetry
```

If your cluster does not share Docker Desktop's image store, load them into the cluster using the tool for your local setup.

Examples:

```bash
kind load docker-image dc-service:latest dc-detector:latest dc-controller:latest dc-telemetry:latest
```

```bash
minikube image load dc-service:latest dc-detector:latest dc-controller:latest dc-telemetry:latest
```

## Apply manifests

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/rbac.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/detector.yaml
kubectl apply -f k8s/telemetry.yaml
kubectl apply -f k8s/controller.yaml
```

## Open the dashboard

```bash
kubectl port-forward -n self-healing-demo svc/controller 8000:5002
```

Then open `http://localhost:8000`.

## Verify the demo

Check workloads:

```bash
kubectl get pods -n self-healing-demo -w
```

If you want to trigger the anomaly from the command line instead of the UI:

```bash
kubectl exec -n self-healing-demo deploy/detector -- python -c "import requests; requests.post('http://detector:5001/metrics', json={'cpu': 1, 'memory': 99})"
```

## Cleanup

```bash
kubectl delete namespace self-healing-demo
```
