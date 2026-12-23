import contextlib
import io
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import app
from scripts.verify_hai import summarize, test_server as check_server


class VerifyEvaluation(unittest.TestCase):
    def test_reject_wrong_backend(self):
        with patch.dict("os.environ", AI_BACKEND="tokenhub", DEMO_PASSWORD="", REQUIRE_AUTH="0"):
            with TestClient(app) as client, self.assertRaises(RuntimeError):
                check_server(client, 1)

    def test_complete_and_incomplete(self):
        response = ('{"semantic":70,"reason":"项目示例","suggestions":["逐条核实"],"rewrite":"项目测试"}', 42, 'test')
        with patch.dict("os.environ", AI_BACKEND="hai", DEMO_PASSWORD="", REQUIRE_AUTH="0"), \
             patch("app.hai.configured", return_value=True), patch("app.hai.generate", return_value=response), \
             TestClient(app) as client, contextlib.redirect_stdout(io.StringIO()):
            data = check_server(client, 60)
        self.assertEqual(summarize(data)["completed"], 40)
        self.assertIsNotNone(summarize(data)["metrics"])
        self.assertIsNone(summarize(data[:-1])["metrics"])
        data[-1]["ok"] = False
        self.assertIsNone(summarize(data)["metrics"])

    def test_safe_stored_results(self):
        from app.hai_report import latest
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        rows = [dict(job=0, index=0, expected=1, actual=1, ok=True, device="T4", latency_ms=101, error="private"),
                dict(job=0, index=1, expected=1, actual=None, ok=False, error="sensitive")]
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'results.json'
            self.assertIsNone(latest(path))
            data = {"utc":"2026-12-23T04:00:00+00:00", **summarize(rows), "checks":rows}
            path.write_text(json.dumps(data))
            summary = latest(path)
            self.assertEqual(summary["fallback"], 1)
            self.assertIsNone(summary["metrics"])
            self.assertNotIn("checks", summary)
            self.assertNotIn("private", str(summary))
            path.write_text(json.dumps({**data, "completed":40}))
            self.assertIsNone(latest(path))
            path.write_text(json.dumps({**data, "checks":rows[::-1]}))
            self.assertIsNone(latest(path))
