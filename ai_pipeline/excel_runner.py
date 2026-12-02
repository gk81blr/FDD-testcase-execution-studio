"""Excel-driven execution: read test cases from an Excel sheet, pick the matching tests from the repo,
run them with pytest + Playwright, and write the results back into a copy of the Excel.

Selection (the "intelligence"):
  - Each repo test gets a profile: its name and docstring, the page-object methods it calls, and the docstrings
    of the page classes it uses (which hold the navigation path, e.g. "Navigator > Me > Pay > LTA Claim").
  - Each Excel case is compared with every profile: embeddings + cosine with an API key, otherwise word overlap.
  - A test is picked only if its score >= threshold AND it beats the next best test by a margin,
    so a case is never run against a test that merely shares words like "Navigator" or "Sign in".
  - 0.30-0.45 (word overlap) is a partial match: reported as 'extend', never run as if it covered the case.
  - Tests that match no case (e.g. Allocation Assignments, Talent Review for an LTA/payroll sheet) are not run.
"""

import ast
import inspect
import math
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import PatternFill

from . import config, llm
from .build import PAGE_FIXTURES
from .report import _results

THRESHOLD_WORDS, THRESHOLD_EMBED, MARGIN = 0.45, 0.60, 0.08
# Below the threshold but above this: the test covers part of the case (e.g. same screen, no result check).
PARTIAL_WORDS, PARTIAL_EMBED = 0.30, 0.45
PASS_FILL, FAIL_FILL, SKIP_FILL = (PatternFill("solid", fgColor=c) for c in ("C6EFCE", "FFC7CE", "FFEB9C"))

# Words every case and every test share; they say nothing about WHICH flow is meant.
_STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are", "be", "with", "by", "as", "it",
         "at", "from", "this", "that", "page", "open", "opens", "sign", "signs", "signed", "user", "check", "checks",
         "shows", "show", "test", "navigator", "fill", "fills", "filled", "enter", "enters", "entered", "click",
         "values", "value", "field", "fields", "only", "demo", "not", "no", "nothing", "saved", "new", "data",
         "e", "g", "s", "keep", "screen", "before", "browser", "closes", "set", "skip", "ms"}
_WORD = re.compile(r"[a-z0-9]+")


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower().replace("_", " ")) if w not in _STOP and len(w) > 1}


# ── reading the Excel ────────────────────────────────────────────────────────
def read_cases(xlsx: str | Path) -> list[dict]:
    wb = load_workbook(xlsx, read_only=True)
    ws = wb["Test cases"] if "Test cases" in wb.sheetnames else wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    header = [str(h or "").strip().lower() for h in rows[0]]

    def col(*names):
        for n in names:
            if n in header:
                return header.index(n)
        return None

    c_id, c_scn = col("test case number", "test case id", "id"), col("test scenario", "scenario", "title")
    c_steps, c_exp = col("test steps", "steps"), col("expected results", "expected result")
    c_prod, c_req = col("product /feature", "product/feature", "product"), col("requirement in fdd", "requirement")
    c_type = col("type", "case type")
    if c_id is None or c_scn is None:
        raise SystemExit("Excel needs at least the columns 'Test case number' and 'Test scenario'.")
    cases = []
    for r in rows[1:]:
        if not r or not r[c_id]:
            continue
        get = lambda i: str(r[i] or "") if i is not None else ""  # noqa: E731
        cases.append({"id": get(c_id), "scenario": get(c_scn), "steps": get(c_steps), "expected": get(c_exp),
                      "product": get(c_prod), "requirement": get(c_req), "type": get(c_type).strip().lower()})
    return cases


# A test "checks errors" if its own name or docstring says so. A negative or boundary case is never run
# against a test that only covers the happy path: that would report a pass for a check that never ran.
_NEGATIVE_HINTS = re.compile(r"error|invalid|missing|reject|wrong|not allowed|exceed|above the|below the|"
                             r"limit|boundary|negative|mandatory", re.I)


