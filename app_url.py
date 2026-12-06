import html

import streamlit as st

from matcher_url import analyze, extract_text, fetch_job_text

st.set_page_config(page_title="CV Job Matcher", page_icon="🎯", layout="wide")

st.markdown(
    """<style>
#MainMenu, footer, header {visibility: hidden;}
.block-container {max-width: 1000px; padding-top: 2rem;}
.badge {display:inline-block; padding:3px 12px; border-radius:99px; font-size:.75rem; background:#ecfdf5; color:#047857; border:1px solid #a7f3d0;}
.card-title {font-size:.7rem; letter-spacing:.08em; color:#6b7280; font-weight:600; text-transform:uppercase;}
.panel {border:1px solid #e5e7eb; border-radius:14px; padding:18px; background:#fff; color:#111827; margin-bottom:14px;}
.pill {display:inline-block; padding:3px 10px; border-radius:6px; font-size:.75rem; font-weight:600;}
.chip {display:inline-block; padding:4px 10px; border-radius:6px; font-size:.8rem; margin:3px 4px 3px 0;}
.chip.ok {background:#ecfdf5; color:#047857; border:1px solid #a7f3d0;}
.chip.bad {background:#fef2f2; color:#b91c1c; border:1px solid #fecaca;}
.bar {height:8px; background:#f1f5f9; border-radius:99px; overflow:hidden;}
.bar > div {height:100%; border-radius:99px;}
.ring {width:96px; height:96px; border-radius:50%; display:flex; align-items:center; justify-content:center; flex-shrink:0;}
.ring > div {width:74px; height:74px; border-radius:50%; background:#fff; display:flex; flex-direction:column; align-items:center; justify-content:center;}
.grid2 {display:grid; grid-template-columns:1fr 1fr; gap:14px;}
.box {border-radius:12px; padding:14px;}
.box.ok {background:#f0fdf9; border:1px solid #a7f3d0;}
.box.bad {background:#fff5f5; border:1px solid #fecaca;}
.tipgrid {display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:12px; margin-top:12px;}
.tip {border:1px solid #e5e7eb; border-radius:12px; padding:14px; background:#fff;}
.tip p {font-size:.85rem; color:#4b5563; margin:6px 0 0 0;}
[data-testid="stBaseButton-primary"] {background:#111827; border:none; color:#fff;}
</style>""",
    unsafe_allow_html=True,
)

TEXT = {
    "Strong match": ("Strong Role Alignment", "Your profile covers most of what this role asks for."),
    "Partial match": ("Partial Role Alignment", "You cover some requirements. Close the gaps below to improve."),
    "Weak match": ("Low Role Alignment", "Significant domain or seniority gap between your profile and this role."),
}


def esc(x) -> str:
    # job pages and LLM output are untrusted text, so we escape before putting it inside HTML
    return html.escape(str(x))


def color_for(v: float) -> str:
    return "#16a34a" if v >= 70 else "#f59e0b" if v >= 40 else "#ef4444"


def chips(items, kind: str) -> str:
    return "".join(f'<span class="chip {kind}">{esc(i)}</span>' for i in items) or '<span style="color:#6b7280">None</span>'


@st.cache_data(show_spinner="Reading the job page...")
def load_job(url: str) -> str:
    return fetch_job_text(url)


