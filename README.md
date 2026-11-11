# 面向求职决策的智能岗位匹配与简历优化系统

本仓库是中期验收可运行原型，当前实现了：

- 简历文本与岗位 JD 输入
- 基于技能重叠和硬性条件的可解释匹配评分
- 能力缺口、匹配证据和简历优化建议
- 数据集摘要接口与网页展示
- 可替换的模型 Provider 接口
- `BAAI/bge-small-zh-v1.5` 预训练中文向量模型接入路径
- 基于冻结向量的监督匹配头训练脚本
- 模型运行状态、版本和降级信息接口
- PDF、DOCX 和常见图片格式简历上传
- 图片和扫描 PDF 中文 OCR，文本 PDF/DOCX 直接解析

## 启动

```powershell
cd D:\job-match-resume-system
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

浏览器打开 <http://127.0.0.1:8000>。

简历支持 PDF、DOCX、PNG、JPG、WEBP 和 BMP，单文件最大 10 MB，PDF 最多 6 页。文件仅在内存中解析，不落盘；识别文本会回填到页面供用户校对后再提交分析。图片 OCR 使用 RapidOCR/ONNX Runtime。

启用预训练模型和监督头：

```powershell
pip install -r requirements-ml.txt
$env:MODEL_PROVIDER = "semantic"
python scripts/train_match_head.py
uvicorn app.main:app --reload
```

首次运行会从 Hugging Face 下载 `BAAI/bge-small-zh-v1.5` 权重，约 192 MB；没有网络或未安装 ML 依赖时，API 自动降级到规则模型。

## 当前事实边界

`data/match_samples.jsonl` 只有 8 条脱敏演示样本，包含 4 条阳性和 4 条阴性样本，用于跑通数据结构和界面，不代表开题材料中的目标规模已经完成。当前接入的是公开预训练编码器，项目只训练轻量监督匹配头，不声称从零预训练语言模型。

## 目录

- `app/model_provider.py`：模型接口、规则演示实现和待接入点
- `app/matcher.py`：可解释匹配逻辑
- `app/main.py`：FastAPI 服务
- `app/static/`：单页原型
- `data/`：脱敏演示数据
- `docs/TODO.md`：外部接口、数据扩充和验收前待办
- `docs/MIDTERM_CONTENT.md`：中期检查事实清单
- `docs/PROJECT_INTRODUCTION.md`：项目介绍、模型方案、功能边界和演示讲稿素材
