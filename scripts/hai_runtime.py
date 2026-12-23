"""Run on the team's own Tencent HAI instance, not on the presentation laptop."""
import argparse
import os
from app import hai


def check_gpu():
    import torch
    from transformers import AutoConfig, AutoModelForCausalLM
    if not torch.cuda.is_available():
        raise SystemExit("没有 CUDA GPU。请确认当前环境和实例。界面可先用 bash scripts/hai.sh web 测试。")
    config = AutoConfig.for_model("hunyuan_v1_dense")
    print("模型支持", AutoModelForCausalLM._model_mapping[type(config)].__name__)
    print("PyTorch", torch.__version__, "GPU", torch.cuda.get_device_name(0))
    print("可用显存 %.2f GiB" % (torch.cuda.mem_get_info(0)[0] / 2**30))


def open_when_ready():
    import httpx
    import webbrowser
    import time
    with httpx.Client(trust_env=False, timeout=1.0) as client:
        for _ in range(30):
            try:
                response = client.get("http://127.0.0.1:8010/api/model-info")
                data = response.json()["runtime"]
                if data["backend"] == "hai" and data["model"] == hai.MODEL:
                    webbrowser.open("http://127.0.0.1:8010/")
                    return
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                pass
            time.sleep(0.5)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["check", "download", "demo", "web"])
    action = parser.parse_args().action
    if os.environ.get("AI_BACKEND") != "hai":
        raise SystemExit("请在 HAI 实例内使用 bash scripts/hai.sh 启动。")
    if action != "web":
        check_gpu()
    if action == "download" and not hai.configured():
        if os.getenv("HAI_MODEL_DIR"):
            raise SystemExit("请核对已有模型目录。自动下载仅写入项目自带的 weights 目录。")
        from modelscope import snapshot_download
        snapshot_download(hai.REPO, local_dir=str(hai.model_dir()),
                          allow_patterns=["*.json", "*.safetensors", "*.jinja", "*.txt", "LICENSE*"])
    if action in {"check", "download"}:
        if hai.configured():
            print("已找到", hai.MODEL, "文件。运行 bash scripts/hai.sh demo 验证真实推理。")
        elif action == "download":
            raise SystemExit("模型文件不完整，请检查下载情况。")
        else:
            print("尚未找到权重。可指定已有权重目录 HAI_MODEL_DIR，或查阅指南后运行 download。")
        return
    if action == "demo":
        from scripts.check_cloud import check
        from app.model_provider import info
        if not info()["configured"]:
            raise SystemExit(info()["hint"])
        print("加载模型并验证一条虚构样例…")
        hai.load_model(hai.model_dir())
        check()
    import uvicorn
    if os.getenv("HAI_OPEN_BROWSER") == "1":
        from threading import Thread
        Thread(target=open_when_ready, daemon=True).start()
    uvicorn.run("app.main:app", host="127.0.0.1", port=8010, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
