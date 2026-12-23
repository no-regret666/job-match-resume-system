# 第十组在腾讯云 HAI 上演示职向

本包在第十组自己的实例内运行。模型选用腾讯的 [Hunyuan-4B-Instruct](https://modelscope.cn/models/Tencent-Hunyuan/Hunyuan-4B-Instruct/summary)，使用 [Transformers](https://huggingface.co/tencent/Hunyuan-4B-Instruct) 和 CUDA 推理。无需开通 TokenHub。它与托管版 Hy4 flash 使用不同的模型和计量方式。下列操作只适用于获准使用的实例。请先核对镜像、价格、运行时长和关机负责人。购买和开关机都在腾讯云控制台操作，脚本不会代为关机。

## 本组 Windows 课程环境

本组已在 Windows 桌面 job-match-10 目录完成部署。再次使用只需双击一次 HAI-demo.cmd。启动自测后网页自动打开，虚构上传文件为 demo-go.pdf。请优先阅读 [Windows 操作说明](HAI-Windows.txt)，在远程桌面中打开浏览器访问 127.0.0.1 的 8010 端口。Windows 用户跳过下文的 Linux 和 SSH 步骤，结束后按第 4 节关机。

## 1　备用 Linux 环境进入实例

确认是本组的算力名称和 ID。若支持 JupyterLab，在算力连接里打开，上传 job-match-hai.zip 到自己的工作目录，打开 Terminal，在同目录执行下面三行。也可以参照[腾讯云访问方式](https://cloud.tencent.com/document/product/1721/106188)通过 SSH 登录，先用 scp 把压缩包传到自己的主目录。只解压到新目录。

```bash
mkdir job-match-10 && python3 -m zipfile -e job-match-hai.zip job-match-10
cd job-match-10
bash scripts/hai.sh inspect
```

需要 Python 3.10 至 3.12、可用的 CUDA 版 PyTorch 和足够显存。若当前 python3 无 PyTorch，请先激活课程的 PyTorch 环境，或把 HAI_PYTHON 设为对应解释器的绝对路径。首次准备会创建项目专用 .venv-hai，复用课程环境中的 PyTorch，安装依赖并做离线测试。默认依赖源为腾讯云 PyPI 镜像，可通过 HAI_PIP_INDEX 指定校方软件源。

```bash
bash scripts/hai.sh prepare
```

## 2　选择权重并验证

先看 prepare 输出。已有完整权重时，设置 `export HAI_MODEL_DIR=/实际路径/Hunyuan-4B-Instruct`，在同一个终端运行 `bash scripts/hai.sh check`。目录需含 config.json、tokenizer.json、tokenizer_config.json 和全部 safetensors 分片。

若没有权重，在核对学校网络与下载许可、[模型许可](https://huggingface.co/tencent/Hunyuan-4B-Instruct)和磁盘空间后，运行 `bash scripts/hai.sh download`。它会从 ModelScope 的 Tencent-Hunyuan 仓库下载约 8.45 GB 至项目内 weights 目录。下载只涉及公开模型文件。请预留至少 12 GB 磁盘和足够下载时间。请勿上传个人简历。

```bash
bash scripts/hai.sh demo
```

启动会预加载模型，使用一条自编 Go 简历实测。成功后终端打印显卡、模型和耗时，记录保存在 artifacts/cloud_check_时间.json。这个文件是程序自测记录，平台证据还要看本组控制台与实例终端。服务只监听实例本机 127.0.0.1 的 8010 端口。若验证失败，先根据报错排查。可用 `bash scripts/hai.sh web` 跳过预热，先验证页面和规则。仅启动网页不能证明模型推理成功。

如要在算力上复现实验，在启动前运行 `bash scripts/hai.sh evaluate`，它会重训英文分类器，再跑中文回归和不含模型调用的 400 次接口测试，更新这份部署副本中的实验文件。

## 3　在 Mac 打开网页

在 Mac 新开一个终端，按控制台连接方式替换用户名和公网 IP。若学校指定了 SSH 端口，加上相应的 -p 参数。首次连接先核对主机身份，密码只在本机输入。没有 SSH 权限时，可在实例终端展示自测记录和评测结果，联系管理员开通本组连接方式。

```bash
ssh -o ExitOnForwardFailure=yes -N -L 127.0.0.1:8011:127.0.0.1:8010 用户名@公网IP
```

保持窗口打开，访问 [HAI 转发页面](http://127.0.0.1:8011/)。8010 是 Mac 原有的本地演示，8011 才是上述转发入口。无需开放公网业务端口。浏览器中的文本和上传文件会先交给实例里的服务端，请只用虚构案例。

先在“岗位匹配”展示默认 78 分和 Kafka 缺口，再选择“腾讯云深度分析”，核对预览后确认。成功时可展示实际模型、GPU、语义分数、修改建议及实测耗时。若标明回退，按规则结果解释。HAI 实例内推理不产生 TokenHub 请求号，token 数是分词器统计的输入输出总长度。平台证明用本组实例详情和同次推理的终端记录，不投屏其他组的资料或登录信息。

## 4　结束并核对费用

两个终端分别按 Ctrl+C。回到本组 HAI 算力的“更多”菜单，选择“关机”并在确认后等到“已关机”。退出终端和关闭网页都不能停止算力计费。按[关机计费说明](https://cloud.tencent.com/document/product/1721/102027)，默认 80 GB 盘关机后前 15 天免费，超过 15 天按每小时 0.02 元收费。扩容盘另计。重启后公网 IP 可能变化，库存不足可能导致无法立即重启。按课程要求保留或清理资源，销毁前先备份。
