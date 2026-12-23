"""Extract auditable evidence without sharing source documents with a third party."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import math
import re
import unicodedata


SKILLS = {
    "Go": "golang", "Python": "python3", "Java": "java8|java17", "Spring Boot": "springboot",
    "Spring Cloud": "springcloud", "Vue": "vue2|vue3|vue.js|vue 3", "React": "reactjs|react.js",
    "JavaScript": "js|es6", "TypeScript": "ts", "Node.js": "nodejs", "HTML": "html5", "CSS": "css3",
    "Kubernetes": "k8s", "PostgreSQL": "postgres|pgsql", "MySQL": "mysql8", "SQL": "结构化查询语言",
    "CI/CD": "持续集成|持续交付", "REST API": "restful|rest api|restful api",
    "机器学习": "machine learning", "深度学习": "deep learning", "NLP": "自然语言处理",
    "RAG": "检索增强生成", "LLM": "大语言模型|大模型", "数据分析": "data analysis",
    "数据可视化": "data visualization", "自动化测试": "test automation", "接口测试": "api testing",
    "微服务": "microservices", "分布式": "distributed systems", "推荐系统": "recommender systems",
    "计算机视觉": "computer vision", "Power BI": "powerbi", "C++": "cpp", "C#": "csharp",
    "Android": "安卓", "容器化": "containerization", "对象存储": "cos", "腾讯云": "tencent cloud",
}
for _skill in ("FastAPI Flask Django Gin MyBatis Redis MongoDB Elasticsearch Kafka RabbitMQ "
               "Docker Linux Git GitHub Nginx Jenkins Maven Hadoop Spark Hive Flink ETL "
               "Pandas NumPy Excel Tableau PyTorch TensorFlow Transformer OpenCV scikit-learn "
               "LangChain Selenium Playwright pytest JMeter Postman Appium Jira Figma "
               "Webpack Vite Pinia Redux Next.js Tailwind Swift Kotlin iOS Flutter Dart PHP "
               "Rust Scala Ruby Angular AWS Azure Oracle JavaEE .NET Grafana Prometheus "
               "Ansible Shell Bash TCP/IP HTTP GIS MATLAB SAP Unity").split():
    SKILLS.setdefault(_skill, "")

ALIASES = {alias.lower(): key for key, aliases in SKILLS.items()
           for alias in [key, *aliases.split('|')] if alias}
PATTERN = re.compile(r'(?<![a-z0-9])(' + '|'.join(re.escape(x) for x in sorted(ALIASES, key=len, reverse=True))
                     + r')(?![a-z0-9])', re.I)
DEGREES = ("大专", "本科", "硕士", "博士")
NEGATED = re.compile(r"(?:不(?:会|熟悉|具备|要求|需要|了解|掌握)|未(?:用过|接触过?|使用过?|掌握)|尚无|缺少|没有|无需|无)(?:任何|使用|相关|掌握)?\s*$|\bno (?:experience (?:with|in) )?$", re.I)
OPTIONAL = re.compile("加分|优先|更佳|优选|非必需|可选|preferred|nice to have", re.I)
NUMS = dict(zip("零一二三四五六七八九十两", range(12)))
NUMS["两"] = 2
YEAR = re.compile(r"(?<![\d.])(\d{1,2}(?:\.\d+)?|[一二两三四五六七八九十])\s*(?:[-~至到–]\s*\d+)?\s*\+?\s*(?:年(?!级|毕业|制)|years?\b)", re.I)


@dataclass
class Profile:
    evidence: dict[str, str]
    optional: set[str]
    education: str | None
    years: float | None
    mentions: dict[str, str]


def clean(text: str) -> str:
    return unicodedata.normalize("NFKC", text).strip()


def extract(text: str, *, job: bool = False, check_context: bool = True) -> Profile:
    text = clean(text)
    evidence, optional, required, degrees, years = {}, set(), set(), [], []
    mentions = {}
    for line in re.split(r"[。；;!！?？\n]+", text):
        # Sentence-scoped disclaimers do not invalidate other projects on the CV.
        indirect = not job and check_context and re.search(
            r"(?:未|没有|并未|不曾|从未)(?:实际|直接|亲自|独立)?(?:参与|负责|从事|进行)(?:过)?(?:实际|具体|代码|项目|相关|业务)?(?:编码|编程|开发|实施|实操|实践|测试|运维)|仅(?:听说|听过|了解概念)", line)
        for phrase in re.split(r"[,，]", line):
            phrase = phrase.strip()
            if not phrase:
                continue
            bonus = job and OPTIONAL.search(phrase)
            for match in PATTERN.finditer(phrase):
                if NEGATED.search(phrase[:match.start()]) or re.match(r"\s*(?:经验)?(?:不限|不要求|不做要求)", phrase[match.end():]):
                    continue
                key = ALIASES[match[0].lower()]
                if indirect:
                    mentions.setdefault(key, line[:200])
                    continue
                evidence.setdefault(key, phrase[max(0, match.start()-38):match.end()+60])
                (optional if bonus else required).add(key)
            if bonus:
                continue
            if not re.search("学历不限|不限学历|学历无要求", phrase):
                phrase = phrase.replace("专科", "大专").replace("学士", "本科").replace("研究生", "硕士")
                degrees.extend(i for i, name in enumerate(DEGREES) if name in phrase)
            if re.search("无经验|无工作经验|应届|经验不限|不限经验|零经验", phrase):
                years.append(0)
            for match in YEAR.finditer(phrase):
                token = match[1]
                value = NUMS[token] if token in NUMS else float(token)
                if value <= 50 and not re.search(r"(?:学制|毕业于|20)$", phrase[:match.start()]):
                    years.append(value)
    degree = DEGREES[(min if job else max)(degrees)] if degrees else None
    return Profile(evidence, optional - required, degree, max(years, default=None),
                   {k: v for k, v in mentions.items() if k not in evidence})


# These features contain only similarities. The English benchmark never stores words or raw CVs.
STOP = set("the for and that are this have will into from with our has who your its can their but all not more you any they was been other were than such which through job work working his her she requirements experience skills years".split())
FEATURES = ("cosine", "word_coverage", "bigram_coverage", "skill_coverage", "skill_jaccard", "bigram_cosine")


def document(text: str):
    words = [w for w in re.findall(r"[a-z][a-z0-9+#.\-]*", clean(text).lower()) if len(w)>2 and w not in STOP]
    return Counter(words), Counter(zip(words, words[1:])), set(extract(text, check_context=False).evidence)


def cosine(left, right):
    norm = math.sqrt(sum(v*v for v in left.values()) * sum(v*v for v in right.values()))
    return sum(n * left[key] for key, n in right.items()) / norm if norm else 0


def pair_features(resume, job):
    a, aa, sa = resume
    b, bb, sb = job
    values = (cosine(a, b), len(a.keys() & b.keys()) / max(len(b), 1),
              len(aa.keys() & bb.keys()) / max(len(bb), 1), len(sa & sb) / max(len(sb), 1),
              len(sa & sb) / max(len(sa | sb), 1), cosine(aa, bb))
    return [round(v, 6) for v in values]