# ── test profiles from the repo ──────────────────────────────────────────────
def test_profiles() -> list[dict]:
    """One profile per test function in tests/ (generated tests only once approved)."""
    page_docs = {f: (inspect.getdoc(cls) or "") for f, cls in PAGE_FIXTURES.items()}
    profiles = []
    for path in sorted(config.TESTS_DIR.rglob("test_*.py")):
        source = path.read_text(encoding="utf-8")
        if path.parent == config.GENERATED_TESTS_DIR and config.GENERATED_STATUS_APPROVED not in source.splitlines()[0]:
            continue
        for node in ast.parse(source).body:
            if not (isinstance(node, ast.FunctionDef) and node.name.startswith("test_")):
                continue
            fixtures = [a.arg for a in node.args.args]
            pages = [f for f in fixtures if f in PAGE_FIXTURES]
            if not pages:  # framework checks (smoke, login, db) are not functional flows
                continue
            calls = sorted({n.func.attr for n in ast.walk(node) if isinstance(n, ast.Call)
                            and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
                            and n.func.value.id in pages})
            text = " ".join([node.name[5:].replace("_", " "), ast.get_docstring(node) or "",
                             " ".join(c.replace("_", " ") for c in calls), " ".join(page_docs[p] for p in pages)])
            own = f"{node.name} {ast.get_docstring(node) or ''}".lower()
            checks_errors = bool(_NEGATIVE_HINTS.search(own))
            profiles.append({"nodeid": f"{path.relative_to(config.ROOT).as_posix()}::{node.name}",
                             "name": node.name, "pages": pages, "text": text,
                             "kind": "negative" if checks_errors else "positive"})
    return profiles


def _cosine(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def select(cases: list[dict], profiles: list[dict], threshold: float | None = None) -> tuple[list[dict], str]:
    """For each case: score every test, pick the best if it clears the threshold and the margin."""
    use_embed = llm.enabled()
    method = "embeddings" if use_embed else "word overlap"
    threshold = threshold if threshold is not None else (THRESHOLD_EMBED if use_embed else THRESHOLD_WORDS)
    case_texts = [f"{c['scenario']} {c['steps']} {c['expected']}" for c in cases]
    if use_embed:
        vecs = llm.embed_cached([p["text"] for p in profiles] + case_texts)
        pv, cv = vecs[: len(profiles)], vecs[len(profiles):]
    for i, case in enumerate(cases):
        scores = []
        for j, p in enumerate(profiles):
            if use_embed:
                s = _cosine(cv[i], pv[j])
            else:
                q, t = _words(case_texts[i]), _words(p["text"])
                s = len(q & t) / math.sqrt(len(q) * len(t)) if q and t else 0.0
            scores.append((round(s, 3), p))
        scores.sort(key=lambda x: x[0], reverse=True)
        best, second = scores[0], scores[1] if len(scores) > 1 else (0.0, None)
        picked = best[0] >= threshold and best[0] - second[0] >= MARGIN
        partial = PARTIAL_EMBED if use_embed else PARTIAL_WORDS
        type_gap = (picked and case.get("type") in ("negative", "boundary") and best[1].get("kind") == "positive")
        if type_gap:
            picked = False
            reason = (f"{case['type']} case: {best[1]['name']} ({best[0]:.2f}) covers the same screen but only the "
                      f"happy path, it does not check this {case['type']} behaviour - not run; needs a "
                      f"{case['type']} test")
        elif picked:
            reason = f"best {best[0]:.2f} >= {threshold:.2f} and {best[0] - second[0]:.2f} ahead of next"
        elif best[0] >= threshold:
            reason = f"too close to next test ({best[0]:.2f} vs {second[0]:.2f}) - not run, review"
        elif best[0] >= partial:
            reason = (f"partial match with {best[1]['name']} ({best[0]:.2f}): covers only part of the case - "
                      f"not run; extend that test or write a new one")
        else:
            reason = f"no matching test (best {best[0]:.2f}) - needs a new test"
        case.update(selected=best[1]["nodeid"] if picked else None, score=best[0], reason=reason,
                    all_scores={p["name"]: s for s, p in scores})
    return cases, method


# ── running and writing back ─────────────────────────────────────────────────
def run(xlsx: str, select_only: bool = False, headed: bool = False, slowmo: int = 0,
        threshold: float | None = None) -> str | None:
    xlsx = Path(xlsx)
    cases = read_cases(xlsx)
    profiles = test_profiles()
    cases, method = select(cases, profiles, threshold)

    print(f"{xlsx.name}: {len(cases)} case(s) · {len(profiles)} functional test(s) in the repo · match by {method}\n")
    for c in cases:
        print(f"  {c['id']}: {c['scenario'][:70]}")
        print(f"     -> {c['selected'] or 'NO TEST PICKED'}  ({c['reason']})")
    picked = sorted({c["selected"] for c in cases if c["selected"]})
    not_picked = [p["name"] for p in profiles if p["nodeid"] not in picked]
    print(f"\nPicked to run: {[n.split('::')[1] for n in picked]}")
    print(f"Not picked:    {not_picked}")
    if select_only or not picked:
        return None

    run_dir = config.REPORTS_DIR / f"{xlsx.stem}_{datetime.now():%Y%m%d_%H%M%S}"
    run_dir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "pytest", *picked, f"--junitxml={run_dir / 'junit.xml'}", "-o", "junit_family=xunit1",
           "-rA", f"--output={run_dir / 'artifacts'}", "--screenshot=only-on-failure", "--tracing=retain-on-failure",
           f"--html={run_dir / 'report.html'}", "--self-contained-html"]
    if headed:
        cmd.append("--headed")
    if slowmo:
        cmd += ["--slowmo", str(slowmo)]
    print("\nRunning:", " ".join(cmd[3:]))
    subprocess.call(cmd, cwd=config.ROOT)
    results = _results(run_dir / "junit.xml")
    return _write_results(xlsx, cases, profiles, results, run_dir, method)


