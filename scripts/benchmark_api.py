"""Sequential in-process API benchmark, excluding uploads, network and cloud."""
from fastapi.testclient import TestClient
from app.cases import JOBS
from app.main import app
from app.settings import ROOT
from time import perf_counter_ns
import os
import json
import platform

if __name__ == "__main__":
    os.environ.update(DEMO_PASSWORD="",REQUIRE_AUTH="0")
    with TestClient(app) as client:
        def request(i):
            job = JOBS[i % len(JOBS)]
            body = {"resume": job["cases"][(i // len(JOBS)) % 4][1], "jd": job["jd"]}
            start = perf_counter_ns()
            res = client.post("/api/analyze", json=body)
            ms = (perf_counter_ns()-start)/1e6
            res.raise_for_status()
            assert res.json()["cloud"]["status"] == "off"
            return ms
        for i in range(20):
            request(i)
        times = sorted(request(i) for i in range(400))
    result = {"mode":"FastAPI TestClient, local, concurrency=1", "os":platform.system(), "arch":platform.machine(),
              "python":platform.python_version(), "warmup":20, "requests":len(times), "success":len(times),
              "p50_ms":round(times[199],2),"p95_ms":round(times[379],2)}
    print(result)
    (ROOT/"artifacts/performance.json").write_text(json.dumps(result, indent=2)+"\n")
