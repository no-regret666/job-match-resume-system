import base64
from io import BytesIO
import json
import os
import unittest
from unittest.mock import patch

import httpx
import pymupdf
from docx import Document
from fastapi.testclient import TestClient

from app.benchmark import read_rows, summary, metrics, MODEL, predict
from app.cases import JOBS, check_cases
from app.features import extract
from app.main import app
from app.matcher import analyze
from app.model_provider import ENDPOINT, mask
from app.resume_parser import MAX_UPLOAD_BYTES, _validate_file

example = JOBS[0]
PAIR = {"resume": example["cases"][0][1], "jd": example["jd"]}


class Matching(unittest.TestCase):
    def test_example(self):
        r = analyze(**PAIR)
        self.assertEqual((r["score"], r["label"], r["gaps"]), (78, 1, ["Kafka"]))
        self.assertIn("下单", r["evidence"][0]["resume"])

    def test_degree_and_years(self):
        r = analyze("硕士，2020年毕业，三年经验，使用 Golang 和 K8s", "要求本科以上，2-5 年经验，掌握 Go 和 Kubernetes")
        self.assertEqual(r["label"], 1)
        self.assertEqual(r["hard_requirements"]["years_experience"]["actual"], 3)
        self.assertIsNone(extract("2023年毕业，负责 12 个项目").years)
        self.assertEqual(extract("2.5 年开发经验").years, 2.5)

    def test_unmet_and_unknown(self):
        self.assertEqual(analyze(example["cases"][3][1], example["jd"])["label"], 0)
        r = analyze("本科，应届生，熟悉 Docker。", "要求本科，1年经验，熟悉 Docker。")
        self.assertEqual(r["label"], 0)
        r = analyze("用 Python 编写数据处理任务", "本科，3年以上经验，Python 开发")
        self.assertIsNone(r["label"])
        self.assertEqual(r["score_breakdown"]["hard_penalty"],0)

    def test_no_skills(self):
        self.assertIsNone(analyze(PAIR["resume"], "负责对外宣传和客户沟通工作")["score"])

    def test_negation_and_aliases(self):
        r = extract("我不会 Java，熟悉 JavaScript，未接触过 Redis，熟悉 K8s 和 Vue3")
        self.assertEqual(set(r.evidence), {"JavaScript", "Kubernetes", "Vue"})
        self.assertEqual(extract("Java 项目未参与开发。负责用 Java 实现接口。").mentions, {})

    def test_indirect_evidence(self):
        cv = "在 Java、Python 项目组负责日程协调，未直接参与开发。"
        r = analyze(cv, "Java、Python 后端软件开发岗位")
        self.assertEqual(r["matched_skills"], [])
        self.assertTrue(r["evidence"][0]["mention"])

    def test_regression(self):
        self.assertEqual(check_cases()["metrics"]["tp"], 18)
        self.assertEqual(check_cases()["metrics"]["fp"], 0)
        self.assertEqual(check_cases(check_context=False)["metrics"]["fp"], 2)


