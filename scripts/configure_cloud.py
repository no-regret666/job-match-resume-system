"""Local, hidden-input setup. This command never contacts a cloud service."""
from getpass import getpass
import re
import sys
from dotenv import set_key
from app.settings import ROOT


def main():
    if not sys.stdin.isatty():
        raise SystemExit("请在本机终端中运行本工具，避免密钥出现在输出中。")
    print("请使用腾讯云 TokenHub 境内普通 API Key。保存配置不会调用模型。")
    key = getpass("粘贴 Key 后按回车，输入不会显示，留空取消：").strip()
    if not key:
        return
    if not re.fullmatch(r"[A-Za-z0-9_.=-]{12,512}", key):
        raise SystemExit("格式不符合预期，请检查是否多复制了文字或引号。")
    target = ROOT / ".env"
    if not target.exists():
        target.touch(mode=0o600)
    set_key(str(target), "TENCENT_API_KEY", key, quote_mode="never")
    target.chmod(0o600)
    print("已保存到项目本机配置。打开系统，点击右上角重新检查，再用虚构样例测试腾讯云深度分析。")


if __name__ == "__main__":
    main()
