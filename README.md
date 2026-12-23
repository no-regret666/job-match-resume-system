# 职向 · 面向求职决策的智能岗位匹配与简历优化系统

软件 2303 班第十组，创新综合实践终期版。中期文稿、旧说明及 8 条技能演示样本仅用于追溯。当前模型、数据和验收步骤以本页和下列材料为准。

- [终期答辩 PPTX（10 页，含演讲者备注）](outputs/job-match-final-defense.pptx)
- [答辩讲稿、现场脚本和追问](outputs/答辩讲稿与追问.md)
- [腾讯云 HAI 课程实例部署](HAI.md)
- [腾讯云开通、验证和部署](outputs/腾讯云上手指南.md)
- [腾讯云实测记录，离线查看](outputs/腾讯云实测记录.html)
- [项目总结与实验报告](outputs/项目总结与实验报告.md)
- [生成源码包和部署包](#生成交付文件)

## 演示

在已配置的这台 Mac 上双击 `启动系统.command` 或打开 <http://127.0.0.1:8010/>。默认展示 Go 后端样例，点击“切换样例”可复现阳性和阴性。使用本地分析、批量推荐和评测页无需联网。首次上传图片时 OCR 引擎初始化稍慢。

第十组已经在腾讯云 HAI 完成部署和[混元推理验证](outputs/演示备用/HAI-混元推理.jpg)。下次获准开机后，在 Windows 远程桌面的 job-match-10 文件夹双击 HAI-demo.cmd，浏览器会在自测后打开。保留命令窗口，结束时在控制台确认已关机。无需重复安装或申请 TokenHub Key。请用虚构简历，HAI 模式下包括文件解析在内的服务均运行在算力中。

另有腾讯云 TokenHub 模式，需账号有开通权限。按上手指南确认额度并创建境内普通 API Key，双击 `配置腾讯云.command` 隐藏输入。也可复制 `.env.example` 为 `.env` 并填写。勿把密钥交给他人，勿将整个项目文件夹打包上传。网页已区分“已配置”和调用成功，实际结果以回执为准。用户主动确认后，服务端才会向混元发送预览文本。云端失败会标明原因并继续显示规则分析。

## 12 月 23 日云端验证

[40 对中文样例的实测记录](outputs/演示备用/HAI-混元评测.json)全部返回有效结果，0 次回退。中位生成耗时约 6.37 秒，P95 约 7.86 秒。本地规则与融合方案均判对 38 对。这些用例参与过调试。数据页展示上一次评测，不能据此认定当前机器正在运行模型。Mac 备用页显示“腾讯云 · 待配置”属正常情况，实时演示使用 HAI 远程桌面。

源码包和 HAI 部署包已带匿名评测副本。若从 Git 获取项目，可将上述 JSON 复制为 `artifacts/hai_evaluation.json` 在网页查看。再次运行实验会更新该文件。生成的模型建议仅供参考，系统会提示核对未命中技能并隐藏带未核实技能的改写。

## 新电脑运行

建议 Python 3.12。在项目根目录执行以下命令，Windows 将激活命令换为 `.venv\Scripts\Activate.ps1`。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --no-proxy-headers --no-access-log
```

## 复现实验

在已激活的虚拟环境内执行。默认命令只用打包好的特征，全部离线。重训或更新基准后重启服务，重新生成部署包。基准用时与机器和运行负载有关。

```bash
python -m scripts.train_match_head
python -m scripts.evaluate_cases
python -m scripts.benchmark_api
python -m unittest discover -s tests -v
python -m scripts.package_cloud
```

- 在 HAI 桌面内，若已有 CUDA 版 PyTorch，可用 `python scripts/verify_gpu.py` 在显卡复算英文测试集。无需另行申请混元密钥或下载大模型。加 `--cpu` 仅在 CPU 检查结果。
- 在 HAI 启动服务后，可在第二个项目命令窗口用 `.venv-hai\Scripts\python -m scripts.verify_hai --seconds 600` 测试 40 对内置样例。程序只访问实例回环地址，拒绝连接 TokenHub 后端。有回退时不汇总分类指标。先保存已有报告再复测。需要排查时，先停止服务，再将参数改为 `--diagnose`，仅对上次失败的内置样例打印生成结果。
- 从原始公开数据重建特征可运行 `python -m scripts.prepare_data`，会联网下载固定版本的两个 CSV 至临时目录并校验摘要。已有文件可加 `--directory 目录`。重建后请重新训练。
- `python -m scripts.check_cloud` 使用虚构样例发 **1 次** 真实请求，确认额度后执行。可选的 `python -m scripts.evaluate_cases --cloud` 会串行请求 **40 次**，任何一次回退都视为失败，不写入混合统计。仅在明确接受用量后执行。
- FastAPI 接口见本机 [OpenAPI](http://127.0.0.1:8010/openapi.json)。`/api/analyze` 默认 `use_cloud=false`。调用方负责在开启它之前取得对待发送文本的授权。
- 默认本机仅允许回环访问。CloudBase 容器部署包默认强制设置独立的 `DEMO_PASSWORD`，登录名为 `demo`，健康检查可匿名访问。使用 HTTPS，只在演示期开放服务。

## 生成交付文件

在项目根目录运行 `python -m scripts.package_cloud`，生成的压缩包保存在 `outputs/`，不纳入 Git 版本管理。

- `job-match-hai.zip` 用于腾讯云 HAI 课程实例，模型权重需另行准备。
- `job-match-cloudbase.zip` 用于 CloudBase 容器部署。
- `job-match-final-source.zip` 包含源码、文档、终期答辩 PPTX、讲稿、演示材料和两个部署包。

## 代码入口

| 文件 | 功能 |
| --- | --- |
| app/main.py | 输入校验、演示访问控制、上传、分析、推荐与评测接口 |
| app/features.py、app/matcher.py | 技能别名、语境、硬条件、评分和证据 |
| app/model_provider.py | 腾讯云 HAI 和 TokenHub 预览、校验与回退 |
| app/hai.py、scripts/hai.cmd、scripts/hai.sh | HAI 内加载混元、环境检查和演示启动 |
| app/resume_parser.py | PDF、DOCX、图片和扫描件识别 |
| app/benchmark.py、scripts/ | 英文分类、数据准备、测试与交付打包 |
| data/source.json、data/pairs.csv | 公开数据版本和去重后的匿名特征 |
| data/chinese_cases.json | 10 个岗位及 40 条虚构简历、预设标签与理由 |
| artifacts/ | 模型参数、测试指标、用例结果和本机耗时 |
| app/static/ | 原生 HTML、CSS、JavaScript，无外部 CDN |

线上语言模型只调用腾讯云。OCR 为本机 RapidOCR 推理，英文逻辑回归为独立的 NumPy 实验，不再下载中期计划的 BGE 权重。报告用于求职者自查，无法作为招聘录用依据。
