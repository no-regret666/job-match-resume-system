import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import app
from app.cases import JOBS
from app import hai
from app.model_provider import parse_advice

PAIR = {"resume": "姓名：测试，13800000000。"+JOBS[0]["cases"][0][1], "jd": JOBS[0]["jd"], "use_cloud": True}


@patch("app.model_provider.httpx.post", side_effect=AssertionError("Unexpected external call"))
class Hai(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, {"AI_BACKEND":"hai", "HAI_MODEL_DIR":temp.name,
                                      "DEMO_PASSWORD":"", "REQUIRE_AUTH":"0", "TENCENT_API_KEY":"test-key"})
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)

    def test_missing_weights_and_wrong_backend(self, post):
        for backend in ("hai", "bad"):
            os.environ["AI_BACKEND"] = backend
            resp = self.client.get("/api/model-info")
            self.assertFalse(resp.json()["runtime"]["configured"])
            self.assertNotIn("test-key", resp.text)
            self.assertEqual(self.client.post("/api/analyze",json=PAIR).json()["cloud"]["status"],"fallback")
        post.assert_not_called()

    def test_incomplete_shards(self, post):
        (self.root/"config.json").write_text(json.dumps({"model_type":"hunyuan_v1_dense","hidden_size":3072,"num_hidden_layers":36}))
        (self.root/"model.safetensors.index.json").write_text(json.dumps({"weight_map":{"a":"1.safetensors","b":"2.safetensors"}}))
        for f in ["tokenizer_config.json","tokenizer.json","1.safetensors"]:
            (self.root/f).touch()
        self.assertFalse(hai.configured())
        (self.root/"2.safetensors").touch()
        self.assertTrue(hai.configured())

    def test_hunyuan_wrapper(self, post):
        data = {"semantic": 81, "reason": "职责相关", "suggestions": ["说明订单业务"], "rewrite": "负责订单服务"}
        raw = "<answer>\n" + json.dumps(data) + "\n</answer>"
        self.assertEqual(parse_advice(raw), data)
        self.assertEqual(parse_advice("<think>略</think>" + raw), data)
        for bad in (raw + "extra", raw[:-9], "<answer>{}</answer>", raw.replace("81","101")):
            with self.assertRaises(ValueError):
                parse_advice(bad)

    def test_grounding_matches_masked_preview(self, post):
        preview = self.client.post("/api/cloud-preview", json={k: PAIR[k] for k in ("resume", "jd")}).json()
        self.assertIn("Docker", preview["已命中技能"])
        self.assertEqual(preview["未找到实操证据"], ["Kafka"])
        self.assertNotIn("13800000000", str(preview))

    @patch("app.hai.configured", return_value=True)
    @patch("app.hai.generate")
    def test_unrelated_cv_allows_explicit_abstention(self, generate, configured, post):
        advice = {"semantic": 0, "reason": "前端页面与服务端职责不同",
                  "suggestions": [], "rewrite": "请先补充一条真实项目经历"}
        generate.return_value = ("<answer>"+json.dumps(advice)+"</answer>", 338, "test")
        pair = {**PAIR, "resume": JOBS[0]["cases"][2][1]}
        result = self.client.post("/api/analyze", json=pair).json()
        self.assertEqual(result["cloud"]["status"], "success")
        self.assertEqual(result["score_breakdown"]["semantic"], 0)
        self.assertEqual(result["label"], 0)
        self.assertEqual(result["cloud"]["suggestions"], [])
        self.assertIn("没有给出具体修改建议", result["suggestions"][-1])
        for change in ({"reason":" "}, {"rewrite":"构造内容"}, {"suggestions":[" "]}):
            with self.assertRaises(ValueError):
                parse_advice(json.dumps({**advice, **change}))
        post.assert_not_called()

    @patch("app.hai.configured", return_value=True)
    @patch("app.hai.generate")
    def test_do_not_invent_skill(self, generate, configured, post):
        data = {"semantic": 90, "reason": "缺少 Kafka",
                "suggestions": ["补充使用Kafka进行消息队列处理的经历", "写清 Go 下单校验过程"],
                "rewrite": "用 Kafka 消费订单消息"}
        generate.return_value = (json.dumps(data), 310, 'test')
        result = self.client.post("/api/analyze", json=PAIR).json()
        self.assertTrue(result["cloud"]["rewrite_withheld"])
        self.assertNotIn("消费订单消息", str(result))
        self.assertIn("只有亲自使用过", result["suggestions"][0])
        self.assertIn("写清 Go", result["suggestions"][1])
        self.assertEqual(result["score"], 81)
        post.assert_not_called()

    @patch("app.hai.configured", return_value=True)
    @patch("app.hai.generate")
    def test_gpu_contract(self, generate, configured, post):
        data={"semantic":90,"reason":"订单服务","suggestions":["写清实际工作"],"rewrite":"负责订单服务"}
        generate.return_value=("<think>内部</think>\n```json\n"+json.dumps(data)+"\n```",135,"test-gpu")
        local = self.client.post("/api/analyze",json={**PAIR,"use_cloud":False}).json()
        self.assertEqual(local["score"],78)
        generate.assert_not_called()
        result = self.client.post("/api/analyze",json=PAIR).json()
        self.assertEqual(result["score"],81)
        self.assertEqual(result["cloud"]["device"],"test-gpu")
        self.assertIsNone(result["cloud"]["request_id"])
        self.assertNotIn("13800000000",str(generate.call_args))
        self.assertNotIn("内部",str(result))
        post.assert_not_called()

    @patch("app.hai.configured", return_value=True)
    @patch("app.hai.generate")
    def test_no_paid_fallback(self, generate, configured, post):
        generate.side_effect=[RuntimeError("hidden-device-details"),("invalid",2,"test-gpu")]
        for _ in range(2):
            result = self.client.post("/api/analyze",json=PAIR).json()
            self.assertEqual(result["cloud"]["status"],"fallback")
            self.assertEqual(result["score"],78)
            self.assertNotIn("hidden-device-details", str(result))
        post.assert_not_called()
