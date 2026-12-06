import streamlit as st

from matcher import analyze, extract_text

st.set_page_config(page_title="CV Job Matcher", page_icon="🎯")
st.title("CV to Job Matcher")
st.caption("Runs fully on your computer with a local LLM. Your CV never leaves your machine.")

cv_file = st.file_uploader("Upload your CV", type=["pdf", "docx", "txt"])
jd = st.text_area("Paste the job description", height=250)

if st.button("Screen my CV", disabled=not (cv_file and jd.strip())):
    cv_text = extract_text(cv_file)
    if len(cv_text.strip()) < 100:
        st.error("Could not read text from this CV. If it is a scanned PDF, export a text based PDF.")
        st.stop()

    with st.spinner("Reading and scoring..."):
        res = analyze(cv_text, jd)

    st.metric("Match score", f"{res['score']} / 100", res["status"])

    for label, value in res["breakdown"].items():
        st.write(label)
        st.progress(value / 100)
    st.caption(f"Your experience: {res['cv_years']} years | Job asks for: {res['jd_years']} years")

    left, right = st.columns(2)
    left.subheader("Matched skills")
    left.write(", ".join(res["matched"]) or "None found")
    right.subheader("Missing skills")
    right.write(", ".join(res["missing"]) or "None, nice work")

    st.subheader("Where to improve")
    st.write(res["tips"].summary)
    for tip in res["tips"].improvements:
        st.write("- " + tip)

    if res["skill_tips"]:
        st.subheader("Skill gaps")
        for t in res["skill_tips"]:
            st.write("- " + t)

    with st.expander("Debug: what the LLM extracted"):
        st.write("CV skills:", res["cv_skills"])
        st.write("Job skills:", res["jd_skills"])
        st.write("Raw similarity:", res["raw_similarity"])