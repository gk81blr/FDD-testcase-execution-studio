"""Step 3 - Build test data for each approved case from its data_fields (rules + Faker, no AI).

Deterministic on purpose: the data for a boundary case must be exactly the boundary.
"""

import calendar
import json
import re
from datetime import date, datetime, timedelta

from utils import data_generator as gen

from . import config, store

_RELATIVE = re.compile(r"^(today|[+-]\d+[dwm])$", re.I)


def resolve_date(value: str) -> str:
    """'today', '+7d', '-30d', '+2w', '+1m' or an ISO date (YYYY-MM-DD) -> date in DATE_FORMAT (e.g. 17-11-2026).
    Any other text is returned unchanged."""
    value = str(value).strip()
    day = date.today()
    if value.lower() == "today":
        return day.strftime(config.DATE_FORMAT)
    if _RELATIVE.match(value):
        n, unit = int(value[:-1]), value[-1].lower()
        if unit == "m":
            month = day.month - 1 + n
            year, month = day.year + month // 12, month % 12 + 1
            day = day.replace(year=year, month=month, day=min(day.day, calendar.monthrange(year, month)[1]))
        else:
            day += timedelta(days=n * (7 if unit == "w" else 1))
        return day.strftime(config.DATE_FORMAT)
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime(config.DATE_FORMAT)
    except ValueError:
        return value


DEFAULT_LIMITS = {"amount": (1000.0, 150000.0), "number": (1, 100), "text": (1, 30)}


def build_value(field: dict):
    kind, rule = field["kind"], field.get("rule", "valid")
    low = field.get("min")
    high = field.get("max")
    dlow, dhigh = DEFAULT_LIMITS.get(kind, (None, None))
    low = dlow if low is None else low
    high = dhigh if high is None else high

    if rule == "fixed" and field.get("value") is not None:
        value = field["value"]
        # Default master data placeholder (RULES.docx): %CURRENT% = current payroll period, e.g. "November 2026"
        if isinstance(value, str) and re.search(r"%\s*CURRENT\s*%", value, re.I):
            return re.sub(r"%\s*CURRENT\s*%", date.today().strftime("%B %Y"), value, flags=re.I)
        return value
    if rule == "empty":
        return ""
    if field.get("options") and rule in ("valid", "min", "max"):
        return field["options"][0]

    if kind in ("amount", "number"):
        step = 0.01 if kind == "amount" else 1
        cast = (lambda v: round(float(v), 2)) if kind == "amount" else int
        return {
            "valid": cast(gen.amount(low, high)) if kind == "amount" else gen.fake.random_int(int(low), int(high)),
            "min": cast(low), "max": cast(high),
            "below_min": cast(low - step), "above_max": cast(high + step),
            "invalid_format": "abc",
        }.get(rule, cast(low))
    if kind == "date":
        if rule == "invalid_format":
            return "31/31/2026"
        fixed = {"min": "1900-01-01", "below_min": "1899-12-31", "max": "2999-12-31", "above_max": "3000-01-01"}
        return resolve_date(field.get("value") or fixed.get(rule) or "today")
    if kind == "text":
        n = int(high if rule in ("max", "valid") else low if rule == "min" else
                high + 1 if rule == "above_max" else max(0, low - 1))
        return "A" * n if rule != "valid" else gen.text(n)
    if rule == "invalid_format":
        return {"email": "not-an-email", "employee_id": "###", "pay_group": "???"}.get(kind, "@@invalid@@")

    return {
        "employee_id": gen.employee_id(),
        "person_name": f"{gen.first_name()} {gen.last_name()}",
        "email": gen.email(),
        "pay_group": field.get("value") or "MONTHLY",
        "code": gen.fake.bothify("??##").upper(),
    }.get(kind, field.get("value") or gen.text(20))


def run(req_id: str) -> None:
    cases = store.approved_cases(req_id)
    plan = store.load_plan(req_id)
    for case in cases:
        values = {f["name"]: build_value(f) for f in case.get("data_fields", [])}
        path = config.TESTDATA_DIR / f"{case['id']}.json"
        path.write_text(json.dumps({
            "case_id": case["id"], "title": case["title"], "generated_at": store.now(),
            "rules": {f["name"]: f"{f['kind']}/{f.get('rule', 'valid')}" for f in case.get("data_fields", [])},
            "values": values,
        }, indent=2), encoding="utf-8")
        plan["cases"].setdefault(case["id"], {})["data"] = path.relative_to(config.ROOT).as_posix()
        print(f"  {case['id']}: {values}")
    store.save_plan(req_id, plan)
    print(f"Test data written to {config.TESTDATA_DIR}")
