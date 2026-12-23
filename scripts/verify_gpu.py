"""Replay a frozen classifier on the isolated test set with PyTorch alone."""
import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]


def verify(device):
    import torch
    if device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA is unavailable. Activate the course PyTorch environment before retrying.")
    report = json.loads((ROOT / "artifacts/evaluation.json").read_text(encoding="utf-8"))
    source = ROOT / "data/pairs.csv"
    model = ROOT / "artifacts/match_head.json"
    for path, key in [(source, "dataset_sha256"), (model, "model_sha256")]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != report[key]:
            raise SystemExit("Model or dataset differs from the evaluation. Rebuild before checking.")
    head = json.loads(model.read_text(encoding="utf-8"))
    with source.open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == "test"]
    x = torch.tensor([[float(r[key]) for key in head["features"]] for r in rows],
                     device=device, dtype=torch.float64)
    w = torch.tensor(head["weights"], device=device, dtype=torch.float64)
    y = torch.tensor([int(r["label"]) for r in rows], device=device, dtype=torch.bool)
    def predict():
        return torch.sigmoid(x @ w + head["bias"]) >= head["threshold"]
    predict()
    if device == "cuda":
        torch.cuda.synchronize()
    start = perf_counter()
    pred = predict()
    if device == "cuda":
        torch.cuda.synchronize()
    ms = round((perf_counter() - start)*1000, 4)
    stats = {name: int(mask.sum().item()) for name, mask in [
        ("tp", pred & y), ("fp", pred & ~y), ("tn", ~pred & ~y), ("fn", ~pred & y)]}
    if not all(report["logistic"][k] == val for k, val in stats.items()):
        raise SystemExit("Predictions disagree with the saved confusion matrix.")
    stats["f1"] = round(2*stats["tp"] / (2*stats["tp"]+stats["fp"]+stats["fn"]), 4)
    result = {"utc": datetime.now(timezone.utc).isoformat(), "device": str(x.device),
              "hardware": torch.cuda.get_device_name(0) if device == "cuda" else "CPU",
              "torch": str(torch.__version__), "test_pairs": len(rows), "classifier": "logistic",
              "threshold": head["threshold"], "batch_inference_ms": ms, **stats}
    print(json.dumps(result, indent=2))
    (ROOT / f"artifacts/verify_{device}.json").write_text(json.dumps(result, indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu", action="store_true", help="Run CPU compatibility check only.")
    verify("cpu" if parser.parse_args().cpu else "cuda")
