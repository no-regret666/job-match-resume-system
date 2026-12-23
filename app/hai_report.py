"""Summaries of synthetic HAI measurements. Never expose prompts or arbitrary log files."""
from datetime import datetime
import json
from math import ceil
from statistics import median

from .benchmark import metrics
from .cases import JOBS
from .hai import MODEL
from .settings import ROOT

REPORT = ROOT / 'artifacts' / 'hai_evaluation.json'


def summarize(checks):
    times = sorted(r["latency_ms"] for r in checks if r["ok"])
    total = sum(len(job["cases"]) for job in JOBS)
    stats = {"model": MODEL, "device": sorted({r["device"] for r in checks if r["ok"]}),
             "planned": total, "requested": len(checks), "completed": len(times),
             "fallback": len(checks) - len(times), "metrics": None}
    if times:
        stats.update(median_ms=median(times), p95_ms=times[ceil(len(times)*.95)-1])
    if len(times) == total and all(r["actual"] in (0, 1) for r in checks):
        stats["metrics"] = metrics([r["expected"] for r in checks], [r["actual"] for r in checks])
    return stats


def latest(path=REPORT):
    """Show only a verified summary, including explicit counts for incomplete evaluations."""
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        checks = report["checks"]
        expected = [(job, i, case[0]) for job, group in enumerate(JOBS)
                    for i, case in enumerate(group['cases'])]
        if not checks or [(c['job'], c['index'], c['expected']) for c in checks] != expected[:len(checks)]:
            return None
        for c in checks:
            if not isinstance(c["ok"], bool):
                return None
            if c['ok'] and (not isinstance(c['device'], str) or type(c["latency_ms"]) is not int or c["latency_ms"] < 0):
                return None
        stats = summarize(checks)
        if any(report[k] != value for k, value in stats.items()):
            return None
        return {**stats, "utc": datetime.fromisoformat(report["utc"]).isoformat()}
    except (OSError, KeyError, TypeError, ValueError):
        return None
