"""Independent, offline English pair classifier. No resume text in the artifact."""
import csv
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path
from .features import FEATURES, document, pair_features
from .settings import ROOT

TABLE = ROOT / "data/pairs.csv"
REPORT = ROOT / "artifacts/evaluation.json"
MODEL = ROOT / "artifacts/match_head.json"


def digest(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows():
    with TABLE.open(encoding="utf-8") as f:
        groups = {"train": [], "validation": [], "test": []}
        seen, jobs = set(), {}
        for row in csv.DictReader(f):
            cv, job, split = row["resume_id"], row["job_id"], row["split"]
            features = [float(row[k]) for k in (*FEATURES,"job_prior")]
            if (not cv or not job or row['label'] not in ('0', '1') or
                    (cv, job) in seen or jobs.setdefault(job, split) != split or
                    not all(0 <= x <= 1 for x in features)):
                raise ValueError("Invalid features, duplicate pair, or JD leakage")
            seen.add((cv, job))
            groups[split].append((cv, job, int(row["label"]), features))
        return groups


def counts(rows):
    n = len(rows)
    positive = sum(r[2] for r in rows)
    return {"pairs": n, "positive": positive, "negative": n-positive,
            "resumes": len({r[0] for r in rows}), "jobs": len({r[1] for r in rows})}


def metrics(expected, predicted):
    tp = sum(bool(y and p) for y, p in zip(expected, predicted))
    fp = sum(bool(not y and p) for y, p in zip(expected, predicted))
    fn = sum(bool(y and not p) for y, p in zip(expected, predicted))
    tn = len(expected)-tp-fp-fn
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "accuracy": round((tp+tn)/len(expected), 4), "precision": round(tp/max(1,tp+fp), 4),
            "recall": round(tp/max(1,tp+fn), 4), "f1": round(2*tp/max(1, 2*tp+fp+fn), 4)}


def predict(features, model):
    z = sum(x * w for x, w in zip(features, model["weights"])) + model["bias"]
    return 1 / (1+math.exp(-z))


@lru_cache(maxsize=1)
def summary():
    groups = read_rows()
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    totals = counts(sum(groups.values(), []))
    return {**totals, "split": {name: counts(rows) for name, rows in groups.items()},
            "source": json.loads((ROOT/"data/source.json").read_text(encoding="utf-8")),
            "report": report if report["dataset_sha256"] == digest(TABLE) and report["model_sha256"] == digest(MODEL) else None}


def classify(resume, jd):
    model = json.loads(MODEL.read_text(encoding="utf-8"))
    features = pair_features(document(resume), document(jd))
    probability = predict(features, model)
    return {"score": round(probability*100, 1), "threshold": model["threshold"],
            "label": int(probability >= model["threshold"])}
