import json
import os
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class ModelSettings:
    provider: str
    model_name: str
    task_head: str
    max_seq_length: int
    embedding_dim: int
    similarity_weight: float
    lexical_weight: float
    hard_requirement_penalty: int
    artifact_path: Path


def load_model_settings() -> ModelSettings:
    payload = json.loads((ROOT / "config" / "model.json").read_text(encoding="utf-8"))
    provider = os.getenv("MODEL_PROVIDER", payload["provider"])
    artifact_path = ROOT / payload["artifact_path"]
    return ModelSettings(
        provider=provider,
        model_name=os.getenv("MODEL_NAME", payload["model_name"]),
        task_head=payload["task_head"],
        max_seq_length=int(payload["max_seq_length"]),
        embedding_dim=int(payload["embedding_dim"]),
        similarity_weight=float(payload["similarity_weight"]),
        lexical_weight=float(payload["lexical_weight"]),
        hard_requirement_penalty=int(payload["hard_requirement_penalty"]),
        artifact_path=artifact_path,
    )
