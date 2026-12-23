"""Assemble a standalone, network-free viewer for the five recorded HAI screenshots."""
from base64 import b64encode
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "outputs"
FILES = (
    ("深度分析", "混元分析报告", "同一条 Go 后端样例，技能覆盖率 77.8%，职责相关性 90 分。综合分 81，仍缺少 Kafka 证据。"),
    ("混元推理", "启动自测", "腾讯云 HAI 的 Tesla T4 加载两个权重分片，生成 1 份虚构简历的分析报告，随后启动网页服务。"),
    ("评测对比", "规则与混元对比", "40 对样例全部取得模型结果。两种方案均判对 38 对，混元为每次分析增加职责判断和改写参考。"),
    ("混元批测", "批测原始输出", "逐对请求同一台实例上的混元服务，统计有效返回和分类表现。自编样例用于回归检查，不能代表真实招聘效果。"),
    ("云端评测", "基础接口性能", "Windows 环境下串行测试 400 次规则分析。耗时不含网络、文件解析和混元推理。"),
    ("分类器GPU复算", "英文分类复算", "用 PyTorch 在显卡上复算已训练的逻辑回归分类器。1,315 对英文测试样本的混淆矩阵与原实验一致。"),
)

HEAD = """<!DOCTYPE html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>职向 · 第十组腾讯云 HAI 实测记录</title>
<style>
*{box-sizing:border-box}
body{background:#f2f6fc;color:#102849;margin:0;font:16px/1.65 system-ui,'Microsoft YaHei',sans-serif}
header,main{width:min(1248px,94%);margin:auto}
header{padding:2.2vh 0 1.7vh;display:flex;gap:8px 20px;align-items:center;flex-wrap:wrap}
h1{font-size:clamp(19px,2vw,26px);margin:0;line-height:1.5}
b{color:#214fba} small{margin-left:auto;font-size:15px;color:#516481}
input{position:absolute;opacity:0;pointer-events:none}
label{font-weight:550;color:#415876;cursor:pointer;display:inline-block;padding:7px 14px;border-radius:7px;margin:0 6px 6px 0}
label:hover{background:#d9e5fb}
input:checked+label{background:#2459cb;color:white}
input:focus-visible+label{outline:3px solid #65a6ff;outline-offset:2px}
figure{margin:1.6vh 0 0;display:none}
figcaption{margin:0 0 1.7vh;line-height:1.7}
img{max-width:100%;max-height:calc(100vh - 218px);object-fit:contain;border-radius:8px;box-shadow:0 2px 16px #253a5a14}
@media(max-width:800px){label{padding:6px 9px}small{margin:0}body{font-size:14px}img{max-height:none}}
@media print{figure{display:block;break-after:page}label{display:none}}
"""
BODY = """</style><header><h1><b>职向</b>　腾讯云 HAI 实测记录</h1>
<small>软件 2303 班第十组　2026 年 12 月 23 日　离线截图</small></header>
<main aria-label="选择一项实测记录">"""


def build():
    controls, styles, panels = [], [], []
    for n, (name, title, caption) in enumerate(FILES, 1):
        jpg = OUT / '演示备用' / f'HAI-{name}.jpg'
        if not jpg.is_file() or jpg.resolve() != jpg:
            raise ValueError(jpg)
        data = b64encode(jpg.read_bytes()).decode("ascii")
        styles.append(f"#item{n}:checked ~ #photo{n}{{display:block}}")
        selected = "checked" if n == 1 else ""
        controls.append(f'<input id="item{n}" type="radio" name="item" {selected}><label for="item{n}">{escape(title)}</label>')
        panels.append(f'<figure id="photo{n}"><figcaption>{escape(caption)}</figcaption>'
                      f'<div style="text-align:center"><img src="data:image/jpeg;base64,{data}" alt="{escape(title)}截图"></div></figure>')
    (OUT / '腾讯云实测记录.html').write_text(
        HEAD+"\n".join(styles)+BODY+"\n".join(controls+panels)+"</main></html>\n", encoding="utf-8")


if __name__ == "__main__":
    build()
