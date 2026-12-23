"""One synthetic pair. Never store credentials or a user's actual resume."""
from datetime import datetime, timezone
import json
from app.cases import JOBS
from app.matcher import analyze
from app.model_provider import info
from app.settings import ROOT


def check():
    config = info()
    if not config["configured"]:
        raise SystemExit(config["hint"])
    job = JOBS[0]
    result = analyze(job["cases"][0][1], job["jd"], True)
    cloud = result["cloud"]
    if cloud["status"] != "success":
        raise SystemExit(cloud["message"])
    now = datetime.now(timezone.utc)
    record = {"checked_at": now.isoformat(), "case": job["title"], "case_index": 0,
              "score": result["score"], "cloud": cloud}
    path = ROOT / "artifacts" / ("cloud_check_" + now.strftime("%Y%m%dT%H%M%SZ") + ".json")
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(cloud["platform"], cloud["model"], cloud.get("device") or cloud["request_id"],
          cloud["latency_ms"], "ms", cloud["tokens"], "tokens")
    print(cloud["reason"], cloud["rewrite"])
    print("本次自测记录", path)


if __name__ == "__main__":
    check()
