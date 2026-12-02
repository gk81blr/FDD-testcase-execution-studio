---
name: test-case-generation
description: Write test cases for the payroll_run project from a Functional Design Document (Word FDD .docx, .md or .txt), using the project knowledge base for context. Use when asked to write, generate or review test cases from an FDD or requirement in payroll_run.
---

# Test case generation (payroll_run)

Turns an FDD into reviewed, automatable test cases saved as `generated/cases/<ID>.json`.
The same skill is used in two ways:

- **Python pipeline:** `python -m ai_pipeline generate <FDD>` loads `references/instructions.md` and
  `references/output_format.md` from this folder, retrieves knowledge base context per FDD section, and calls the LLM.
- **Claude Code:** follow the steps below in chat.

## Rules that always apply
- The **FDD is the source of truth.** The knowledge base is context (terms, screens, existing coverage, style).
  Never turn knowledge base content into a requirement the FDD does not state.
- Read `references/instructions.md` before writing cases. It holds the case-writing rules.
- Also read every other document in `references/` (e.g. `RULES.docx`, with `py -m ai_pipeline read-doc`).
  These are team rules (output columns, default master data) and override the general instructions.
- FDDs go in `requirements/`, not in `references/`.
- Output must match `references/output_format.md` exactly.
- Cases start as `draft`. A person approves them; never mark cases approved yourself.

## Steps in Claude Code
Run commands from the `payroll_run` folder with `.venv\Scripts\python.exe` (shown as `py` below).

1. Read the FDD as text (headings and tables kept):
   `py -m ai_pipeline read-doc requirements/<FDD file>`
2. Refresh the knowledge base if pages, tests, docs or approved cases changed:
   `py -m ai_pipeline kb build`
3. For each FDD section, pull context:
   `py -m ai_pipeline kb search "<section heading and key terms>" --k 8`
   Use it for: correct payroll terms (domain), real screens and page-object actions (catalogue),
   tests that already exist (tests), and the style of approved cases (cases).
4. Write the cases following `references/instructions.md`, as JSON in the format of
   `references/output_format.md`. Save the JSON to a scratch file.
5. Validate and save (assigns ids, checks coverage, records the source):
   `py -m ai_pipeline save-cases <json file> --source requirements/<FDD file> --id <ID>`
6. Export to Excel (test cases + traceability matrix): `py -m ai_pipeline export-xls <ID>`
7. Show the result: `py -m ai_pipeline cases <ID>`. Tell the user which criteria are not covered,
   which existing tests already cover a case, and any gaps in the FDD.

## Knowledge base
`knowledge_base/domain/*.md` is written by the team (edit freely). The other sources are built automatically
by `kb build`: app catalogue from `pages/`, existing tests from `tests/`, approved cases from `generated/cases/`.
