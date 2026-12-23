import base64
import json
import secrets
from functools import lru_cache
from time import perf_counter

from fastapi import FastAPI, File, UploadFile, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import model_provider, hai_report
from .benchmark import summary
from .cases import JOBS, check_cases
from .matcher import analyze
from .resume_parser import parse_resume_upload
from .settings import ROOT, setting, CONFIG

app = FastAPI(title="职向 · 智能岗位匹配与简历优化系统", version="1.0.0")
app.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")


@app.middleware("http")
async def privacy(request: Request, call_next):
    # Cloud deployments require a separate demo password. Use HTTPS on the platform.
    if request.url.path != "/api/health":
        password = setting("DEMO_PASSWORD")
        if password:
            expected = b"Basic " + base64.b64encode(f"demo:{password}".encode())
            if not secrets.compare_digest(request.headers.get("authorization", "").encode(), expected):
                return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="JobMatch"'})
        elif setting("REQUIRE_AUTH") == "1" or not request.client or request.client.host not in {
                "127.0.0.1", "::1", "localhost", "testclient"}:
            return JSONResponse({"detail": "远程访问需配置 DEMO_PASSWORD。"}, status_code=403)
        if request.method == "POST" and request.headers.get("sec-fetch-site") == "cross-site":
            return Response(status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'" if request.url.path != "/docs" else "frame-ancestors 'none'"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    return JSONResponse({"detail": "简历需 10 至 30000 字，岗位描述需 10 至 10000 字，请检查后重试。"}, status_code=422)


class Resume(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    resume: str = Field(min_length=10, max_length=30000)


class Pair(Resume):
    jd: str = Field(min_length=10, max_length=10000)


class AnalyzeRequest(Pair):
    use_cloud: bool = False


@app.get("/")
def index():
    return FileResponse(ROOT / "app/static/index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "version": app.version}


@app.get("/api/model-info")
def model_info():
    return {"runtime": model_provider.info(), "scoring": CONFIG}


@app.get("/api/jobs")
def jobs():
    return JOBS


@lru_cache(maxsize=1)
def _local_cases():
    result = check_cases()
    result["before"] = check_cases(check_context=False)["metrics"]
    return result


@app.get("/api/dataset-summary")
def dataset_summary():
    return {**summary(), "chinese": _local_cases(), "hai_evaluation": hai_report.latest(),
            "performance": json.loads((ROOT/"artifacts/performance.json").read_text(encoding="utf-8"))}


@app.get("/api/evaluation")
def report():
    return JSONResponse(dataset_summary(), headers={"Content-Disposition": 'attachment; filename="evaluation.json"'})


@app.post("/api/cloud-preview")
def cloud_preview(payload: Pair):
    return model_provider.preview(payload.resume, payload.jd)


@app.post("/api/analyze")
def analyze_match(payload: AnalyzeRequest):
    start = perf_counter()
    result = analyze(payload.resume, payload.jd, payload.use_cloud)
    return {**result, "duration_ms": round((perf_counter()-start)*1000, 2)}


@app.post("/api/recommend")
def recommend(payload: Resume):
    rows = []
    for i, job in enumerate(JOBS):
        result = analyze(payload.resume, job["jd"])
        rows.append({"index": i, "title": job["title"], **{k: result[k] for k in
                     ("score", "label", "verdict", "gaps", "matched_skills")}})
    return sorted(rows, key=lambda r: (r["label"] == 1, r["score"] or 0), reverse=True)


@app.post("/api/resume/parse")
async def parse_resume(file: UploadFile = File(...)):
    return await parse_resume_upload(file)
