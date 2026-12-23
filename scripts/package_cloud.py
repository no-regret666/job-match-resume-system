"""Build fresh deployment and submission files from an explicit allow-list."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
CORE = [
    "requirements.txt", "config/model.json", "data/chinese_cases.json", "data/pairs.csv", "data/source.json",
    "artifacts/performance.json", "artifacts/match_head.json", "artifacts/evaluation.json",
    "app/__init__.py", "app/main.py", "app/model_provider.py", "app/hai.py", "app/hai_report.py", "app/benchmark.py",
    "app/cases.py", "app/features.py", "app/matcher.py", "app/resume_parser.py", "app/settings.py",
    "app/static/app.css", "app/static/app.js", "app/static/brand.svg", "app/static/index.html",
]
CONTAINER = ["Dockerfile", ".dockerignore"]
HAI = [
    "requirements-hai.txt", "scripts/hai.sh", "scripts/hai.cmd", "HAI-Windows.txt", "HAI-demo.cmd", "scripts/hai_runtime.py", "scripts/verify_gpu.py", "scripts/verify_hai.py", "scripts/check_cloud.py",
    "scripts/benchmark_api.py", "scripts/evaluate_cases.py", "scripts/train_match_head.py",
    "tests/test_app.py", "tests/test_hai.py", "tests/test_hai_evaluation.py", "HAI.md",
]
SUBMISSION = [
    "outputs/job-match-final-defense.pptx",
    ".gitignore", ".env.example", "README.md", "requirements-ml.txt", "artifacts/local_cases.json",
    "scripts/build_evidence.py", "outputs/腾讯云实测记录.html",
    "scripts/configure_cloud.py", "scripts/package_cloud.py", "scripts/prepare_data.py", "work/ocr-smoke.png",
    "配置腾讯云.command", "启动系统.command", "outputs/答辩讲稿与追问.md", "outputs/项目总结与实验报告.md",
    "outputs/腾讯云上手指南.md", "outputs/演示备用/上传示例-后端开发.pdf", "outputs/演示备用/本地匹配报告.pdf",
    "outputs/演示备用/工作台.png", "outputs/演示备用/数据与评测.png",
    "outputs/演示备用/HAI-评测对比.jpg", "outputs/演示备用/HAI-混元评测.json",
    "outputs/演示备用/HAI-混元推理.jpg", "outputs/演示备用/HAI-深度分析.jpg",
    "outputs/演示备用/HAI-混元批测.jpg", "outputs/演示备用/HAI-分类器GPU复算.jpg", "outputs/演示备用/HAI-云端评测.jpg", "outputs/job-match-cloudbase.zip", "outputs/job-match-hai.zip"
]


def pack(name, entries):
    # Only use the archived numerical report. The live instance can overwrite its runtime copy.
    copies = {item: item for item in entries}
    if name in {"hai", "final-source"}:
        copies["artifacts/hai_evaluation.json"] = "outputs/演示备用/HAI-混元评测.json"
    if name == "hai":
        copies["demo-go.pdf"] = "outputs/演示备用/上传示例-后端开发.pdf"
    dest = OUT / ("job-match-" + name + ".zip")
    tmp = dest.with_suffix(".tmp")
    with ZipFile(tmp, "w", compression=ZIP_DEFLATED) as out:
        for archive_name, item in copies.items():
            path = ROOT / item
            if not path.is_file() or path.resolve() != path:
                raise ValueError(item)
            out.write(path, archive_name)
    with ZipFile(tmp) as archive:
        assert archive.testzip() is None and set(archive.namelist()) == set(copies)
    tmp.replace(dest)
    print(dest.name, len(copies), "files", dest.stat().st_size, "bytes")


if __name__ == "__main__":
    if __package__:
        from .build_evidence import build
    else:
        from build_evidence import build
    OUT.mkdir(exist_ok=True)
    build()
    pack("hai", CORE + HAI)
    pack("cloudbase", CORE + CONTAINER)
    pack("final-source", CORE + HAI + CONTAINER + SUBMISSION)
