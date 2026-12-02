## Output format (fixed by the pipeline - do not change)
data_fields: kind is one of employee_id, person_name, email, amount, number, date, pay_group, code, text.
rule is one of valid, empty, min, max, below_min, above_max, invalid_format, fixed.
Give min/max for amounts, numbers and text length when the document states limits. Use options for lists
of allowed values. Use rule "fixed" with value only when the document names an exact value.
For dates relative to the run day use value "today", "+7d", "-30d" or "+1m".
product is the product / feature (e.g. "GP India - Standard Deduction").
requirement_ref names the FDD requirement ids or headings the case tests (e.g. "BR-03", "UAT-04", "5.2 Edge Cases").
db_check says in plain language what must be true in the database or report afterwards, or "" if nothing.

Return JSON with exactly this shape:
{"requirement_id": "...",
 "acceptance_criteria": [{"id": "AC1", "text": "..."}],
 "cases": [{"id": "TC-1", "product": "...", "requirement_ref": "BR-01, 5.2 ...", "title": "...", "type": "positive|negative|boundary", "priority": "high|medium|low",
            "covers": ["AC1"], "preconditions": ["..."], "steps": [{"action": "...", "expected": "..."}],
            "expected_result": "...",
            "data_fields": [{"name": "...", "kind": "...", "rule": "...", "options": [], "min": null, "max": null, "value": null}],
            "db_check": "...", "source_section": "...", "context_sources": ["..."], "tags": ["payroll"]}]}
