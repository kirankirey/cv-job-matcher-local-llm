from urllib.parse import urlparse

import numpy as np
import trafilatura
from docx import Document
from openai import OpenAI
from pydantic import BaseModel
from pypdf import PdfReader

client = OpenAI(base_url="http://localhost:1234/v1", api_key="lm-studio")
CHAT_MODEL = "qwen2.5-3b-instruct"
EMBED_MODEL = "text-embedding-nomic-embed-text-v1.5@q4_k_m"
SCALE_LOW, SCALE_HIGH = 0.65, 0.92  # calibrated from our marketing vs nursing test


class Profile(BaseModel):
    job_title: str = ""
    skills: list[str] = []
    years_experience: float = 0
    education: str = ""


class Tips(BaseModel):
    summary: str = ""
    titles: list[str] = []
    details: list[str] = []


def extract_text(file) -> str:
    name = file.name.lower()
    if name.endswith(".pdf"):
        return "\n".join(p.extract_text() or "" for p in PdfReader(file).pages)
    if name.endswith(".docx"):
        return "\n".join(p.text for p in Document(file).paragraphs)
    return file.read().decode("utf-8", errors="ignore")


def fetch_job_text(url: str) -> str:
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError("Please paste a full link that starts with http or https.")
    html = trafilatura.fetch_url(url)
    text = trafilatura.extract(html, include_comments=False) if html else None
    if not text or len(text) < 300:
        raise ValueError(
            "Could not read a job description from this page. Some sites need a login "
            "or load their text with JavaScript. Use 'Paste text' instead."
        )
    return text


def ask_json(prompt: str, model_cls, retries: int = 2):
    for _ in range(retries):
        r = client.chat.completions.create(
            model=CHAT_MODEL,
            temperature=0,
            messages=[
                {"role": "system", "content": "You are a precise recruiter assistant. Reply with JSON only."},
                {"role": "user", "content": prompt},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {"name": model_cls.__name__, "strict": True, "schema": model_cls.model_json_schema()},
            },
        )
        try:
            return model_cls.model_validate_json(r.choices[0].message.content)
        except Exception:
            continue
    return model_cls()


def embed(text: str) -> np.ndarray:
    r = client.embeddings.create(model=EMBED_MODEL, input=text[:6000])
    return np.array(r.data[0].embedding)


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def scale(sim: float, low: float = SCALE_LOW, high: float = SCALE_HIGH) -> float:
    return max(0.0, min(1.0, (sim - low) / (high - low)))


def status_label(score: float) -> str:
    if score >= 70:
        return "Strong match"
    if score >= 40:
        return "Partial match"
    return "Weak match"


def analyze(cv_text: str, jd_text: str) -> dict:
    cv = ask_json(
        "Extract from this CV: skills as a flat list where each item is ONE single skill, tool or technology "
        "(no parentheses and no grouping), only skills that literally appear in the text, "
        "total years of professional experience, and highest education.\n\n" + cv_text[:5000],
        Profile,
    )
    jd = ask_json(
        "Extract from this job description: the job title, required skills as a flat list where each item is "
        "ONE single skill, tool or technology (no parentheses and no grouping), only skills that literally "
        "appear in the text, minimum years of experience required, and education required.\n\n" + jd_text[:5000],
        Profile,
    )

    cv_lower = cv_text.lower()
    cv_skill_set = {s.lower().strip() for s in cv.skills}
    jd_skills = [s.strip() for s in jd.skills if s.strip()]

    matched, missing = [], []
    for s in jd_skills:
        key = s.lower()
        (matched if key in cv_skill_set or key in cv_lower else missing).append(s)

    skill_score = len(matched) / len(jd_skills) if jd_skills else 0.0
    sim = cosine(embed("search_document: " + cv_text), embed("search_query: " + jd_text))
    sem_score = scale(sim)

    parts = [(0.55, skill_score), (0.25, sem_score)]
    breakdown = {
        "Skills Overlap": round(skill_score * 100),
        "Semantic / Meaning Similarity": round(sem_score * 100),
    }
    if jd.years_experience > 0:
        exp_score = min(cv.years_experience / jd.years_experience, 1.0)
        parts.append((0.20, exp_score))
        breakdown["Experience Alignment"] = round(exp_score * 100)
    score = round(100 * sum(w * s for w, s in parts) / sum(w for w, _ in parts))
    status = status_label(score)
    
    
    if score >= 70:
        focus = "The CV is a strong fit. Give 3 tips that make the strongest points easy to spot for this role."
    elif score >= 40:
        focus = "The CV is a partial fit. Give 3 tips on how to present real, relevant experience for this role."
    else:
        focus = (
            "The CV is a poor fit for this role. Tip 1: name the biggest requirement of the role that the "
            "candidate lacks, such as a qualification, licence or core skill. "
            "Tip 2: say honestly what, if anything, transfers. "
            "Tip 3: suggest the kind of role that fits the candidate's real skills better. "
            "Do not claim that unrelated skills qualify the candidate for this role."
        )

    tips = ask_json(
        f"Target role: {jd.job_title or 'not stated'}\n"
        f"Role requirements: {jd_skills}\n"
        f"Education asked: {jd.education or 'not stated'}\n"
        f"Experience asked: {jd.years_experience:g} years\n\n"
        f"Candidate skills: {cv.skills}\n"
        f"Candidate education: {cv.education or 'not stated'}\n"
        f"Candidate experience: {cv.years_experience:g} years\n\n"
        f"Verdict from our scoring code: {score}/100, {status}. Matched: {matched}. Missing: {missing}.\n"
        f"{focus}\n"
        "Fill the JSON. summary: 2 honest sentences about the fit that agree with the verdict. "
        "titles: exactly 3 titles of 2 to 4 words each about the content of the advice. "
        "details: exactly 3 sentences, one per title, in the same order. "
        "Rules: write about the candidate as 'the candidate' and never use he, she, her or his. "
        "Do not mention CV sections. Never suggest claiming experience or skills the candidate does not have. "
        "Do not invent numbers.",
        Tips,
    )

    return {
        "score": score,
        "status": status_label(score),
        "job_title": jd.job_title,
        "matched": matched,
        "missing": missing,
        "breakdown": breakdown,
        "cv_years": cv.years_experience,
        "jd_years": jd.years_experience,
        "tips": tips,
        "raw_similarity": round(sim, 3),
        "cv_skills": cv.skills,
        "jd_skills": jd.skills,
        "status":status,
    }