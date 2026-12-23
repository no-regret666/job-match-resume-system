"""Local by default. --cloud spends quota and sends only the 40 synthetic pairs."""
import argparse
import json
from app.cases import check_cases
from app.settings import ROOT

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cloud", action="store_true", help="确认调用腾讯云 40 次，可能产生费用")
    args = parser.parse_args()
    report = check_cases(args.cloud)
    dest = ROOT / "artifacts" / ("cloud_cases.json" if args.cloud else "local_cases.json")
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(report["metrics"], dest)
