
# CV to Job Matcher

A local AI app that screens a CV against a job description. Upload a CV, paste a job link or text and get a match score, a skill gap analysis and honest tips on where to improve.

Everything runs on your own computer with a small local LLM. Your CV never leaves your machine.

<!-- Add a screenshot or demo GIF here: ![demo](demo.gif) -->

## Features

- Upload a CV as PDF, DOCX or TXT
- Read the job from a **URL** or from pasted text
- Overall match score out of 100 with a status: Strong, Partial or Weak
- Score breakdown: skills overlap, meaning similarity and experience alignment
- Matched and missing skills side by side
- Tips written for the score: polish for strong matches and honest gap advice for weak ones
- Debug panel showing what the LLM extracted

## How it works

The core idea is **the LLM reads and code scores**. Small models are good at reading messy text but unreliable at math, so the final number never comes from the LLM.

```
CV file ──► plain text ──┐
                         ├─► LLM extracts skills, years, job title (JSON)
Job URL or text ─────────┘
                              │
        ┌─────────────────────┼──────────────────────┐
        ▼                     ▼                      ▼
  Skills overlap        Meaning similarity      Experience ratio
  (exact checks)        (embeddings)            (CV years / asked years)
        └─────────────────────┼──────────────────────┘
                              ▼
                 Weighted score (code, explainable)
                              ▼
        LLM writes tips using the verdict from the code
```

Scoring weights: 55% skills, 25% meaning and 20% experience. If the job does not state years of experience, that part is left out and the other weights are rescaled so missing information never gives free points.

Status levels: Strong is 70 to 100, Partial is 40 to 69 and Weak is below 40.

## Tech stack

| Area              | Tools                                                   |
| ----------------- | ------------------------------------------------------- |
| Language          | Python 3.12                                             |
| UI                | Streamlit with custom CSS cards                         |
| Local LLM server  | LM Studio (OpenAI compatible API at `localhost:1234`) |
| LLM client        | `openai` Python package                               |
| Structured output | Pydantic models with JSON schema responses              |
| File reading      | `pypdf` and `python-docx`                           |
| Job page reading  | `trafilatura`                                         |
| Math              | `numpy`                                               |

## Models used

| Purpose             | Model                                           |
| ------------------- | ----------------------------------------------- |
| Extraction and tips | `qwen2.5-3b-instruct` (Q4)                    |
| Embeddings          | `text-embedding-nomic-embed-text-v1.5@q4_k_m` |

Designed for a laptop with **4GB VRAM**. Context length is set to 4096 in LM Studio.

**Why not the q2_k embedding?** In testing, the 2 bit version scored a cooking sentence and a stock market sentence as 0.916 vs 0.906 similar, a gap of 0.011. The 4 bit version scored 0.842 vs 0.320, a gap of 0.521. Too much compression broke the model, so we use `q4_k_m`.

**Calibration.** Raw similarity between two professional documents is always high. We measured a marketing CV against a marketing job (0.892) and a nursing job (0.665) and mapped 0.65 to 0.92 onto 0 to 100 percent. Values are set in `matcher.py` as `SCALE_LOW` and `SCALE_HIGH`.

## How to run

### 1. Prepare LM Studio

1. Download and load `qwen2.5-3b-instruct` (Q4) and `nomic-embed-text-v1.5` (`q4_k_m`).
2. Set the context length to 4096.
3. Open the Developer tab and click **Start Server**.
4. Open `http://localhost:1234/v1/models` and check the exact model names.
5. If your names differ, update `CHAT_MODEL` and `EMBED_MODEL` at the top of `matcher.py`.

### 2. Set up the project (Windows)

```
cd cv_matcher
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On macOS or Linux activate with `source .venv/bin/activate`.

`requirements.txt` should contain:

```
streamlit
openai
pypdf
python-docx
numpy
pydantic
trafilatura
```

### 3. Start the app

```Python
streamlit run app_url.py
```

The app opens in your browser. Keep LM Studio running while you use it.

## Project structure

```
cv_matcher/
├── app.py            Streamlit screen and result cards
├── matcher.py        CV reading, URL reading, LLM extraction, scoring, tips
├── requirements.txt
└── README.md
```

## Known limitations

- Skill matching is exact text, so synonyms such as "social media management" and "social media marketing" are not matched yet.
- Scanned image PDFs have no text and cannot be read.
- Some job sites need a login or load text with JavaScript (LinkedIn is a common case). The app shows a warning and offers the paste option.
- A 3B model can still miss skills or word advice poorly. Always read the debug panel.
- The scale was calibrated with only two test pairs. A larger test set is planned.

Use the URL reader for personal job hunting and respect each site's terms of use.

## Roadmap

- [X] CV upload and job text input
- [X] Hybrid score: LLM extraction plus code scoring plus embeddings
- [X] Calibrated meaning similarity
- [X] Job URL input
- [X] Streamlit UI with score ring, skill gap and tip cards
- [ ] Synonym aware skill matching with skill by skill embeddings
- [ ] Test set of 10 or more CV and job pairs with one command to check regressions
- [ ] Dockerfile and a demo GIF
- [ ] Export the report as PDF
- [ ] Cleaner job page text (remove similar jobs and company blurbs)
- [ ] Compare several jobs against one CV