class Service(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"AI_BACKEND": "tokenhub", "TENCENT_API_KEY": "", "DEMO_PASSWORD": "", "REQUIRE_AUTH": "0",
                                    "TENCENT_MODEL": "hy4-flash"})
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)

    def test_private(self):
        os.environ["DEMO_PASSWORD"] = "demo-pass"
        self.assertEqual(self.client.get("/api/jobs").status_code, 401)
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        auth = base64.b64encode(b"demo:demo-pass").decode()
        self.assertEqual(self.client.get("/api/jobs",headers={"Authorization":"Basic "+auth}).status_code, 200)

    def test_no_secret(self):
        os.environ["TENCENT_API_KEY"] = "fake-secret"
        r = self.client.get("/api/model-info")
        self.assertNotIn("fake-secret",r.text)
        self.assertTrue(r.json()["runtime"]["configured"])
        self.assertEqual(r.headers["cache-control"],"no-store")

    def test_input(self):
        resp = self.client.post("/api/analyze",json={"resume":" "*25,"jd":"sensitive"})
        self.assertEqual(resp.status_code,422)
        self.assertNotIn("sensitive", resp.text)
        self.assertEqual(self.client.post("/api/analyze",json=PAIR, headers={"Sec-Fetch-Site":"cross-site"}).status_code,403)

    @patch("app.model_provider.httpx.post")
    def test_local_no_network(self, post):
        result = self.client.post("/api/analyze",json={**PAIR,"use_cloud":True}).json()
        self.assertEqual(result["cloud"]["status"], "fallback")
        os.environ["TENCENT_API_KEY"] = "fake"
        result = self.client.post("/api/analyze",json=PAIR).json()
        self.assertEqual(result["cloud"]["status"], "off")
        ranking = self.client.post("/api/recommend",json={"resume":PAIR["resume"]}).json()
        self.assertEqual(len(ranking),10)
        self.assertEqual(ranking[0]["title"], example["title"])
        post.assert_not_called()

    @patch("app.model_provider.httpx.post")
    def test_tencent_contract(self, post):
        os.environ["TENCENT_API_KEY"] = "fake"
        data = {"semantic":90,"reason":"订单开发经验","suggestions":["补充实际工作范围"],"rewrite":"负责订单模块"}
        post.return_value=httpx.Response(200, json={"id":"test-123","model":"hy4-flash","usage":{"total_tokens":123},
                "choices":[{"message":{"content":json.dumps(data)}}]})
        pair = {**PAIR, "resume":"姓名：李同学，13800000000，student@example.org。"+PAIR["resume"]}
        preview = self.client.post("/api/cloud-preview", json=pair).json()
        r=self.client.post("/api/analyze",json={**pair,"use_cloud":True}).json()
        self.assertEqual(r["score"],81)
        self.assertEqual(r["cloud"]["status"], "success")
        self.assertEqual(r["cloud"]["request_id"],"test-123")
        self.assertEqual(post.call_args.args[0], ENDPOINT)
        payload = post.call_args.kwargs["json"]
        self.assertEqual(json.loads(payload["messages"][1]["content"]),preview)
        self.assertNotIn("李同学",str(payload))
        self.assertNotIn("13800000000",str(payload))
        self.assertNotIn("example.org",str(payload))
        self.assertEqual(payload["model"],"hy4-flash")

    @patch("app.model_provider.httpx.post")
    def test_tencent_errors(self, post):
        os.environ["TENCENT_API_KEY"]="fake"
        for reply in [httpx.Response(403,text="secret-cloud-detail"), httpx.Response(200,json={"choices":[]}),
                      httpx.Response(200,json={"choices":[{"message":{"content":"{}"}}]}), httpx.ReadTimeout("demo")]:
            post.side_effect=[reply]
            r=self.client.post("/api/analyze",json={**PAIR,"use_cloud":True}).json()
            self.assertEqual(r["cloud"]["status"], "fallback")
            self.assertIsNone(r["score_breakdown"]["semantic"])
            self.assertNotIn("secret-cloud-detail",str(r))

    def test_upload(self):
        doc=Document()
        doc.add_paragraph(PAIR["resume"])
        file=BytesIO()
        doc.save(file)
        result=self.client.post("/api/resume/parse",files={"file":("cv.docx",file.getvalue())}).json()
        self.assertEqual(result["source"], "docx-text")
        self.assertFalse(result["stored"])
        with pymupdf.open() as pdf:
            page=pdf.new_page()
            page.insert_text((50,50),"Python engineer with three years of FastAPI and database experience.")
            res=self.client.post("/api/resume/parse",files={"file":("cv.pdf",pdf.tobytes())})
            self.assertEqual(res.json()["source"], "pdf-text")
            for i in range(6):
                pdf.new_page()
            self.assertEqual(self.client.post("/api/resume/parse",files={"file":("cv.pdf",pdf.tobytes())}).status_code,413)

    def test_invalid_files(self):
        for name,blob,code in [("cv.exe",b"x",415),("cv.pdf",b"image",415),("cv.docx",b"",400),("cv.pdf",b"%PDF-x",400)]:
            self.assertEqual(self.client.post("/api/resume/parse",files={"file":(name,blob)}).status_code,code)


class Corpus(unittest.TestCase):
    def test_report(self):
        data=summary()
        self.assertEqual(data["positive"]+data["negative"],data["pairs"])
        self.assertEqual(sum(data["source"]["raw_labels"].values())-sum(data["source"]["excluded"].values()),data["pairs"])
        self.assertIsNotNone(data["report"])

    def test_reproduce(self):
        rows=read_rows()
        model=json.loads(MODEL.read_text())
        jobs=[{r[1] for r in group} for group in rows.values()]
        self.assertEqual(len(set.union(*jobs)),sum(map(len,jobs)))
        for key,head in [("logistic",model),("contextual",model["contextual"])]:
            predictions=[predict(r[3],head)>=head["threshold"] for r in rows["test"]]
            report=metrics([r[2] for r in rows["test"]],predictions)
            self.assertEqual({**report,"threshold":head["threshold"]},summary()["report"][key])


if __name__=="__main__":
    unittest.main()
