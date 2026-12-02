"""Evaluation of AI test case generation (quality gate).

For each golden FDD: generate cases N times (the model is not deterministic), score every run, and decide
pass/fail per case and for the whole gate. Results go to reports/evals/<time>/ and evals/history.jsonl.

Deterministic metrics (free, exact):
  schema            generation produced valid cases (Pydantic) without errors
  coverage          share of FDD requirement ids (BR-01, UAT-03...) that some case addresses
  key_facts         share of must-mention facts present (e.g. "80,000", "ERR_TAX_004")
  type_mix          required case types present (positive / negative / boundary)
  no_leak           none of the forbidden terms appear (out-of-scope or knowledge-base-only facts)
  min_cases         at least the expected number of cases
  criteria_covered  every acceptance criterion the AI listed has a case

AI judge (optional, --judge): a stronger model scores faithfulness, completeness and automatability 0-1,
3 votes, median, so one odd vote does not decide.

Run:  python -m evals.run [--repeats 2] [--judge] [--case standard_deduction_80k]
"""

import argparse
import contextlib
import io
import json
import os
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ai_pipeline import cases as case_gen  # noqa: E402
from ai_pipeline import config, llm, store  # noqa: E402
from ai_pipeline.documents import read_document  # noqa: E402

GOLDEN = Path(__file__).resolve().parent / "golden.json"
HISTORY = Path(__file__).resolve().parent / "history.jsonl"
OUT_DIR = config.REPORTS_DIR / "evals"

# Threshold profiles. "strict" is the real quality gate. "demo" is looser and is always labelled as such
# in the console, the report and Streamlit, so a demo PASS is never mistaken for a strict PASS.
PROFILES = {
    "strict": {
        "thresholds": {"schema": 1.0, "coverage": 0.9, "key_facts": 0.8, "type_mix": 1.0, "no_leak": 1.0,
                       "min_cases": 1.0, "criteria_covered": 1.0,
                       "judge_faithfulness": 0.7, "judge_completeness": 0.6, "judge_automatable": 0.6},
        "gate_pass_rate": 0.8,            # share of golden cases that must pass
        "high_risk_rule": "all runs",     # high-risk cases must pass every run
    },
    "demo": {
        "thresholds": {"schema": 1.0, "coverage": 0.5, "key_facts": 0.6, "type_mix": 1.0, "no_leak": 1.0,
                       "min_cases": 1.0, "criteria_covered": 0.0,
                       "judge_faithfulness": 0.6, "judge_completeness": 0.5, "judge_automatable": 0.5},
        "gate_pass_rate": 0.66,
        "high_risk_rule": "half the runs",
    },
}
PROFILE = "strict"
THRESHOLDS = PROFILES[PROFILE]["thresholds"]
GATE_PASS_RATE = PROFILES[PROFILE]["gate_pass_rate"]


def use_profile(name: str) -> None:
    global PROFILE, THRESHOLDS, GATE_PASS_RATE
    PROFILE, THRESHOLDS, GATE_PASS_RATE = name, PROFILES[name]["thresholds"], PROFILES[name]["gate_pass_rate"]
DRIFT_ALERT = 0.10            # alert if a metric's average drops by more than this vs. the previous run
JUDGE_VOTES = max(1, int(os.getenv("EVAL_JUDGE_VOTES", "3")))
JUDGE_MODEL = os.getenv("EVAL_JUDGE_MODEL", "gpt-4o")


class JudgeScore(BaseModel):
    faithfulness: float = Field(ge=0, le=1, description="Every case is traceable to the FDD; nothing invented")
    completeness: float = Field(ge=0, le=1, description="All rules, validations and test-matrix rows are covered")
    automatable: float = Field(ge=0, le=1, description="Steps are clear, concrete and could be automated")
    reason: str


