"""Fit L2 logistic regression, tune on validation, then score untouched jobs."""
from pathlib import Path
import json
import numpy as np
from app.benchmark import read_rows, predict, metrics, TABLE, REPORT, MODEL, digest
from app.features import FEATURES


def fit(rows, columns=FEATURES):
    x = np.array([r[3][:len(columns)] for r in rows])
    y = np.array([r[2] for r in rows])
    mean, scale = x.mean(0), x.std(0).clip(1e-8)
    design = np.column_stack([np.ones(len(x)), (x-mean)/scale])
    beta = np.zeros(design.shape[1])
    penalty = np.diag([0.] + [1.]*len(columns))
    for _ in range(50):  # Newton's method, unpenalized intercept
        p = 1/(1+np.exp(-np.clip(design @ beta, -40, 40)))
        gradient = design.T @ (p-y) + penalty @ beta
        hessian = (design.T * (p*(1-p))) @ design + penalty
        step = np.linalg.solve(hessian, gradient)
        beta -= step
        if np.linalg.norm(step) < 1e-9:
            break
    weights = beta[1:]/scale
    return {"features": list(columns), "weights": weights.round(10).tolist(),
            "bias": round(float(beta[0] - mean @ weights), 10)}


def evaluate(groups, scorer):
    scores = [scorer(r[3]) for r in groups["validation"]]
    labels = [r[2] for r in groups["validation"]]
    threshold = max([i/100 for i in range(1, 100)],
                    key=lambda t: metrics(labels, [x >= t for x in scores])["f1"])
    test = groups["test"]
    return {"threshold": threshold, **metrics([r[2] for r in test], [scorer(r[3]) >= threshold for r in test])}


def save(path: Path, obj):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    groups = read_rows()
    model = fit(groups["train"])
    lr = evaluate(groups, lambda x: predict(x, model))
    baseline = evaluate(groups, lambda x: x[0])
    contextual = fit(groups["train"], (*FEATURES, "job_prior"))
    contextual_eval = evaluate(groups, lambda x: predict(x, contextual))
    save(MODEL, {**model, "threshold": lr["threshold"], "contextual": {**contextual, "threshold": contextual_eval["threshold"]}})
    report = {"dataset_sha256": digest(TABLE), "model_sha256": digest(MODEL),
              "shared_resumes_train_test": len({r[0] for r in groups["train"]} & {r[0] for r in groups["test"]}),
              "baseline": baseline, "logistic": lr, "contextual": contextual_eval}
    save(REPORT, report)
    print(report)


if __name__ == "__main__":
    main()