def _write_results(xlsx: Path, cases, profiles, results, run_dir: Path, method: str) -> str:
    wb = load_workbook(xlsx)
    ws = wb["Test cases"] if "Test cases" in wb.sheetnames else wb.worksheets[0]
    first_new = ws.max_column + 1
    for i, h in enumerate(["Selected test", "Match score", "Execution result", "Execution message"]):
        ws.cell(row=1, column=first_new + i, value=h)
    by_id = {c["id"]: c for c in cases}
    for row in range(2, ws.max_row + 1):
        case = by_id.get(str(ws.cell(row=row, column=2).value or ""))
        if not case:
            continue
        r = results.get(case["selected"], {}) if case["selected"] else {}
        if case["selected"]:
            result = r.get("result", "not run")
        elif "happy path" in case["reason"]:
            result = f"not run (needs a {case.get('type') or 'negative'} test)"
        elif case["reason"].startswith("partial"):
            result = "not run (partial match)"
        else:
            result = "not run (no matching test)"
        values = [case["selected"] or "-", case["score"], result, r.get("message", "") or case["reason"]]
        for i, v in enumerate(values):
            cell = ws.cell(row=row, column=first_new + i, value=v)
            if i == 2:
                cell.fill = PASS_FILL if result == "passed" else FAIL_FILL if result == "failed" else SKIP_FILL

    sel = wb.create_sheet("Selection")
    sel.append(["Case", "Picked test", "Reason"] + [p["name"] for p in profiles])
    for c in cases:
        sel.append([c["id"], c["selected"] or "-", c["reason"]] + [c["all_scores"].get(p["name"], 0) for p in profiles])
    sel.append([])
    sel.append([f"Match method: {method}. A test runs only if its score clears the threshold and beats the next test "
                f"by {MARGIN}. Pass/fail comes from the test's own assertions."])

    out = run_dir / f"{xlsx.stem}_results.xlsx"
    wb.save(out)
    print(f"\nResults written: {out}")
    return str(out)
