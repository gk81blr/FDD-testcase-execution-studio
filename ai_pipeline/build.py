"""Step 4a - AI writes a pytest test for each case with no reusable test.

The AI may only use the page-object methods and fixtures listed in the catalogue.
Every generated file is checked (guardrails) and saved as STATUS: needs_review;
pytest skips it until a person approves it.
"""

import ast
import inspect
import re

from pages.login_page import LoginPage
from pages.lta_claim_page import LtaClaimPage
from pages.payroll_page import PayrollPage
from pages.talent_review_page import TalentReviewPage
from pages.time_management_page import TimeManagementPage

from . import config, llm, store
from .cases import dump
from .models import GeneratedTest

PAGE_FIXTURES = {"login_page": LoginPage, "payroll_page": PayrollPage, "lta_claim_page": LtaClaimPage,
                 "time_management_page": TimeManagementPage,
                 "talent_review_page": TalentReviewPage}
DB_METHODS = {"query", "query_one"}
PAGE_METHODS_ALLOWED = {"goto", "wait_for_load_state", "url", "title"}
ALLOWED_IMPORTS = {"pytest", "re", "playwright.sync_api", "utils.data_reader"}
FORBIDDEN_NAMES = {"eval", "exec", "open", "__import__", "compile", "input"}


def catalogue() -> dict[str, dict[str, str]]:
    """Public methods of each page object: name -> 'signature: docstring'."""
    out = {}
    for fixture, cls in PAGE_FIXTURES.items():
        methods = {}
        for name, fn in inspect.getmembers(cls, inspect.isfunction):
            if not name.startswith("_"):
                methods[name] = f"{name}{inspect.signature(fn)}: {(inspect.getdoc(fn) or '').splitlines()[0] if inspect.getdoc(fn) else ''}"
        out[fixture] = methods
    return out


def _catalogue_text() -> str:
    lines = []
    for fixture, methods in catalogue().items():
        lines.append(f"- {fixture} ({PAGE_FIXTURES[fixture].__name__}):")
        lines += [f"    {fixture}.{sig}" for sig in methods.values()]
    return "\n".join(lines)


SYSTEM_PROMPT = """You write one pytest + Playwright (sync API) test for a payroll test case.

Use ONLY these fixtures (pytest injects them by name):
- logged_in: a Playwright Page already signed in to the application
- page: a Playwright Page that is NOT signed in (use for sign-in tests only)
- credentials: dict with "user" and "password"
- db: database client with db.query(sql, params) -> list[dict] and db.query_one(sql, params) -> dict | None
{catalogue}

Rules:
1. Never use selectors or page.locator/get_by_*; call page-object methods only. On page/logged_in you may only call
   goto(...) and wait_for_load_state(...).
2. Load data with: from utils.data_reader import load_case_data ; data = load_case_data("<case id>")
   and use data["<field name>"] for every input value. Never hard-code test data.
3. Verify the expected result with the page object's expect_* methods and/or plain assert.
   If the case has a db_check, add a db query with %s placeholders and assert on it, and add @pytest.mark.db.
   Use the table/column names given in the case; if none are given, write the query as a TODO comment instead.
4. Exactly one test function named test_<short_snake_case>. Decorate it with
   @pytest.mark.generated and @pytest.mark.case("<case id>"). Add a one-line docstring with the case title.
5. Imports allowed: pytest, re, playwright.sync_api, utils.data_reader. Nothing else.
6. If a step cannot be done with the listed methods, write `pytest.skip("Missing page method: <what is needed>")`
   at that point instead of inventing a method.

Return JSON: {{"code": "<full python file>", "notes": "<anything the reviewer should check>"}}"""


