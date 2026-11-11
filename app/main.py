import json
from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .matcher import analyze
from .model_provider import get_provider
from .settings import load_model_settings
from .resume_parser import parse_resume_upload

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "match_samples.jsonl"

app = FastAPI(title="求职决策智能匹配系统", version="0.1.0")
app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")


class AnalyzeRequest(BaseModel):
    resume: str = Field(min_length=10)
    jd: str = Field(min_length=10)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(ROOT / "app" / "static" / "index.html")


@app.get("/api/health")
def health() -> dict:
    provider = get_provider()
    return {"status": "ok", "version": app.version, "model": provider.info()}


@app.get("/api/model-info")
def model_info() -> dict:
    settings = load_model_settings()
    return {"config": settings.__dict__ | {"artifact_path": str(settings.artifact_path)}, "runtime": get_provider().info()}


@app.get("/api/dataset-summary")
def dataset_summary() -> dict:
    rows = [json.loads(line) for line in DATA_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    positive = sum(row["label"] == 1 for row in rows)
    negative = sum(row["label"] == 0 for row in rows)
    return {
        "current_demo_rows": len(rows),
        "positive": positive,
        "negative": negative,
        "split": {"train": 6, "validation": 1, "test": 1, "note": "演示数据，正式数据需按岗位族分组后再划分"},
        "effective_standard": ["简历和JD非空", "技能字段可解析", "标签为0或1", "已脱敏", "至少一名成员复核"],
        "target_plan": {"jobs": 2500, "resumes": 1500, "labels": "500-1000"},
    }


@app.post("/api/analyze")
def analyze_match(payload: AnalyzeRequest) -> dict:
    return analyze(payload.resume, payload.jd, get_provider())


@app.post("/api/resume/parse")
async def parse_resume(file: UploadFile = File(...)) -> dict:
    return await parse_resume_upload(file)