JUDGE_PROMPT = """You are a strict QA lead reviewing AI-written test cases against the FDD they came from.
Score each 0.0-1.0:
- faithfulness: every case and expected result is supported by the FDD; 0 if cases test rules not in the FDD.
- completeness: every business rule, validation, edge case and test-matrix row of the FDD has a case.
- automatable: steps are concrete business actions with clear expected results.
Return JSON: {"faithfulness": x, "completeness": x, "automatable": x, "reason": "<one or two sentences>"}"""


def _alts(term: str) -> list[str]:
    return [a.strip().lower() for a in term.split("|") if a.strip()]


def _found(term: str, text: str) -> bool:
    return any(a in text for a in _alts(term))


def score_run(golden: dict, doc: dict) -> dict:
    cases = doc["cases"]
    # A case counts as covering a requirement if its own text names it OR it covers a criterion that names it
    # (traceability: case -> AC -> BR-xx).
    ac_text = {a["id"]: a["text"] for a in doc["acceptance_criteria"]}
    case_text = json.dumps([{**{k: c.get(k) for k in ("title", "requirement_ref", "steps", "expected_result",
                                                      "data_fields", "preconditions")},
                             "criteria": [ac_text.get(a, "") for a in c.get("covers", [])]} for c in cases]).lower()
    types = {c["type"] for c in cases}
    s = {
        "schema": 1.0,
        "coverage": sum(_found(r, case_text) for r in golden["must_cover"]) / max(1, len(golden["must_cover"])),
        "key_facts": sum(_found(f, case_text) for f in golden["key_facts"]) / max(1, len(golden["key_facts"])),
        "type_mix": float(all(t in types for t in golden.get("must_have_types", []))),
        "no_leak": float(not any(_found(f, case_text) for f in golden.get("forbidden", []))),
        "min_cases": float(len(cases) >= golden.get("min_cases", 1)),
        "criteria_covered": float(not doc.get("uncovered_criteria")),
    }
    details = {
        "cases": len(cases), "types": sorted(types),
        "missing_requirements": [r for r in golden["must_cover"] if not _found(r, case_text)],
        "missing_facts": [f for f in golden["key_facts"] if not _found(f, case_text)],
        "leaked_terms": [f for f in golden.get("forbidden", []) if _found(f, case_text)],
        "uncovered_criteria": doc.get("uncovered_criteria", []),
    }
    return {"scores": s, "details": details}


def judge(fdd_text: str, doc: dict) -> dict:
    """Ask a stronger model to grade the cases; JUDGE_VOTES votes, median per score."""
    from openai import OpenAI

    client = OpenAI(api_key=config.OPENAI_API_KEY, timeout=config.LLM_TIMEOUT, max_retries=2)
    payload = json.dumps({"acceptance_criteria": doc["acceptance_criteria"],
                          "cases": [{k: c.get(k) for k in ("title", "type", "requirement_ref", "steps", "expected_result")}
                                    for c in doc["cases"]]}, indent=1)
    # The judge sees the team rules too, so default master data from RULES.docx is not marked as invented.
    team_rules = "\n".join(read_document(p) for p in case_gen.team_rule_files()) or "none"
    votes = []
    for _ in range(JUDGE_VOTES):
        resp = client.chat.completions.create(
            model=JUDGE_MODEL, temperature=0.3, response_format={"type": "json_object"},
            messages=[{"role": "system", "content": JUDGE_PROMPT},
                      {"role": "user", "content": f"=== TEAM RULES (default data; allowed even if not in the FDD) ===\n"
                                                  f"{team_rules}\n\n=== FDD ===\n{fdd_text}\n\n=== TEST CASES ===\n{payload}"}])
        votes.append(JudgeScore.model_validate_json(resp.choices[0].message.content))
    med = lambda f: round(statistics.median(getattr(v, f) for v in votes), 3)  # noqa: E731
    return {"judge_faithfulness": med("faithfulness"), "judge_completeness": med("completeness"),
            "judge_automatable": med("automatable"),
            "judge_reasons": [f"{v.faithfulness:.2f}/{v.completeness:.2f}/{v.automatable:.2f}: {v.reason}" for v in votes]}


