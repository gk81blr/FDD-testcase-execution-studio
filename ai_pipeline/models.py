"""Schemas the AI output must match. Anything that does not validate is rejected."""

from typing import Literal, Optional

from pydantic import BaseModel, Field

DataKind = Literal["employee_id", "person_name", "email", "amount", "number", "date", "pay_group", "code", "text"]
DataRule = Literal["valid", "empty", "min", "max", "below_min", "above_max", "invalid_format", "fixed"]


class Criterion(BaseModel):
    id: str = Field(description="AC1, AC2, ...")
    text: str


class DataField(BaseModel):
    name: str = Field(description="snake_case, e.g. pay_group, period_end")
    kind: DataKind
    rule: DataRule = "valid"
    options: list[str] = []
    min: Optional[float] = None
    max: Optional[float] = None
    value: Optional[str] = None


class Step(BaseModel):
    action: str
    expected: str = ""


class TestCase(BaseModel):
    id: str
    product: str = Field("", description="Product / feature, e.g. GP India - Standard Deduction")
    requirement_ref: str = Field("", description="FDD requirement ids or headings, e.g. BR-03, 5.2 Edge Cases")
    title: str
    type: Literal["positive", "negative", "boundary"]
    priority: Literal["high", "medium", "low"] = "medium"
    covers: list[str] = Field(description="Acceptance criteria ids this case covers")
    preconditions: list[str] = []
    steps: list[Step]
    expected_result: str
    data_fields: list[DataField] = []
    db_check: str = Field("", description="What to verify in the database, in plain language")
    source_section: str = Field("", description="FDD heading the case comes from")
    context_sources: list[str] = Field([], description="Knowledge base chunks used for this case")
    tags: list[str] = []


class CaseSet(BaseModel):
    requirement_id: str
    acceptance_criteria: list[Criterion]
    cases: list[TestCase]


class GeneratedTest(BaseModel):
    code: str
    notes: str = ""
