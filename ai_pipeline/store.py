"""Read/write the case file and plan file for one requirement (plain JSON, easy to review and edit)."""

import json
from datetime import datetime

from . import config


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def cases_path(req_id: str):
    return config.CASES_DIR / f"{req_id}.json"


def plan_path(req_id: str):
    return config.PLANS_DIR / f"{req_id}.json"


def load_cases(req_id: str) -> dict:
    path = cases_path(req_id)
    if not path.exists():
        raise SystemExit(f"No cases for {req_id}. Run: python -m ai_pipeline generate requirements/<file>")
    return json.loads(path.read_text(encoding="utf-8"))


def save_cases(req_id: str, doc: dict) -> None:
    cases_path(req_id).write_text(json.dumps(doc, indent=2), encoding="utf-8")


def load_plan(req_id: str) -> dict:
    path = plan_path(req_id)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"requirement_id": req_id, "cases": {}}


def save_plan(req_id: str, plan: dict) -> None:
    plan["updated_at"] = now()
    plan_path(req_id).write_text(json.dumps(plan, indent=2), encoding="utf-8")


def approved_cases(req_id: str) -> list[dict]:
    return [c for c in load_cases(req_id)["cases"] if c.get("review") == "approved"]
