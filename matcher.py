import numpy as np
from docx import Document
from openai import OpenAI
from pydantic import BaseModel
from pypdf import PdfReader

# LM Studio local server (Developer tab -> Start Server)
client = OpenAI(base_url="http://localhost:1234/v1", api_key="lm-studio")
CHAT_MODEL = "qwen2.5-3b-instruct"  # copy the exact name from http://localhost:1234/v1/models
EMBED_MODEL = "text-embedding-nomic-embed-text-v1.5@q4_k_m"


class Profile(BaseModel):
    skills: list[str] = []
    years_experience: float = 0
    education: str = ""


class Tips(BaseModel):
    summary: str = ""
    improvements: list[str] = []


# ---------- Step 1: read the CV ----------
def extract_text(file) -> str:
    name = file.name.lower()
    if name.endswith(".pdf"):
        return "\n".join(p.extract_text() or "" for p in PdfReader(file).pages)
    if name.endswith(".docx"):
        return "\n".join(p.text for p in Document(file).paragraphs)
    return file.read().decode("utf-8", errors="ignore")


# ---------- Step 2: LLM turns messy text into structured JSON ----------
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


# ---------- Step 3: embeddings for meaning-level similarity ----------
def embed(text: str) -> np.ndarray:
    r = client.embeddings.create(model=EMBED_MODEL, input=text[:6000])
    return np.array(r.data[0].embedding)


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def scale(sim: float, low: float = 0.65, high: float = 0.92) -> float:
    # raw cosine for nomic usually sits between 0.4 and 0.85, so we stretch it to 0..1
    return max(0.0, min(1.0, (sim - low) / (high - low)))


def status_label(score: float) -> str:
    if score >= 75:
        return "Strong match"
    if score >= 55:
        return "Good match"
    if score >= 35:
        return "Partial match"
    return "Weak match"


# ---------- Step 4: code (not the LLM) calculates the score ----------
def analyze(cv_text: str, jd_text: str) -> dict:
    cv = ask_json(
        "Extract from this CV: skills as a flat list where each item is ONE single skill, tool or technology "
        "(no parentheses and no grouping), only skills that literally appear in the text, "
        "total years of professional experience, and highest education.\n\n" + cv_text[:5000],
        Profile,
    )
    jd = ask_json(
        "Extract from this job description: required skills as a flat list where each item is ONE single skill, "
        "tool or technology (no parentheses and no grouping), only skills that literally appear in the text, "
        "minimum years of experience required, and education required.\n\n" + jd_text[:5000],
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
        "Skills overlap": round(skill_score * 100),
        "Meaning similarity": round(sem_score * 100),
    }
    if jd.years_experience > 0:
        exp_score = min(cv.years_experience / jd.years_experience, 1.0)
        parts.append((0.20, exp_score))
        breakdown["Experience"] = round(exp_score * 100)
    score = round(100 * sum(w * s for w, s in parts) / sum(w for w, _ in parts))

    skill_tips = [
        f"{s}: add it to your Skills section if you have really used it. If not, it is worth learning."
        for s in missing[:5]
    ]

    tips = ask_json(
        f"Job description:\n{jd_text[:3000]}\n\nCV:\n{cv_text[:3000]}\n\n"
        "Write a 2 sentence summary of how well this CV fits this job. "
        "Then give 3 improvements to the wording or structure of the CV that help for this job "
        "(for example: stronger action verbs, a short summary at the top, "
        "results placed first in each role). "
        "Do not mention missing skills. Do not invent facts or numbers.",
        Tips,
    )
    

    return {
        "score": score,
        "status": status_label(score),
        "matched": matched,
        "missing": missing,
        "breakdown": breakdown,
        "cv_years": cv.years_experience,
        "jd_years": jd.years_experience,
        "tips": tips,
        "cv_skills":cv.skills,
        "jd_skills":jd.skills,
        "raw_similarity": round(sim, 3),
        "skill_tips":skill_tips,
    }