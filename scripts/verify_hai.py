"""Verify the running HAI web service on synthetic data, without loading a second model."""
from pathlib import Path
from datetime import datetime, timezone
from time import monotonic
import argparse
import json

import httpx

from app.hai_report import summarize
from app.cases import JOBS
from app.hai import MODEL

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"


def test_server(client, seconds):
    config = client.get("/api/model-info").raise_for_status().json()["runtime"]
    if config.get("backend") != "hai" or not config.get("configured") or config.get("model") != MODEL:
        raise RuntimeError("Only a configured local HAI deployment is supported.")
    start = monotonic()
    checks = []
    for job_id, group in enumerate(JOBS):
        for index, (expected, resume, _) in enumerate(group["cases"]):
            if monotonic() - start >= seconds:
                return checks
            pair = {"jd": group["jd"], "resume": resume, "use_cloud": True}
            result = client.post("/api/analyze", json=pair).raise_for_status().json()
            cloud = result["cloud"]
            if cloud.get("backend") != "hai" or cloud["model"] != MODEL:
                raise RuntimeError("Provider changed during verification.")
            valid = cloud["status"] == "success"
            checks.append({"job": job_id, "index": index, "expected": expected, "ok": valid,
                           "actual": result["label"] if valid else None, "score": result["score"] if valid else None,
                           "semantic": cloud.get("semantic"), "latency_ms": cloud.get("latency_ms"),
                           "device": cloud.get("device"), "tokens": cloud.get("tokens"), "error": cloud.get("message")})
            print(f"{len(checks):02d}  {group['title']}  {'OK' if valid else 'FALLBACK'}  "
                  f"{cloud.get('latency_ms', '-')} ms", flush=True)
            if not valid and len(checks) <= 2:
                return checks
    return checks


def diagnose():
    """Reproduce only failed built-in examples after stopping the service."""
    import os
    from app import hai
    from app.model_provider import preview, PROMPT, parse_advice
    report = json.loads((ARTIFACTS / "hai_evaluation.json").read_text(encoding="utf-8"))
    if not hai.configured() or os.environ.get("AI_BACKEND", "hai") != "hai":
        raise SystemExit("Only run on HAI with the local model installed.")
    from app.settings import CONFIG
    for row in report["checks"]:
        if row["ok"]:
            continue
        group = JOBS[row["job"]]
        cv = group["cases"][row["index"]][1]
        messages = [{"role": "system", "content": PROMPT},
                    {"role": "user", "content": json.dumps(preview(cv, group["jd"]), ensure_ascii=False)}]
        raw, tokens, gpu = hai.generate(messages, CONFIG["max_tokens"])
        print("Case", row["job"], row["index"], gpu, tokens, flush=True)
        try:
            parse_advice(raw)
            print("Valid now")
        except ValueError:
            print(raw[:1200], flush=True)


def main():
    parser = argparse.ArgumentParser(description="Use only the running HAI app with the bundled synthetic samples.")
    parser.add_argument("--seconds", type=int, default=600, help="Stop starting new cases after this time.")
    parser.add_argument("--diagnose", action="store_true", help="Stop service first. Re-run only failed synthetic inputs on the GPU.")
    args = parser.parse_args()
    if args.diagnose:
        return diagnose()
    if not 1 <= args.seconds <= 1200:
        raise SystemExit("Expected 1 to 1200 seconds.")
    with httpx.Client(base_url="http://127.0.0.1:8010", trust_env=False, timeout=150) as client:
        checks = test_server(client, args.seconds)
    stats = summarize(checks)
    report = {"utc": datetime.now(timezone.utc).isoformat(), **stats, "checks": checks}
    path = ARTIFACTS / "hai_evaluation.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(stats, indent=2))
    print("Saved", path)
    if stats["metrics"] is None:
        raise SystemExit("Incomplete evaluation. No aggregate classification score reported.")


if __name__ == "__main__":
    main()
