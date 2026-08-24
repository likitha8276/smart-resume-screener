
import os

import requests
import streamlit as st

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")

st.set_page_config(page_title="Smart Resume Screener", layout="wide")
st.title("📄 Smart Resume Screener")

tab_jobs, tab_resumes, tab_shortlist = st.tabs(
    ["1. Job Description", "2. Upload Resumes", "3. Shortlist"]
)

# --------------------------------------------------------------------------
with tab_jobs:
    st.subheader("Create a job description")
    title = st.text_input("Job title", "Backend Engineer")
    jd_text = st.text_area("Paste the job description", height=220)
    if st.button("Save job description"):
        resp = requests.post(f"{API_BASE}/api/jobs", json={"title": title, "text": jd_text})
        if resp.ok:
            job = resp.json()
            st.success(f"Saved job #{job['id']} — {job['title']}")
            st.json(job)
        else:
            st.error(resp.text)

    st.divider()
    st.subheader("Existing job descriptions")
    jobs_resp = requests.get(f"{API_BASE}/api/jobs")
    if jobs_resp.ok:
        for job in jobs_resp.json():
            with st.expander(f"#{job['id']} — {job['title']}"):
                st.write("Required skills:", ", ".join(job["required_skills"]) or "—")

# --------------------------------------------------------------------------
with tab_resumes:
    st.subheader("Upload resumes")
    files = st.file_uploader(
        "PDF or TXT resumes", type=["pdf", "txt"], accept_multiple_files=True
    )
    if st.button("Upload & parse") and files:
        for f in files:
            resp = requests.post(
                f"{API_BASE}/api/resumes/upload",
                files={"file": (f.name, f.getvalue())},
            )
            if resp.ok:
                st.success(f"Parsed {f.name}")
                st.json(resp.json())
            else:
                st.error(f"{f.name}: {resp.text}")

    st.divider()
    st.subheader("All candidates")
    cand_resp = requests.get(f"{API_BASE}/api/resumes")
    if cand_resp.ok:
        for c in cand_resp.json():
            with st.expander(f"#{c['id']} — {c['name'] or c['source_filename']}"):
                st.write("Email:", c["email"] or "—")
                st.write("Skills:", ", ".join(c["skills"]) or "—")

# --------------------------------------------------------------------------
with tab_shortlist:
    st.subheader("Match candidates to a job")
    jobs_resp = requests.get(f"{API_BASE}/api/jobs")
    cand_resp = requests.get(f"{API_BASE}/api/resumes")

    if jobs_resp.ok and cand_resp.ok:
        jobs = {f"#{j['id']} — {j['title']}": j["id"] for j in jobs_resp.json()}
        candidates = {
            f"#{c['id']} — {c['name'] or c['source_filename']}": c["id"]
            for c in cand_resp.json()
        }

        col1, col2 = st.columns(2)
        job_label = col1.selectbox("Job", list(jobs.keys()) or ["—"])
        use_llm = col2.checkbox("Use LLM scoring (falls back automatically)", value=True)

        if st.button("Run matching for all candidates") and jobs and candidates:
            job_id = jobs[job_label]
            for cand_label, cand_id in candidates.items():
                requests.post(
                    f"{API_BASE}/api/match",
                    json={"candidate_id": cand_id, "job_id": job_id, "use_llm": use_llm},
                )
            st.success("Matching complete — see shortlist below.")

        st.divider()
        min_score = st.slider("Minimum score", 1, 10, 5)
        if jobs:
            job_id = jobs[job_label]
            shortlist_resp = requests.get(
                f"{API_BASE}/api/jobs/{job_id}/shortlist", params={"min_score": min_score}
            )
            if shortlist_resp.ok:
                entries = shortlist_resp.json()
                if not entries:
                    st.info("No matches yet — run matching above.")
                for entry in entries:
                    cand = entry["candidate"]
                    st.markdown(
                        f"**{cand['name'] or cand['source_filename']}** — "
                        f"Score: **{entry['score']}/10** ({entry['method']})"
                    )
                    st.caption(entry["justification"])
                    st.divider()
