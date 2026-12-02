"""payroll_run - AI Test Studio (Streamlit)

  1. Generate:  upload an FDD -> AI writes test cases (skill + knowledge base) -> review table + Excel
  2. Execute:   pick a test-case Excel -> see which repo tests match -> run them -> results
  3. Reports:   past runs: results Excel, HTML report, selection

Run:  .venv/Scripts/python.exe -m streamlit run studio/app.py
"""

import contextlib
import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
import streamlit.components.v1 as components  # noqa: E402

from ai_pipeline import cases as case_gen  # noqa: E402
from ai_pipeline import config, excel, excel_runner, knowledge, llm, store  # noqa: E402

st.set_page_config(page_title="AI Test Studio", page_icon="🧪", layout="wide")
# Compact layout: smaller type and tighter spacing so each tab fits on one screen.
st.markdown("""<style>
html { font-size: 13.5px; }
.block-container { padding-top: 4.2rem; padding-bottom: 0.8rem; }
[data-testid="stHeader"] { height: 2.4rem; background: transparent; }
h1 { font-size: 1.7rem !important; padding: 0 0 0.2rem 0 !important; }
h2, h3 { font-size: 1.15rem !important; padding: 0.2rem 0 0.3rem 0 !important; }
[data-testid="stMetricValue"] { font-size: 1.5rem; }
[data-testid="stMetricLabel"] p { font-size: 0.85rem; }
[data-testid="stVerticalBlock"] { gap: 0.55rem; }
[data-testid="stFileUploaderDropzone"] { padding: 0.5rem 0.8rem; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 0.3rem; }
[data-testid="stSidebarHeader"] { padding-bottom: 0; }
.stTabs [data-baseweb="tab"] { padding-top: 0.3rem; padding-bottom: 0.3rem; }
</style>""", unsafe_allow_html=True)
st.title("AI Test Studio · Payroll_Run")
st.caption("FDD → AI test cases (skill + knowledge base) → pick matching tests → Playwright execution → results")

EXCEL_DIR = ROOT / "generated" / "excel"


