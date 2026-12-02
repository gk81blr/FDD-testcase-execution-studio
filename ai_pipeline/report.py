"""Step 5 - Verify and report: read the pytest results and build a traceability matrix.

Pass/fail comes only from the test assertions (UI expect_* and DB asserts), never from the AI.
"""

import xml.etree.ElementTree as ET
from collections import Counter

from . import config, store


def _results(junit_path) -> dict[str, dict]:
    """nodeid (file::function) -> {result, message}. Browser parameters like [chromium] are dropped."""
    out = {}
    for tc in ET.parse(junit_path).getroot().iter("testcase"):
        file = (tc.get("file") or tc.get("classname", "").replace(".", "/") + ".py").replace("\\", "/")
        name = tc.get("name", "").split("[")[0]
        result, message = "passed", ""
        for tag in ("failure", "error", "skipped"):
            el = tc.find(tag)
            if el is not None:
                result = "skipped" if tag == "skipped" else "failed"
                message = (el.get("message") or el.text or "").strip().splitlines()[0][:200] if (el.get("message") or el.text) else ""
                break
        out[f"{file}::{name}"] = {"result": result, "message": message}
    return out


def run(req_id: str) -> str:
    doc, plan = store.load_cases(req_id), store.load_plan(req_id)
    last = plan.get("last_run")
    if not last:
        raise SystemExit(f"No run yet for {req_id}. Run: python -m ai_pipeline run {req_id}")
    run_dir = config.ROOT / last["dir"]
    results = _results(run_dir / "junit.xml")

    rows, counts = [], Counter()
    for case in doc["cases"]:
        entry = plan["cases"].get(case["id"], {})
        if case.get("review") != "approved":
            outcome = f"not run (case {case.get('review')})"
        elif not entry.get("test"):
            outcome = f"not run (test {entry.get('build_status', 'missing')})"
        else:
            r = results.get(entry["test"], {"result": "not run", "message": ""})
            outcome = r["result"] + (f": {r['message']}" if r["message"] else "")
        counts[outcome.split(":")[0].split(" (")[0]] += 1
        rows.append(f"| {', '.join(case['covers'])} | {case['id']} | {case['type']} | {case['title']} | "
                    f"{entry.get('decision', '-')} | `{entry.get('test') or '-'}` | `{entry.get('data', '-')}` | {outcome} |")

    uncovered = doc.get("uncovered_criteria") or []
    lines = [
        f"# Test report - {req_id}",
        "",
        f"Run: `{last['dir']}` at {last['at']}  ·  requirement: `{doc['source']}`",
        "",
        "**Summary:** " + "  ·  ".join(f"{k}: {v}" for k, v in sorted(counts.items())),
        "",
        "Pass/fail comes from the test assertions (UI and database), not from the AI.",
        "",
        "## Acceptance criteria",
        *[f"- **{ac['id']}**: {ac['text']}" for ac in doc["acceptance_criteria"]],
        "",
        f"**Not covered by any case:** {', '.join(uncovered)}" if uncovered else "All criteria are covered by at least one case.",
        "",
        "## Traceability",
        "",
        "| Criteria | Case | Type | Title | Search | Test | Data | Result |",
        "|---|---|---|---|---|---|---|---|",
        *rows,
    ]
    path = run_dir / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nReport: {path}")
    return str(path)