def validate(code: str, case_id: str) -> list[str]:
    """Guardrails on generated code. Returns a list of problems (empty = OK)."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"syntax error: {e}"]
    problems = []
    allowed_methods = {f: set(m) for f, m in catalogue().items()}
    tests = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    if len(tests) != 1:
        problems.append(f"expected exactly 1 test function, found {len(tests)}")
    if f'case("{case_id}")' not in code.replace("'", '"'):
        problems.append(f'missing @pytest.mark.case("{case_id}")')

    has_check = False
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            problems += [f"import not allowed: {m}" for m in mods if m not in ALLOWED_IMPORTS]
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            problems.append(f"forbidden name: {node.id}")
        elif isinstance(node, ast.Assert):
            has_check = True
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            owner, method = node.func.value.id, node.func.attr
            if method.startswith("expect"):
                has_check = True
            if owner in allowed_methods and method not in allowed_methods[owner]:
                problems.append(f"{owner}.{method}() does not exist on the page object")
            elif owner in ("page", "logged_in") and method not in PAGE_METHODS_ALLOWED:
                problems.append(f"raw page call not allowed: {owner}.{method}()")
            elif owner == "db" and method not in DB_METHODS:
                problems.append(f"db.{method}() does not exist")
    skips = "pytest.skip(" in code
    if not has_check and not skips:
        problems.append("no verification: add an assert or an expect_* call")
    return problems


def _file_for(case: dict):
    slug = re.sub(r"[^a-z0-9]+", "_", case["id"].lower()).strip("_")
    return config.GENERATED_TESTS_DIR / f"test_{slug}.py"


def run(req_id: str) -> None:
    plan = store.load_plan(req_id)
    system = SYSTEM_PROMPT.format(catalogue=_catalogue_text())
    for case in store.approved_cases(req_id):
        entry = plan["cases"].get(case["id"], {})
        if entry.get("decision") == "reuse":
            print(f"  {case['id']}: reuse {entry['test']}")
            continue
        user = f"Test case:\n{dump(case)}"
        if entry.get("decision") == "extend" and entry.get("match"):
            user += f"\n\nA similar existing test is {entry['match']}; follow its style but write a separate test."
        result = llm.chat_json(system, user, GeneratedTest)
        problems = validate(result.code, case["id"])
        if problems:  # one repair attempt with the guardrail errors
            result = llm.chat_json(system, user + "\n\nYour previous code broke these rules, fix them:\n- "
                                   + "\n- ".join(problems) + f"\n\nPrevious code:\n{result.code}", GeneratedTest)
            problems = validate(result.code, case["id"])
        path = _file_for(case)
        if problems:
            entry.update(test=None, build_status="rejected", problems=problems)
            print(f"  {case['id']}: REJECTED by guardrails: {problems}")
        else:
            header = (f"# GENERATED by ai_pipeline for {case['id']} ({req_id}) - {config.GENERATED_STATUS_NEEDS_REVIEW}\n"
                      f"# Review, then run: python -m ai_pipeline approve-tests {req_id} {case['id']}\n")
            if result.notes:
                header += "".join(f"# Reviewer note: {line}\n" for line in result.notes.splitlines() if line.strip())
            path.write_text(header + result.code.strip() + "\n", encoding="utf-8")
            func = next(n.name for n in ast.parse(result.code).body
                        if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"))
            entry.update(test=f"{path.relative_to(config.ROOT).as_posix()}::{func}", build_status="needs_review",
                         problems=[])
            print(f"  {case['id']}: wrote {entry['test']} (needs review)")
        plan["cases"][case["id"]] = entry
    store.save_plan(req_id, plan)


def approve_tests(req_id: str, ids: list[str], all_tests: bool = False) -> None:
    plan = store.load_plan(req_id)
    wanted = {i.upper() for i in ids}
    for case_id, entry in plan["cases"].items():
        if entry.get("build_status") != "needs_review" or not (all_tests or case_id.upper() in wanted):
            continue
        path = config.ROOT / entry["test"].split("::")[0]
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        lines[0] = lines[0].replace(config.GENERATED_STATUS_NEEDS_REVIEW, config.GENERATED_STATUS_APPROVED)
        path.write_text("".join(lines), encoding="utf-8")
        entry["build_status"] = "approved"
        print(f"  {case_id}: approved {entry['test']}")
    store.save_plan(req_id, plan)