def generate_once(golden: dict, run_no: int) -> tuple[dict | None, str]:
    """Generate cases into a temporary EVAL-* set, read it back, then delete the temporary files."""
    req_id = f"EVAL-{golden['name'].upper().replace('_', '-')}-R{run_no}"
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            case_gen.generate(str(ROOT / golden["fdd"]), req_id=req_id)
        return store.load_cases(req_id), ""
    except Exception as e:  # noqa: BLE001 - a failed generation is a scored result, not a crash
        return None, f"{type(e).__name__}: {e}"
    finally:
        for p in (store.cases_path(req_id), config.ROOT / "generated" / "excel" / f"{req_id}_testcases.xlsx"):
            p.unlink(missing_ok=True)


def evaluate(names: list[str] | None, repeats: int, use_judge: bool) -> dict:
    golden_doc = json.loads(GOLDEN.read_text(encoding="utf-8"))
    goldens = [g for g in golden_doc["cases"] if not names or g["name"] in names]
    if not llm.enabled():
        raise SystemExit("Evals call the AI: set OPENAI_API_KEY in .env.")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"Eval {stamp}: {len(goldens)} case(s) x {repeats} run(s) - model {config.LLM_MODEL}"
          + (f" - judge {JUDGE_MODEL} x{JUDGE_VOTES} (median)" if use_judge else "") + f" - {golden_doc['version']} - {PROFILE.upper()} thresholds")

    results = []
    for g in goldens:
        print(f"> {g['name']} [{g['risk']} risk] - {g['description']}")
        fdd_text = read_document(ROOT / g["fdd"]) if use_judge else ""
        runs = []
        for n in range(1, repeats + 1):
            doc, error = generate_once(g, n)
            if doc is None:
                run = {"scores": {k: 0.0 for k in THRESHOLDS if not k.startswith("judge")}, "details": {"error": error}}
            else:
                run = score_run(g, doc)
                if use_judge:
                    j = judge(fdd_text, doc)
                    run["scores"].update({k: v for k, v in j.items() if k.startswith("judge_") and k != "judge_reasons"})
                    run["details"]["judge_reasons"] = j["judge_reasons"]
            run["failed_metrics"] = [m for m, v in run["scores"].items() if v < THRESHOLDS[m]]
            run["passed"] = not run["failed_metrics"]
            runs.append(run)
            print(f"   run {n}/{repeats}: " + " ".join(f"{m}={v:.2f}" for m, v in run["scores"].items())
                  + ("  PASS" if run["passed"] else f"  FAIL {run['failed_metrics']}"))
        passes = sum(r["passed"] for r in runs)
        # High risk: every run must pass. Medium/low: majority of runs.
        if g["risk"] == "high":
            case_pass = passes == len(runs) if PROFILES[PROFILE]["high_risk_rule"] == "all runs" else passes * 2 >= len(runs)
        else:
            case_pass = passes > len(runs) / 2
        averages = {m: round(statistics.mean(r["scores"].get(m, 0) for r in runs), 3) for m in runs[0]["scores"]}
        results.append({"name": g["name"], "risk": g["risk"], "description": g["description"], "passed": case_pass,
                        "runs_passed": f"{passes}/{len(runs)}", "averages": averages, "runs": runs})

    pass_rate = sum(r["passed"] for r in results) / len(results)
    high_failures = [r["name"] for r in results if r["risk"] == "high" and not r["passed"]]
    gate = pass_rate >= GATE_PASS_RATE and not high_failures
    drift = _drift(results)
    summary = {"run": stamp, "version": golden_doc["version"], "model": config.LLM_MODEL,
               "judge": f"{JUDGE_MODEL} x{JUDGE_VOTES}" if use_judge else None, "repeats": repeats,
               "profile": PROFILE,
               "pass_rate": round(pass_rate, 3), "gate": "PASS" if gate else "FAIL",
               "high_risk_failures": high_failures, "drift_alerts": drift,
               "averages": {r["name"]: r["averages"] for r in results}}
    _write(stamp, summary, results)
    print(f"GATE: {summary['gate']} [{PROFILE} thresholds] - pass rate {pass_rate:.0%} - high-risk failures {high_failures} - "
          f"drift alerts {len(drift)}")
    return summary


