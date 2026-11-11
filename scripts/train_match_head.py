"""Train a lightweight supervised head on frozen BGE embeddings.

This is task adaptation, not pretraining the encoder from scratch. The encoder
weights remain the published checkpoint; only the logistic head is trained from
our reviewed positive/negative pairs.
"""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.linear_model import LogisticRegression


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="data/match_samples.jsonl")
    parser.add_argument("--output", default="artifacts/match_head.joblib")
    parser.add_argument("--model", default="BAAI/bge-small-zh-v1.5")
    args = parser.parse_args()
    rows = [json.loads(line) for line in Path(args.data).read_text(encoding="utf-8").splitlines() if line.strip()]
    texts = [("、".join(row["resume_skills"]), "、".join(row["jd_skills"])) for row in rows]
    encoder = SentenceTransformer(args.model)
    resume_vectors = encoder.encode([a for a, _ in texts], normalize_embeddings=True)
    jd_vectors = encoder.encode([b for _, b in texts], normalize_embeddings=True)
    # One scalar feature keeps the task head auditable and easy to recalibrate.
    features = np.array([[float(np.dot(left, right))] for left, right in zip(resume_vectors, jd_vectors)])
    labels = np.array([row["label"] for row in rows])
    if len(set(labels.tolist())) < 2:
        raise ValueError("training data must contain both positive and negative labels")
    head = LogisticRegression(class_weight="balanced", random_state=42).fit(features, labels)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(head, output)
    print(json.dumps({"output": str(output), "rows": len(rows), "labels": {"positive": int(labels.sum()), "negative": int((labels == 0).sum())}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
