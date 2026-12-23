from __future__ import annotations

import re
from . import model_provider
from .features import extract, DEGREES
from .settings import CONFIG


def requirement(required, actual, degree=False):
    if not required:
        met = True
    elif actual is None:
        met = None
    elif degree:
        met = DEGREES.index(actual) >= DEGREES.index(required)
    else:
        met = actual >= required
    return {"required": required, "actual": actual, "met": met}


def analyze(resume: str, jd: str, use_cloud: bool = False, *, check_context: bool = True) -> dict:
    cv, job = extract(resume, check_context=check_context), extract(jd, job=True)
    rules = {"education": requirement(job.education, cv.education, True),
             "years_experience": requirement(job.years, cv.years)}
    penalty = CONFIG["hard_penalty"] * sum(item["met"] is False for item in rules.values())
    unknown = [k for k, item in rules.items() if item["met"] is None]
    skills = [{"skill": key, "job": phrase, "resume": cv.evidence.get(key),
               "mention": cv.mentions.get(key), "optional": key in job.optional, "weight": 1 if key in job.optional else 2}
              for key, phrase in job.evidence.items()]
    hit = [s["skill"] for s in skills if s["resume"]]
    gaps = [s["skill"] for s in skills if not s["resume"]]
    earned = sum(s["weight"] for s in skills if s["resume"])
    total = sum(s["weight"] for s in skills)
    coverage = round(100*earned/total, 1) if total else None
    cloud = model_provider.review(resume, jd) if use_cloud else {"status": "off"}
    semantic = cloud.get("semantic")
    weight = (CONFIG["semantic_weight"] if total else 1) if semantic is not None else 0
    indirect = [s["skill"] for s in skills if s["mention"]]
    if not total and semantic is None:
        score, label = None, None
        verdict = "待补充岗位要求"
    else:
        score = max(0, round((coverage or 0)*(1-weight) + (semantic or 0)*weight - penalty))
        label = int(score >= CONFIG["threshold"] and not penalty) if not unknown or penalty else None
        verdict = ("硬性条件有差距" if penalty else "需核实硬性条件" if unknown else
                   "建议优先考虑" if label else "建议先补充经历")
    if semantic is not None and semantic < 40 and label == 1:
        label, verdict = 0, "职责相关性偏低"
    tips = []
    if indirect:
        tips.append(f"简历中提到了{'、'.join(indirect)}，但同一句中没有明确的实操经历。这部分未计分，请区分团队技术栈和个人贡献。")
    if penalty:
        tips.append("先确认岗位是否接受同等项目经历，按实际学历和年限填写。")
    if unknown:
        names = "、".join("学历" if k == "education" else "工作年限" for k in unknown)
        tips.append(f"简历未明确写出{names}，请核实并补充，当前不扣分。")
    if not skills:
        tips.append("岗位中没有识别出技能词，请补充技术要求或使用腾讯云分析岗位职责。")
    if semantic is not None:
        # Advice must not encourage adding a tool merely because it appears in the JD.
        # Keep the classifier outputs and the measured generation time unchanged.
        def unsupported(text):
            return [key for key in extract(text).evidence if key not in cv.evidence]

        safe_tips = []
        for suggestion in cloud["suggestions"]:
            missing = unsupported(suggestion)
            if missing:
                suggestion = (f"技能核对提醒　原文没有{'、'.join(missing)}的实操证据。"
                              "只有亲自使用过才补充具体任务，否则请保留为学习目标。")
            if suggestion not in safe_tips:
                safe_tips.append(suggestion)
        cloud["suggestions"] = safe_tips
        unsupported_rewrite = unsupported(cloud["rewrite"])
        if unsupported_rewrite:
            cloud["rewrite"] = ("系统已隐藏涉及未核实技能的改写。请先核对"
                                + "、".join(unsupported_rewrite) + "的实际经历。")
            cloud["rewrite_withheld"] = True
        tips.extend(cloud["suggestions"])
        if not cloud["suggestions"]:
            tips.append("混元没有给出具体修改建议。如有相关经历，请先写清自己实际负责的任务，再重新分析。")
    else:
        if hit:
            tips.append(f"选一个使用过{'、'.join(hit[:2])}的项目，写清你负责的功能、解决的问题与可核验的结果。")
        if gaps:
            missing = [s["skill"] for s in skills if not s["resume"] and not s["optional"]] or gaps
            tips.append(f"核对{'、'.join(missing[:3])}的使用经历。有实操再补充项目细节，尚未实践的技能请留作学习目标。")
    result = {
        "score": score, "label": label, "verdict": verdict, "threshold": CONFIG["threshold"],
        "score_breakdown": {"semantic": semantic, "lexical": coverage, "semantic_weight": weight,
                            "earned": earned, "total": total, "hard_penalty": penalty},
        "cloud": cloud, "provider": cloud["model"] if semantic is not None else "本地规则",
        "matched_skills": hit, "gaps": gaps, "evidence": skills, "hard_requirements": rules,
        "suggestions": tips, "disclaimer": "分数仅反映文本证据，不代表录用概率。请逐条核实后再修改简历。",
    }
    if all(len(re.findall(r"[a-zA-Z]{3,}", text)) >= 25 and not re.search("[一-龥]", text)
           for text in (resume, jd)):
        from .benchmark import classify
        result["english_experiment"] = classify(resume, jd)
    return result