def _drift(results: list[dict]) -> list[str]:
    """Compare each metric's average with the previous run of the same case."""
    if not HISTORY.exists():
        return []
    lines = [json.loads(line) for line in HISTORY.read_text(encoding="utf-8").splitlines() if line.strip()]
    alerts = []
    for r in results:
        prev = next((h["averages"][r["name"]] for h in reversed(lines) if r["name"] in h.get("averages", {})), None)
        if not prev:
            continue
        for m, v in r["averages"].items():
            if m in prev and prev[m] - v > DRIFT_ALERT:
                alerts.append(f"{r['name']}.{m}: {prev[m]:.2f} -> {v:.2f}")
    return alerts


def _write(stamp: str, summary: dict, results: list[dict]) -> None:
    out = OUT_DIR / stamp
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"summary": summary, "results": results}, indent=2), encoding="utf-8")
    with HISTORY.open("a", encoding="utf-8") as f:
        f.write(json.dumps(summary) + "\n")
    metrics = list(THRESHOLDS)
    lines = [f"# Test case generation eval - {stamp}", "",
             f"**Gate: {summary['gate']}** ({summary['profile'].upper()} thresholds"
             + (", looser than the strict gate" if summary["profile"] != "strict" else "")
             + f") - pass rate {summary['pass_rate']:.0%} (needs {GATE_PASS_RATE:.0%}, high-risk: "
             f"{PROFILES[summary['profile']]['high_risk_rule']} must pass) - model `{summary['model']}`"
             + (f" - judge `{summary['judge']}` (median)" if summary["judge"] else "")
             + f" - {summary['repeats']} run(s) per case - {summary['version']}", ""]
    if summary["drift_alerts"]:
        lines += ["**Drift alerts:** " + "; ".join(summary["drift_alerts"]), ""]
    lines += ["| Case | Risk | Runs passed | Result | " + " | ".join(m for m in metrics if m in results[0]["averages"]) + " |",
              "|---|---|---|---|" + "---|" * sum(m in results[0]["averages"] for m in metrics)]
    for r in results:
        lines.append(f"| {r['name']} | {r['risk']} | {r['runs_passed']} | {'PASS' if r['passed'] else 'FAIL'} | "
                     + " | ".join(f"{r['averages'][m]:.2f}" for m in metrics if m in r["averages"]) + " |")
    lines += ["", f"Thresholds: " + ", ".join(f"{m} >= {v}" for m, v in THRESHOLDS.items()), "", "## Details", ""]
    for r in results:
        lines.append(f"### {r['name']} - {r['description']}")
        for i, run in enumerate(r["runs"], 1):
            d = run["details"]
            lines.append(f"- run {i}: {'PASS' if run['passed'] else 'FAIL ' + str(run['failed_metrics'])}; "
                         + "; ".join(f"{k}: {v}" for k, v in d.items() if v and k != "judge_reasons"))
            for reason in d.get("judge_reasons", []):
                lines.append(f"  - judge: {reason}")
        lines.append("")
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Report: {out / 'report.md'}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="python -m evals.run", description="Evaluate AI test case generation")
    p.add_argument("--repeats", type=int, default=2, help="generations per golden case (default 2)")
    p.add_argument("--judge", action="store_true", help=f"add the AI judge ({JUDGE_MODEL}, {JUDGE_VOTES} votes)")
    p.add_argument("--case", action="append", help="run only this golden case (repeatable)")
    p.add_argument("--profile", choices=list(PROFILES), default="strict",
                   help="threshold profile: strict (real gate, default) or demo (looser, labelled)")
    a = p.parse_args()
    use_profile(a.profile)
    summary = evaluate(a.case, a.repeats, a.judge)
    sys.exit(0 if summary["gate"] == "PASS" else 1)


if __name__ == "__main__":
    main()
