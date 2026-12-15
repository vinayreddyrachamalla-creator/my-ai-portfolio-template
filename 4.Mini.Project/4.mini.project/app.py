from __future__ import annotations
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

from utils.data_handler import read_uploaded_csv, DataValidationError, dataframe_to_csv_bytes
from utils.duplicate_detector import run_duplicate_detection
from utils.severity_analyzer import classify_severity, sort_by_severity, ORDER
from utils.summary_generator import generate_developer_summary
from utils.report_generator import unique_bug_ids, make_duplicate_report, make_processed_report

ROOT = Path(__file__).parent
PROMPTS = ROOT / "prompts"

st.set_page_config(page_title="BUGWISE | AI Bug Triage", page_icon="🐞", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
.stApp { background: #f5f8fd; }
section[data-testid="stSidebar"] { background: #102b52; }
section[data-testid="stSidebar"] * { color: #f4f7ff !important; }
div[data-testid="stMetric"] { background: white; border: 1px solid #e3eaf5; padding: 16px 18px; border-radius: 14px; box-shadow: 0 4px 14px rgba(22,55,98,.05); }
div.stButton > button { border-radius: 10px; font-weight: 700; }
.hero { padding: 26px 30px; border-radius: 18px; color: white; background: linear-gradient(115deg,#12396d,#2675c8); margin-bottom: 20px; }
.hero h1 { color: white; margin: 0; font-size: 2.1rem; }
.hero p { color: #e5efff; margin: 6px 0 0; }
.small-note { color: #64748b; font-size: .9rem; }
</style>
""", unsafe_allow_html=True)

def read_prompt(name):
    return (PROMPTS / name).read_text(encoding="utf-8")

def initialize_state():
    defaults = {
        "raw_data": None, "clean_data": None, "candidates": None,
        "verified_pairs": None, "groups": None, "processed": None,
        "unique": None, "summaries": None, "source_name": None
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

def clear_results():
    for key in ["candidates", "verified_pairs", "groups", "processed", "unique", "summaries"]:
        st.session_state[key] = None

initialize_state()

with st.sidebar:
    st.markdown("## 🐞 BUGWISE")
    st.caption("AI bug report intelligence")
    page = st.radio("NAVIGATION", [
        "Dashboard", "Upload Bug Reports", "Duplicate Detection",
        "Bug Prioritization", "Analytics", "Download Reports", "About Project"
    ])
    st.divider()
    st.caption("AI provider: Groq API")
    st.caption("Local sample dataset included")

st.markdown('<div class="hero"><h1>BUGWISE</h1><p>Smarter Bug Detection. Faster Development. Better Software.</p></div>', unsafe_allow_html=True)

def load_sample():
    sample = pd.read_csv(ROOT / "data" / "bug_reports.csv")
    from utils.data_handler import validate_bug_data
    clean = validate_bug_data(sample)
    st.session_state.raw_data = sample.copy(deep=True)
    st.session_state.clean_data = clean
    st.session_state.source_name = "Built-in synthetic sample"
    clear_results()

def require_data():
    if st.session_state.clean_data is None:
        st.warning("Upload a valid CSV or load the included sample dataset to continue.")
        return False
    return True

if page == "Dashboard":
    st.subheader("Triage overview")
    if st.session_state.clean_data is None:
        st.info("Welcome to BUGWISE. Start by uploading a bug_reports.csv file with at least 100 records, or load the synthetic sample dataset.")
        c1, c2 = st.columns([1, 2])
        with c1:
            if st.button("Load sample dataset", type="primary", use_container_width=True):
                load_sample()
                st.success("Synthetic sample dataset loaded.")
                st.rerun()
        with c2:
            sample_bytes = (ROOT / "data" / "bug_reports.csv").read_bytes()
            st.download_button("Download sample CSV", sample_bytes, "bug_reports.csv", "text/csv")
    else:
        data = st.session_state.clean_data
        processed = st.session_state.processed
        groups = st.session_state.groups or []
        duplicate_ids = {x for g in groups for x in g["duplicate_bug_ids"]}
        unique_count = len(data) - len(duplicate_ids)
        priorities = (processed["ai_severity"].value_counts() if processed is not None and "ai_severity" in processed else pd.Series(dtype=int))
        metrics = st.columns(4)
        metrics[0].metric("Total reports", f"{len(data):,}")
        metrics[1].metric("Unique bugs", f"{unique_count:,}")
        metrics[2].metric("Duplicate reports", f"{len(duplicate_ids):,}")
        metrics[3].metric("Duplicate groups", f"{len(groups):,}")
        st.caption(f"Dataset: {st.session_state.source_name or 'Uploaded CSV'}")
        if processed is None:
            st.info("Run Duplicate Detection and AI Prioritization from the relevant pages to populate AI insights.")
        else:
            cols = st.columns(4)
            for col, sev in zip(cols, ORDER):
                col.metric(f"{sev} priority", int(priorities.get(sev, 0)))
            left, right = st.columns(2)
            with left:
                counts = processed["ai_severity"].value_counts().reindex(ORDER, fill_value=0).rename_axis("Severity").reset_index(name="Bugs")
                st.plotly_chart(px.pie(counts, names="Severity", values="Bugs", title="AI severity distribution", hole=.45), use_container_width=True)
            with right:
                module_counts = processed.groupby("module").size().reset_index(name="Bugs")
                st.plotly_chart(px.bar(module_counts, x="module", y="Bugs", title="Unique bugs by module"), use_container_width=True)

elif page == "Upload Bug Reports":
    st.subheader("Upload & validate bug reports")
    st.write("Required file: CSV with at least 100 rows and the six required columns.")
    uploaded = st.file_uploader("Choose bug_reports.csv", type=["csv"])
    if uploaded is not None:
        try:
            uploaded.seek(0)
            raw = pd.read_csv(uploaded)
            uploaded.seek(0)
            clean = read_uploaded_csv(uploaded)
            st.session_state.raw_data = raw.copy(deep=True)
            st.session_state.clean_data = clean
            st.session_state.source_name = uploaded.name
            clear_results()
            st.success(f"Validated {len(clean)} records. The original uploaded dataframe is preserved separately.")
        except DataValidationError as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"Unable to process upload: {exc}")
    sample_bytes = (ROOT / "data" / "bug_reports.csv").read_bytes()
    st.download_button("Download synthetic sample CSV", sample_bytes, "bug_reports.csv", "text/csv")
    if st.session_state.clean_data is not None:
        st.metric("Validated records", len(st.session_state.clean_data))
        st.dataframe(st.session_state.clean_data, use_container_width=True, hide_index=True)

elif page == "Duplicate Detection":
    st.subheader("Two-stage duplicate detection")
    if require_data():
        threshold = st.slider("Title similarity threshold", 0.40, 1.00, 0.72, 0.01)
        st.caption("Candidate generation compares titles only within the same module. Only candidates are sent to Groq for verification.")
        if st.button("Run duplicate detection", type="primary"):
            try:
                with st.spinner("Generating candidates and verifying with Groq..."):
                    candidates, verified, groups = run_duplicate_detection(
                        st.session_state.clean_data, threshold,
                        read_prompt("duplicate_detection.txt")
                    )
                st.session_state.candidates = candidates
                st.session_state.verified_pairs = verified
                st.session_state.groups = groups
                st.session_state.processed = None
                st.session_state.unique = None
                st.session_state.summaries = None
                st.success("Duplicate verification completed.")
            except Exception as exc:
                st.error(f"Duplicate detection stopped: {exc}. No failed AI call was silently treated as a non-duplicate. Correct the issue and retry.")
        if st.session_state.verified_pairs is not None:
            candidates = st.session_state.candidates or []
            verified = st.session_state.verified_pairs or []
            groups = st.session_state.groups or []
            a, b, c = st.columns(3)
            a.metric("Candidate pairs", len(candidates))
            b.metric("Confirmed duplicate pairs", sum(bool(x["is_duplicate"]) for x in verified))
            c.metric("Non-duplicate pairs", sum(not x["is_duplicate"] for x in verified))
            if not groups:
                st.info("No duplicate groups were confirmed.")
            for i, group in enumerate(groups, 1):
                with st.expander(f"Group {i} · Primary {group['primary_bug_id']} · {group['module']}"):
                    st.write("**Duplicate bug IDs:**", ", ".join(group["duplicate_bug_ids"]))
                    for bug_id, title in zip(group["bug_ids"], group["titles"]):
                        st.write(f"- `{bug_id}` — {title}")
                    st.write("**AI verification evidence:**", group["reason"])

elif page == "Bug Prioritization":
    st.subheader("Unique bug prioritization")
    if require_data():
        if st.session_state.groups is None:
            st.warning("Run Duplicate Detection first so confirmed duplicate reports can be excluded.")
        else:
            if st.button("Classify severity & generate summaries", type="primary"):
                try:
                    group_ids = {x for g in st.session_state.groups for x in g["duplicate_bug_ids"]}
                    unique = st.session_state.clean_data[
                        ~st.session_state.clean_data["bug_id"].astype(str).isin(group_ids)
                    ].copy()
                    severity_prompt = read_prompt("severity_classification.txt")
                    summary_prompt = read_prompt("developer_summary.txt")
                    severity_rows, summary_rows = [], []
                    progress = st.progress(0)
                    for idx, row in enumerate(unique.to_dict("records"), 1):
                        severity = classify_severity(row, severity_prompt)
                        combined = {**row, **severity}
                        summary = generate_developer_summary(combined, summary_prompt)
                        severity_rows.append({**row, **severity})
                        summary_rows.append({"bug_id": str(row["bug_id"]), **summary})
                        progress.progress(idx / max(len(unique), 1))
                    processed = pd.DataFrame(severity_rows)
                    summaries = pd.DataFrame(summary_rows)
                    processed = processed.merge(summaries, on="bug_id", how="left")
                    st.session_state.unique = unique
                    st.session_state.processed = sort_by_severity(processed)
                    st.session_state.summaries = summaries
                    st.success(f"AI classified {len(processed)} unique bugs and generated developer summaries.")
                except Exception as exc:
                    st.error(f"Prioritization stopped: {exc}. Partial results were not marked as complete; retry after resolving the issue.")
            if st.session_state.processed is not None:
                result = st.session_state.processed.copy()
                modules = ["All"] + sorted(result["module"].dropna().unique().tolist())
                m1, m2, m3 = st.columns(3)
                module_filter = m1.selectbox("Module", modules)
                ai_filter = m2.multiselect("AI severity", ORDER, default=ORDER)
                reporter_filter = m3.multiselect("Reporter severity", ORDER, default=ORDER)
                start, end = st.date_input("Reported date range", value=(result["reported_on"].min().date(), result["reported_on"].max().date()))
                if module_filter != "All":
                    result = result[result["module"] == module_filter]
                result = result[result["ai_severity"].isin(ai_filter) & result["reporter_severity"].isin(reporter_filter)]
                if isinstance(start, tuple):
                    pass
                else:
                    start = end = start
                result = result[result["reported_on"].dt.date.between(start, end)]
                display_cols = ["bug_id", "module", "title", "reported_on", "reporter_severity", "ai_severity", "ai_justification", "description", "expected_behavior", "actual_behavior", "investigation_direction"]
                st.dataframe(result[display_cols], use_container_width=True, hide_index=True)

elif page == "Analytics":
    st.subheader("Dataset analytics")
    if require_data():
        data = st.session_state.clean_data
        left, right = st.columns(2)
        with left:
            sev = data["reporter_severity"].value_counts().reindex(ORDER, fill_value=0).rename_axis("Severity").reset_index(name="Reports")
            st.plotly_chart(px.pie(sev, names="Severity", values="Reports", title="Reporter severity distribution", hole=.4), use_container_width=True)
        with right:
            mods = data.groupby("module").size().reset_index(name="Reports").sort_values("Reports", ascending=False)
            st.plotly_chart(px.bar(mods, x="module", y="Reports", title="Reports by module"), use_container_width=True)
        if st.session_state.groups is not None:
            duplicate_count = sum(len(g["duplicate_bug_ids"]) for g in st.session_state.groups)
            compare = pd.DataFrame({"Type": ["Unique", "Duplicate"], "Count": [len(data)-duplicate_count, duplicate_count]})
            st.plotly_chart(px.bar(compare, x="Type", y="Count", title="Unique versus duplicate reports"), use_container_width=True)
        if st.session_state.processed is not None:
            comp = st.session_state.processed.groupby(["reporter_severity", "ai_severity"]).size().reset_index(name="Count")
            st.plotly_chart(px.density_heatmap(comp, x="reporter_severity", y="ai_severity", z="Count", title="Reporter versus AI severity"), use_container_width=True)

elif page == "Download Reports":
    st.subheader("Export processed reports")
    if require_data():
        data = st.session_state.clean_data
        st.download_button("Download original validated dataset", dataframe_to_csv_bytes(st.session_state.raw_data), "original_bug_reports.csv", "text/csv")
        if st.session_state.groups is None:
            st.info("Run duplicate detection to enable processed exports.")
        else:
            groups = st.session_state.groups
            processed = make_processed_report(data, groups)
            st.download_button("Download duplicate groups CSV", dataframe_to_csv_bytes(make_duplicate_report(groups)), "duplicate_groups.csv", "text/csv")
            st.download_button("Download complete processed report CSV", dataframe_to_csv_bytes(processed), "processed_bug_report.csv", "text/csv")
            dup_ids = {x for g in groups for x in g["duplicate_bug_ids"]}
            unique = data[~data["bug_id"].astype(str).isin(dup_ids)].copy()
            if st.session_state.processed is not None:
                unique = st.session_state.processed
                st.download_button("Download prioritization report CSV", dataframe_to_csv_bytes(unique), "bug_prioritization_report.csv", "text/csv")
            st.download_button("Download cleaned unique bug list CSV", dataframe_to_csv_bytes(unique), "unique_bugs.csv", "text/csv")

elif page == "About Project":
    st.subheader("About BUGWISE")
    st.markdown("""
**BUGWISE – AI Bug Report Deduplicator & Prioritizer** is a Streamlit application for QA teams.

- **Candidate detection:** Pandas + Python `difflib`, constrained to the same module.
- **Verification:** Groq API reviews only candidate pairs and returns JSON with evidence.
- **Prioritization:** Groq assigns Critical, High, Medium or Low severity with a justification.
- **Developer handoff:** concise summaries use only information supplied in the report.
- **Data handling:** Pandas validates and computes every count, filter and chart; AI does not calculate statistics.

The included dataset is entirely synthetic. Do not upload personal, confidential, proprietary or production-sensitive data.
""")
    st.caption("Assignment reference: T.I.M.E. Generative AI Mini-Project 42 (AI-42).")
