"""Reconstruct the non-text feature table from the pinned public CSV files."""
from collections import Counter, defaultdict
from pathlib import Path
import math
import argparse
import csv
import hashlib
import json
import random
import re
import tempfile
from urllib.request import urlretrieve

from app.features import document, pair_features, clean, FEATURES
from app.settings import ROOT

SOURCE = "https://huggingface.co/datasets/cnamuangtoun/resume-job-description-fit"
REVISION = "08978e21714984bb417547d2c0f9b477f5298163"
HASHES = {"train": "b86fa488a21258015de1750633a9ac410f701ff96bf533f68978dbe3adec6d40",
          "test": "f3c48f4cc3559bf192ebb9c241a30c601b5b8b3eee6f1656dd4d26dfd4b0887a"}


def prepare(directory: Path):
    docs, ids = {}, {"R": {}, "J": {}}
    pairs, source_split = defaultdict(list), {}
    labels = Counter()
    invalid = 0

    def identify(text, kind):
        key = re.sub(r"\s+", "", clean(text).casefold())
        if key not in ids[kind]:
            index = f"{kind}{len(ids[kind])+1:04}"
            ids[kind][key] = index
            docs[index] = document(text)
        return ids[kind][key]

    for split, sha in HASHES.items():
        path = directory / f"{split}.csv"
        if not path.exists():
            urlretrieve(f"{SOURCE}/resolve/{REVISION}/{path.name}", path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError("Unexpected data version or incomplete download")
        with path.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                cv, jd, label = row["resume_text"], row["job_description_text"], row["label"]
                labels[label] += 1
                if min(len(clean(cv)), len(clean(jd))) < 40 or label not in {"Good Fit", "No Fit", "Potential Fit"}:
                    invalid += 1
                    continue
                resume, job = identify(cv, "R"), identify(jd, "J")
                if source_split.setdefault(job, split) != split:
                    raise ValueError("Overlap in source JD split")
                pairs[resume, job].append(label)

    jobs = sorted(j for j, s in source_split.items() if s == "train")
    random.Random(42).shuffle(jobs)
    validation = set(jobs[:round(len(jobs)*0.2)])
    records, excluded = [], Counter(invalid=invalid)
    for (resume, job), group in pairs.items():
        if len(set(group)) > 1:
            excluded["conflict"] += len(group)
            continue
        excluded["duplicates"] += len(group)-1
        if group[0] == "Potential Fit":
            excluded["ambiguous"] += 1
            continue
        features = pair_features(docs[resume], docs[job])
        split = "validation" if job in validation else source_split[job]
        records.append([resume, job, split, int(group[0] == "Good Fit"), *features])
    # A separate comparison model uses a leave-one-job-out prior.
    # Its reference pool contains training jobs only. It never sees a CV ID as a feature.
    from app.features import cosine
    history = defaultdict(list)
    for _, job, split, label, *_ in records:
        if split == "train":
            history[job].append(label)
    df = Counter(word for job in history for word in docs[job][0])
    def vector(job):
        return Counter({w: (1+math.log(n))*math.log((len(history)+1)/(df[w]+1))
                        for w, n in docs[job][0].items() if df[w] >= 2})
    vectors = {job: vector(job) for job in source_split}
    prior = {}
    for job, vec in vectors.items():
        near = sorted(((cosine(vec, vectors[other]), other) for other in history if job != other), reverse=True)[:8]
        prior[job] = round(sum(sim*sum(history[j]) / len(history[j]) for sim,j in near) /
                           max(sum(sim for sim,j in near), 1e-9), 6)
    for row in records:
        row.append(prior[row[1]])
    out = ROOT / "data"
    with (out/"pairs.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["resume_id", "job_id", "split", "label", *FEATURES, "job_prior"])
        writer.writerows(records)
    meta = dict(source=SOURCE, revision=REVISION, sha256=HASHES, raw_labels=labels, excluded=excluded,
                original_jobs=len(ids["J"]), original_resumes=len(ids["R"]), seed=42)
    assert sum(labels.values()) == len(records) + sum(excluded.values())
    (out/"source.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(meta, len(records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        prepare(args.directory or Path(directory))
