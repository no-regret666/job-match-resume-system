import json
from .settings import ROOT
from .matcher import analyze
from .benchmark import metrics

JOBS = json.loads((ROOT / "data/chinese_cases.json").read_text(encoding="utf-8"))


def check_cases(with_cloud=False, *, check_context=True):
    results = []
    for group in JOBS:
        for expected, resume, reason in group["cases"]:
            result = analyze(resume, group["jd"], with_cloud, check_context=check_context)
            receipt = result["cloud"]
            if with_cloud and receipt["status"] != "success":
                raise RuntimeError(receipt["message"])
            if result["label"] is None:
                raise ValueError("中文回归样例缺少可判断的条件")
            results.append({"title": group["title"], "actual": result["label"], "expected": expected,
                            "score": result["score"], "reason": reason,
                            "cloud": {k: receipt.get(k) for k in ("model", "tokens", "latency_ms", "request_id")} if with_cloud else None})
    expected = [r["expected"] for r in results]
    return {"pairs": len(results), "positive": sum(expected), "negative": len(expected)-sum(expected),
            "metrics": metrics(expected, [r["actual"] for r in results]), "results": results}