def run_captured(fn, *args, **kwargs):
    """Run a pipeline function and capture what it prints."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = fn(*args, **kwargs)
    return result, buf.getvalue()


def cases_table(req_id: str) -> pd.DataFrame:
    doc = store.load_cases(req_id)
    return pd.DataFrame([{
        "Test case": c["id"], "Scenario": c["title"], "Type": c["type"], "Priority": c["priority"],
        "Requirement": c.get("requirement_ref") or ", ".join(c["covers"]),
        "Steps": "\n".join(f"{i}. {s['action']}" for i, s in enumerate(c["steps"], 1)),
        "Expected": c["expected_result"], "Review": c.get("review", "draft"),
    } for c in doc["cases"]])


def save_upload(folder: Path, name: str, data: bytes) -> Path:
    """Save an uploaded file. Same content already there -> reuse it. File locked (e.g. open in Word) ->
    save as name_<time>.ext instead of failing."""
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / Path(name).name
    if dest.exists():
        try:
            if dest.read_bytes() == data:
                return dest
        except PermissionError:
            pass
    try:
        dest.write_bytes(data)
        return dest
    except PermissionError:
        alt = dest.with_name(f"{dest.stem}_{pd.Timestamp.now():%Y%m%d_%H%M%S}{dest.suffix}")
        alt.write_bytes(data)
        st.warning(f"{dest.name} is open in another program (e.g. Word); saved the upload as {alt.name}.")
        return alt


def download(path: Path, label: str, key: str):
    st.download_button(label, path.read_bytes(), file_name=path.name, key=key,
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


with st.sidebar:
    st.subheader("Status")
    st.write("AI (OpenAI):", "✅ on" if llm.enabled() else "⚠️ no OPENAI_API_KEY in .env")
    st.write("App under test:", config.os.getenv("APP_URL") or "⚠️ APP_URL not set")
    try:
        st.write("Knowledge base:", knowledge.summary(knowledge.build()))
    except Exception as e:  # noqa: BLE001
        st.write("Knowledge base: not built", e)
    st.write("Team rules:", ", ".join(p.name for p in case_gen.team_rule_files()) or "none")

tab_gen, tab_run, tab_rep, tab_eval = st.tabs(["1 · Generate test cases", "2 · Execute", "3 · Reports", "4 · Evals"])

# ── 1. Generate ──────────────────────────────────────────────────────────────
with tab_gen:
    left, right = st.columns([1, 2])
    with left:
        st.subheader("Upload FDD")
        fdd = st.file_uploader("Functional Design Document", type=["docx", "md", "txt"])
        req_id = st.text_input("Requirement id (used in case ids)",
                               value=case_gen.requirement_id_from(Path(fdd.name)) if fdd else "")
        extra = st.text_area("Extra instructions (optional)", placeholder="e.g. focus on negative cases for section 5.2",
                             height=68)
        use_kb = st.checkbox("Use knowledge base context", value=True)
        regenerate = st.checkbox("Regenerate even if this FDD was generated before", value=False)
        if st.button("Generate test cases", type="primary", disabled=not (fdd and req_id)):
            dest = save_upload(config.REQUIREMENTS_DIR, fdd.name, fdd.getvalue())
            cached = None if regenerate else case_gen.find_cases_for(fdd.getvalue())
            if cached:
                st.session_state["case_set"] = cached
                st.success(f"This FDD was already generated as {cached} - showing those cases (no AI call). "
                           "Tick 'Regenerate' to write them again.")
            elif not llm.enabled():
                st.error("No OPENAI_API_KEY in .env. Add it, or generate in Claude Code with the "
                         "test-case-generation skill, then pick the case set on the right.")
            else:
                with st.spinner("AI is reading the FDD and writing cases..."):
                    try:
                        _, log = run_captured(case_gen.generate, str(dest), None, extra, req_id, use_kb)
                        st.session_state["case_set"] = req_id.upper()
                        st.success(f"Saved {dest.name} and generated cases for {req_id.upper()}")
                        with st.expander("Generation log"):
                            st.code(log)
                    except Exception as e:  # noqa: BLE001
                        st.error(f"Generation failed: {e}")

    with right:
        st.subheader("Test cases")
        sets = sorted(p.stem for p in config.CASES_DIR.glob("*.json"))
        if not sets:
            st.info("No case sets yet.")
        else:
            default = sets.index(st.session_state["case_set"]) if st.session_state.get("case_set") in sets else 0
            chosen = st.selectbox("Case set", sets, index=default)
            doc = store.load_cases(chosen)
            c1, c2, c3 = st.columns(3)
            c1.metric("Cases", len(doc["cases"]))
            c2.metric("Requirements", len(doc["acceptance_criteria"]))
            c3.metric("Not covered", len(doc.get("uncovered_criteria") or []))
            st.caption(f"Source: {doc.get('source')} · model: {doc.get('model')}")
            st.dataframe(cases_table(chosen), width="stretch", hide_index=True)
            with st.expander("Traceability (requirement → cases)"):
                st.dataframe(pd.DataFrame([{
                    "Requirement": ac["id"], "Text": ac["text"],
                    "Cases": ", ".join(c["id"] for c in doc["cases"] if ac["id"] in c["covers"]) or "— gap —"}
                    for ac in doc["acceptance_criteria"]]), width="stretch", hide_index=True)
            xlsx = EXCEL_DIR / f"{chosen}_testcases.xlsx"
            if st.button("Re-export Excel"):
                run_captured(excel.export, chosen)
            if xlsx.exists():
                download(xlsx, "⬇ Download test case Excel", f"dl-{chosen}")

# ── 2. Execute ───────────────────────────────────────────────────────────────
with tab_run:
    st.subheader("Execute from a test case Excel")
    src = st.radio("Excel", ["Pick a generated Excel", "Upload an Excel"], horizontal=True)
    xlsx_path = None
    if src == "Upload an Excel":
        up = st.file_uploader("Test case Excel", type=["xlsx"], key="xlsx-up")
        if up:
            xlsx_path = save_upload(EXCEL_DIR, up.name, up.getvalue())
    else:
        files = sorted(EXCEL_DIR.glob("*_testcases.xlsx"))
        if files:
            xlsx_path = EXCEL_DIR / st.selectbox("Excel", [f.name for f in files])

    if xlsx_path:
        excel_cases = excel_runner.read_cases(xlsx_path)
        profiles = excel_runner.test_profiles()
        selected, method = excel_runner.select(excel_cases, profiles)
        st.caption(f"{len(selected)} case(s) · {len(profiles)} functional tests in the repo · match by {method}")
        st.dataframe(pd.DataFrame([{
            "Test case": c["id"], "Scenario": c["scenario"],
            "Picked test": (c["selected"] or "—").split("::")[-1], "Score": c["score"], "Why": c["reason"]}
            for c in selected]), width="stretch", hide_index=True)
        picked = sorted({c["selected"].split("::")[-1] for c in selected if c["selected"]})
        not_picked = [p["name"] for p in profiles if p["name"] not in picked]
        a, b = st.columns(2)
        a.success("Will run: " + (", ".join(picked) or "nothing"))
        b.info("Not picked: " + (", ".join(not_picked) or "—"))

        h1, h2 = st.columns(2)
        headed = h1.checkbox("Show the browser (headed)", value=True)
        slowmo = h2.slider("Slow motion (ms per action)", 0, 2000, 1000, step=250)
        if st.button("▶ Run picked tests", type="primary", disabled=not picked):
            cmd = [sys.executable, "-m", "ai_pipeline", "run-excel", str(xlsx_path), "--slowmo", str(slowmo)]
            if headed:
                cmd.append("--headed")
            out = st.empty()
            lines = []
            with st.spinner("Running tests in Playwright..."):
                proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                        encoding="utf-8", errors="replace", env={**config.os.environ,
                                                                                  "PYTHONIOENCODING": "utf-8"})
                for line in proc.stdout:
                    lines.append(line.rstrip())
                    out.code("\n".join(lines[-40:]))
                proc.wait()
            st.session_state["last_run_excel"] = xlsx_path.stem
            st.success("Run finished - see the Reports tab.")

# ── 3. Reports ───────────────────────────────────────────────────────────────
with tab_rep:
    runs = sorted((d for d in config.REPORTS_DIR.glob("*_testcases_*") if d.is_dir()), reverse=True)
    if not runs:
        st.info("No runs yet. Execute from tab 2.")
    else:
        run_dir = config.REPORTS_DIR / st.selectbox("Run", [d.name for d in runs])
        results = next(run_dir.glob("*_results.xlsx"), None)
        if results:
            df = pd.read_excel(results, sheet_name="Test cases")
            res = df.get("Execution result", pd.Series(dtype=str)).fillna("")
            m1, m2, m3 = st.columns(3)
            m1.metric("Passed", int((res == "passed").sum()))
            m2.metric("Failed", int((res == "failed").sum()))
            m3.metric("Not run / skipped", int((~res.isin(["passed", "failed"])).sum()))
            cols = [c for c in ["Test case number", "Test scenario", "Selected test", "Match score",
                                "Execution result", "Execution message"] if c in df.columns]
            st.dataframe(df[cols].style.map(
                lambda v: "background-color:#C6EFCE" if v == "passed" else
                "background-color:#FFC7CE" if v == "failed" else "", subset=["Execution result"]),
                width="stretch", hide_index=True)
            with st.expander("Selection: every case against every repo test"):
                st.dataframe(pd.read_excel(results, sheet_name="Selection"), width="stretch", hide_index=True)
            download(results, "⬇ Download results Excel", f"res-{run_dir.name}")
        html = run_dir / "report.html"
        if html.exists():
            with st.expander("HTML test report (pytest-html)", expanded=not results):
                components.html(html.read_text(encoding="utf-8"), height=700, scrolling=True)
            st.download_button("⬇ Download HTML report", html.read_bytes(), file_name=f"{run_dir.name}.html",
                               mime="text/html")
        shots = list((run_dir / "artifacts").rglob("*.png")) if (run_dir / "artifacts").exists() else []
        if shots:
            st.subheader("Failure screenshots")
            for s in shots:
                st.image(str(s), caption=s.parent.name)

# ── 4. Evals ─────────────────────────────────────────────────────────────────
with tab_eval:
    st.subheader("Quality gate for AI test case generation")
    st.caption("Golden FDDs (evals/golden.json) are generated N times and scored: requirement coverage, key facts, "
               "case types, no leaks of out-of-scope or knowledge-base-only rules, plus an optional AI judge "
               "(median of 3 votes). High-risk cases must pass every run.")
    e1, e2, e3, e4 = st.columns(4)
    repeats = e1.number_input("Runs per golden FDD", 1, 5, 2)
    profile = e2.radio("Thresholds", ["demo", "strict"], horizontal=True,
                       help="strict = the real quality gate; demo = looser, labelled as demo everywhere")
    use_judge = e3.checkbox("Add AI judge (gpt-4o, 3 votes)", value=False)
    e4.caption("Cost: about $0.002 per generation, about $0.03 per judged run.")
    if st.button("▶ Run evals", disabled=not llm.enabled()):
        cmd = [sys.executable, "-m", "evals.run", "--repeats", str(repeats), "--profile", profile] + (
            ["--judge"] if use_judge else [])
        out, lines = st.empty(), []
        with st.spinner("Generating and scoring..."):
            proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                    encoding="utf-8", errors="replace",
                                    env={**config.os.environ, "PYTHONIOENCODING": "utf-8"})
            for line in proc.stdout:
                lines.append(line.rstrip())
                out.code("\n".join(lines[-30:]))
            proc.wait()

    eval_runs = sorted((d for d in (config.REPORTS_DIR / "evals").glob("*") if (d / "results.json").exists()),
                       reverse=True) if (config.REPORTS_DIR / "evals").exists() else []
    if not eval_runs:
        st.info("No eval runs yet.")
    else:
        chosen_eval = config.REPORTS_DIR / "evals" / st.selectbox("Eval run", [d.name for d in eval_runs])
        data = json.loads((chosen_eval / "results.json").read_text(encoding="utf-8"))
        s = data["summary"]
        g1, g2, g3, g4 = st.columns(4)
        g1.metric("Gate", f"{s['gate']} ({s.get('profile', 'strict')})")
        g2.metric("Pass rate", f"{s['pass_rate']:.0%}")
        g3.metric("High-risk failures", len(s["high_risk_failures"]))
        g4.metric("Drift alerts", len(s["drift_alerts"]))
        st.caption(f"Model {s['model']} · judge {s['judge'] or 'off'} · {s['repeats']} run(s) per case · {s['version']} · "
                   f"{s.get('profile', 'strict').upper()} thresholds"
                   + (" (looser than the strict gate)" if s.get("profile") == "demo" else ""))
        st.dataframe(pd.DataFrame([{"Golden FDD": r["name"], "Risk": r["risk"], "Runs passed": r["runs_passed"],
                                    "Result": "PASS" if r["passed"] else "FAIL", **r["averages"]}
                                   for r in data["results"]]).style.map(
            lambda v: "background-color:#C6EFCE" if v == "PASS" else "background-color:#FFC7CE" if v == "FAIL" else "",
            subset=["Result"]), width="stretch", hide_index=True)
        for r in data["results"]:
            with st.expander(f"{r['name']} - {r['description']}"):
                for i, run in enumerate(r["runs"], 1):
                    d = run["details"]
                    st.markdown(f"**Run {i}: {'PASS' if run['passed'] else 'FAIL ' + ', '.join(run['failed_metrics'])}**")
                    for k in ("missing_requirements", "missing_facts", "leaked_terms", "uncovered_criteria", "error"):
                        if d.get(k):
                            st.write(f"{k.replace('_', ' ')}: {d[k]}")
                    for reason in d.get("judge_reasons", []):
                        st.caption(f"Judge: {reason}")
        if s["drift_alerts"]:
            st.warning("Drift: " + "; ".join(s["drift_alerts"]))
