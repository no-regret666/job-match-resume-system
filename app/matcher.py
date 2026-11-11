from .model_provider import ModelProvider


def analyze(resume: str, jd: str, provider: ModelProvider) -> dict:
    resume_info = provider.extract(resume)
    jd_info = provider.extract(jd)
    resume_skills = set(resume_info.skills)
    jd_skills = set(jd_info.skills)
    matched = sorted(resume_skills & jd_skills)
    gaps = sorted(jd_skills - resume_skills)
    lexical_score = round(100 * len(matched) / max(len(jd_skills), 1))
    semantic_score = provider.similarity(resume, jd)
    education_ok = not jd_info.education or resume_info.education == jd_info.education
    experience_ok = resume_info.years_experience >= jd_info.years_experience
    hard_penalty = (0 if education_ok else 15) + (0 if experience_ok else 15)
    score = max(0, min(100, round(0.65 * semantic_score + 0.35 * lexical_score - hard_penalty)))
    return {
        "score": score,
        "score_breakdown": {"semantic": semantic_score, "lexical": lexical_score, "hard_penalty": hard_penalty},
        "provider": f"{provider.name}@{provider.version}",
        "matched_skills": matched,
        "gaps": gaps,
        "hard_requirements": {
            "education": {"required": jd_info.education, "met": education_ok},
            "years_experience": {"required": jd_info.years_experience, "actual": resume_info.years_experience, "met": experience_ok},
        },
        "suggestions": provider.rewrite(resume, gaps),
        "disclaimer": "匹配分数用于辅助决策，不替代真实招聘判断。",
    }