def render(res: dict):
    score, status = res["score"], res["status"]
    color = color_for(score)
    head, desc = TEXT[status]
    role = res.get("job_title") or "Not detected"

    c1, c2 = st.columns([1, 2])
    c1.markdown(
        f'<div class="panel"><div class="card-title">Overall match score</div>'
        f'<div style="display:flex; gap:16px; align-items:center; margin-top:12px">'
        f'<div class="ring" style="background:conic-gradient({color} {score}%, #e5e7eb 0)">'
        f'<div><b style="font-size:1.6rem">{score}</b><span style="font-size:.7rem; color:#6b7280">/ 100</span></div></div>'
        f'<div><span class="pill" style="background:{color}1a; color:{color}">{esc(status)}</span>'
        f'<div style="font-weight:600; margin-top:6px">{head}</div>'
        f'<div style="color:#6b7280; font-size:.8rem">{desc}</div></div></div>'
        f'<div style="margin-top:14px; font-size:.8rem; color:#6b7280">Target role: '
        f'<b style="color:#111827">{esc(role)}</b></div></div>',
        unsafe_allow_html=True,
    )

    rows = "".join(
        f'<div style="margin-bottom:12px"><div style="display:flex; justify-content:space-between; font-size:.85rem">'
        f"<span>{esc(k)}</span><b style=\"color:{color_for(v)}\">{v}%</b></div>"
        f'<div class="bar"><div style="width:{v}%; background:{color_for(v)}"></div></div></div>'
        for k, v in res["breakdown"].items()
    )
    exp = ""
    if res["jd_years"] > 0:
        exp = (
            f'<span class="pill" style="background:#fffbeb; color:#b45309">'
            f'Your experience: {res["cv_years"]:g} yrs vs. Required: {res["jd_years"]:g} yrs</span>'
        )
    c2.markdown(
        f'<div class="panel"><div class="card-title">Score breakdown</div>'
        f'<div style="margin-top:12px">{rows}</div>{exp}</div>',
        unsafe_allow_html=True,
    )

    matched, missing = res["matched"], res["missing"]
    total = len(matched) + len(missing)
    pct = round(100 * len(matched) / total) if total else 0
    st.markdown(
        f'<div class="panel"><div style="display:flex; justify-content:space-between; align-items:center">'
        f'<b>Skill Gap Analysis</b><span class="pill" style="background:#f1f5f9; color:#374151">'
        f"Requirement coverage: {len(matched)} of {total} ({pct}%)</span></div>"
        f'<div class="grid2" style="margin-top:12px">'
        f'<div class="box ok"><div class="card-title">Matched skills ({len(matched)})</div>{chips(matched, "ok")}</div>'
        f'<div class="box bad"><div class="card-title">Skill gap, missing requirements ({len(missing)})</div>'
        f'{chips(missing, "bad")}'
        f'<p style="font-size:.78rem; color:#6b7280; margin-top:8px">Tip: only add missing skills you genuinely possess. '
        f"If you are pivoting roles, highlight transferable exposure.</p></div></div></div>",
        unsafe_allow_html=True,
    )

    cards = ""
    for i, (title, detail) in enumerate(zip(res["tips"].titles, res["tips"].details), 1):
        cards += f'<div class="tip"><b>0{i} {esc(title)}</b><p>{esc(detail)}</p></div>'
    st.markdown(
        f'<div class="panel"><b>Where to Improve</b>'
        f'<div style="margin-top:10px; padding:12px; border-radius:10px; background:#f8fafc; font-size:.9rem">'
        f'<div class="card-title">Role-fit assessment</div>{esc(res["tips"].summary)}</div>'
        f'<div class="tipgrid">{cards}</div></div>',
        unsafe_allow_html=True,
    )

    with st.expander("Debug: what the LLM extracted"):
        st.write("CV skills:", res.get("cv_skills"))
        st.write("Job skills:", res.get("jd_skills"))
        st.write("Raw similarity:", res.get("raw_similarity"))


st.markdown('<h1 style="margin-bottom:6px">CV to Job Matcher</h1>', unsafe_allow_html=True)
st.markdown('<span class="badge">Runs locally · Your CV never leaves your device</span>', unsafe_allow_html=True)
st.caption("Semantic alignment, skill gap diagnostics and tailored CV tips powered by your local LLM.")

with st.container(border=True):
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown('<div class="card-title">1. Upload your CV</div>', unsafe_allow_html=True)
        cv_file = st.file_uploader("CV", type=["pdf", "docx", "txt"], label_visibility="collapsed")
    with right:
        st.markdown('<div class="card-title">2. Job description source</div>', unsafe_allow_html=True)
        mode = st.radio("Source", ["Job URL", "Paste text"], horizontal=True, label_visibility="collapsed")
        jd = ""
        if mode == "Job URL":
            url = st.text_input("Job link", placeholder="https://...", label_visibility="collapsed")
            if url.strip():
                try:
                    jd = load_job(url.strip())
                    with st.expander(f"Preview extracted job text ({len(jd):,} chars scraped)"):
                        st.write(jd[:3000])
                except ValueError as e:
                    st.warning(str(e))
        else:
            jd = st.text_area("Job description", height=180, label_visibility="collapsed")

if st.button("Screen my CV", type="primary", disabled=not (cv_file and jd.strip())):
    cv_text = extract_text(cv_file)
    if len(cv_text.strip()) < 100:
        st.error("Could not read text from this CV. If it is a scanned PDF, export a text based PDF.")
        st.stop()
    with st.spinner("Reading and scoring..."):
        res = analyze(cv_text, jd)
    render(res)