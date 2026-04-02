import psutil
import time
import requests

while True:
    data = {
        "cpu": psutil.cpu_percent(),
        "memory": psutil.virtual_memory().percent
    }

    try:
        requests.post("http://detector:5001/metrics", json=data)
    except:
        pass

    time.sleep(2)