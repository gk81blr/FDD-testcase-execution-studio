"""Unique, realistic test data so reruns do not collide with earlier rows."""

import time
from datetime import date, timedelta

from faker import Faker

fake = Faker()


def employee_id(prefix: str = "EMP") -> str:
    return f"{prefix}{str(time.time_ns())[-6:]}"


def first_name() -> str:
    return fake.first_name()


def last_name() -> str:
    return fake.last_name()


def email() -> str:
    return fake.unique.email().lower()


def amount(low: float = 1000, high: float = 150000) -> float:
    return round(fake.pyfloat(min_value=low, max_value=high, right_digits=2), 2)


def iso_date(days_from_today: int = 0) -> str:
    return (date.today() + timedelta(days=days_from_today)).isoformat()


def text(max_chars: int = 30) -> str:
    return fake.text(max_nb_chars=max(5, max_chars)).rstrip(".")
