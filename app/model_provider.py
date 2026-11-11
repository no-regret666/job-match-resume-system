from dataclasses import dataclass
import re
from functools import lru_cache
from typing import Protocol

from .settings import ModelSettings, load_model_settings


@dataclass
class ExtractionResult:
    skills: list[str]
    education: str | None = None
    years_experience: float = 0.0


class ModelProvider(Protocol):
    name: str
    version: str

    def extract(self, text: str) -> ExtractionResult:
        """Extract structured fields from a resume or job description."""

    def rewrite(self, text: str, gaps: list[str]) -> list[str]:
        """Return targeted resume rewrite suggestions."""

    def similarity(self, left: str, right: str) -> float:
        """Return a semantic similarity score in [0, 100]."""

    def info(self) -> dict:
        """Return runtime model metadata for observability."""


class RuleBasedDemoProvider:
    """Deterministic fallback used until a real model endpoint is configured."""

    name = "rule-based-demo"
    version = "0.1"
    mode = "fallback"
    vocabulary = [
        "Go", "Python", "Java", "FastAPI", "Spring Boot", "Vue3", "MySQL",
        "Redis", "Kafka", "Docker", "Kubernetes", "微服务", "分布式", "机器学习",
        "NLP", "RAG", "SQL", "Git", "Linux",
    ]

    def extract(self, text: str) -> ExtractionResult:
        lowered = text.lower()
        skills = []
        for skill in self.vocabulary:
            pattern = rf"(?<![a-z0-9]){re.escape(skill.lower())}(?![a-z0-9])"
            if re.search(pattern, lowered):
                skills.append(skill)
        years = 0.0
        for token in text.replace("年", " ").split():
            try:
                value = float(token)
            except ValueError:
                continue
            if 0 <= value <= 50:
                years = max(years, value)
        education = next((item for item in ["博士", "硕士", "本科", "大专"] if item in text), None)
        return ExtractionResult(skills=skills, education=education, years_experience=years)

    def rewrite(self, text: str, gaps: list[str]) -> list[str]:
        if not gaps:
            return ["保留当前项目证据，并补充可量化结果，例如性能、规模或业务影响。"]
        return [f"围绕“{gap}”补充真实项目证据，写清个人动作、技术方案和结果。" for gap in gaps]

    def similarity(self, left: str, right: str) -> float:
        left_tokens = set(self.extract(left).skills)
        right_tokens = set(self.extract(right).skills)
        if not left_tokens or not right_tokens:
            return 0.0
        return round(100 * len(left_tokens & right_tokens) / len(left_tokens | right_tokens), 2)

    def info(self) -> dict:
        return {"name": self.name, "version": self.version, "mode": self.mode, "ready": True}


class SemanticModelProvider(RuleBasedDemoProvider):
    """BGE encoder plus optional supervised classification head.

    Imports are lazy so the API can still start in rule fallback mode when model
    dependencies or weights are not installed on a development machine.
    """

    name = "BAAI/bge-small-zh-v1.5"
    version = "v1.5"
    mode = "pretrained-encoder"

    def __init__(self, settings: ModelSettings):
        self.settings = settings
        self._encoder = None
        self._head = None
        self._load_error = None
        try:
            from sentence_transformers import SentenceTransformer
            self._encoder = SentenceTransformer(settings.model_name)
            self._encoder.max_seq_length = settings.max_seq_length
            if settings.artifact_path.exists():
                import joblib
                self._head = joblib.load(settings.artifact_path)
        except Exception as exc:  # pragma: no cover - depends on optional runtime and network
            self._load_error = f"{type(exc).__name__}: {exc}"

    def similarity(self, left: str, right: str) -> float:
        if self._encoder is None:
            return super().similarity(left, right)
        import numpy as np
        vectors = self._encoder.encode([left, right], normalize_embeddings=True)
        cosine = float(np.dot(vectors[0], vectors[1]))
        if self._head is not None:
            features = np.array([[cosine]], dtype=float)
            probability = float(self._head.predict_proba(features)[0][1])
            return round(probability * 100, 2)
        return round(max(0.0, min(1.0, cosine)) * 100, 2)

    def info(self) -> dict:
        return {
            "name": self.name,
            "version": self.version,
            "mode": self.mode,
            "ready": self._encoder is not None,
            "head_ready": self._head is not None,
            "embedding_dim": self.settings.embedding_dim,
            "max_seq_length": self.settings.max_seq_length,
            "load_error": self._load_error,
        }


@lru_cache(maxsize=1)
def get_provider() -> ModelProvider:
    settings = load_model_settings()
    if settings.provider == "semantic":
        provider = SemanticModelProvider(settings)
        if provider.info()["ready"]:
            return provider
    return RuleBasedDemoProvider()
