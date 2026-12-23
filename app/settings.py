import json
import os
from pathlib import Path
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config/model.json").read_text(encoding="utf-8"))


def setting(key: str, default="") -> str:
    value = os.getenv(key)
    if value is None:
        value = dotenv_values(ROOT / ".env", interpolate=False).get(key)
    return (value or default).strip()


def model_name() -> str:
    return setting("TENCENT_MODEL", CONFIG["model"])
