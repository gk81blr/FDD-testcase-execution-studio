# FDD Test Case & Execution Studio

AI test pipeline for payroll: reads a Word FDD, generates test cases, finds matching tests in the existing repo (reuse / extend / new) before writing anything new, then runs them and reports traceability.

Python + pytest + Playwright framework with an AI pipeline that turns a Functional Design Document (Word FDD)
into reviewed test cases, finds or writes the tests, builds the data, runs them and reports traceability.

**Principle: AI designs, code executes.** AI writes the cases and draft tests. Pass/fail comes only from
test assertions (UI and database). A person approves the cases and the generated code.

## Architecture

```
requirements/FDD-001.docx  +  skill: .claude/skills/test-case-generation  +  knowledge_base context per FDD section
   |
   v  1. generate  (AI)            cases.py + documents.py -> generated/cases/FDD-001.json   [YOU approve cases]
   v  2. search    (embeddings)    search.py               -> plan: reuse / extend / new
   v  3. data      (rules + Faker) data.py                 -> testdata/<case id>.json
   v  4a. build    (AI + guardrails) build.py              -> tests/generated/test_*.py      [YOU approve code]
   v  4b. run      (pytest + Playwright) runner.py         -> reports/<run>/junit.xml
   v  5. report    (no AI)         report.py               -> reports/<run>/report.md (traceability)
```

| Step | AI? | Guardrails |
|---|---|---|
| 1. Cases from FDD | Yes | Prompt file = your rules; JSON contract added by code; Pydantic validation with one repair retry; ids assigned by code; coverage check warns on criteria with no case; source_section records the FDD heading. |
| 2. Search existing tests | Embeddings | Reuse at cosine >= 0.80, extend >= 0.62, else new. Text-similarity fallback without an API key. Unapproved generated tests are not indexed. |
| 3. Test data | No | Deterministic from each case's data_fields (kind + rule: valid, empty, min, max, below_min, above_max, invalid_format, fixed). |
| 4a. Write tests | Yes | AI may only call page-object methods from a catalogue built from `pages/`. AST check rejects selectors, raw page calls, unknown methods, extra imports, `open`/`eval`; requires one test, the case marker and a verification. One repair attempt, else rejected. |
| 4b. Run | No | pytest skips any generated file until its header says `STATUS: approved`. |
| 5. Report | No | Traceability: criteria -> case -> search decision -> test -> data -> result. |

## Folders

| Folder / file | Holds |
|---|---|
| `requirements/` | Input documents: Word FDD (`.docx`), `.md` or `.txt`. Old `.doc`: Save As `.docx` first. |
| `.claude/skills/test-case-generation/` | **Test case generation skill**: `SKILL.md` (steps for Claude Code), `references/instructions.md` (how cases are written; edit freely), `references/output_format.md` (fixed JSON contract). Used by the pipeline and by Claude Code. |
| `knowledge_base/domain/` | Team-written context: India LTA rules, payroll glossary, Oracle Fusion navigation, test conventions. Edit and add `.md` files. |
| `ai_pipeline/` | The pipeline: `documents.py`, `cases.py`, `search.py`, `data.py`, `build.py`, `runner.py`, `report.py`, `llm.py`, CLI in `__main__.py`. |
| `pages/` | Page objects. Their public methods are the only actions the AI may use. |
| `fixtures/` | `config_fixtures.py` (base_url, browser options, credentials), `page_fixtures.py` (page objects, `logged_in`), `db_fixtures.py` (`db`). |
| `conftest.py` | Loads `.env`, registers the `fixtures/` files (`pytest_plugins`), review gate for generated tests. |
| `utils/` | `db_client.py` (MySQL; swap for `oracledb`), `data_reader.py`, `data_generator.py` (Faker). |
| `tests/web`, `tests/db` | Hand-written tests. `tests/generated` holds AI-written tests. |
| `generated/` | Case files and plans (JSON, easy to review and edit). |
| `testdata/`, `reports/` | Data per case; run results and reports. |

## Test case generation skill and knowledge base

**Skill** = `.claude/skills/test-case-generation/`: instructions + output contract + steps, used two ways:
- Pipeline: `python -m ai_pipeline generate <FDD>` loads the skill's instructions and contract.
- Claude Code: open `payroll_run` in Claude Code and ask "write test cases for requirements/FDD-001.docx".
  Claude follows `SKILL.md`: `read-doc`, `kb search`, writes JSON, then `save-cases` validates and saves it.

**Knowledge base** (context, never requirements; the FDD is the source of truth):

| Source | From | Gives the AI |
|---|---|---|
| domain | `knowledge_base/domain/*.md` (team-written) | Payroll terms, India LTA rules, navigation, conventions |
| catalogue | `pages/` (built from code) | Real screens and page-object actions, so cases are automatable |
| tests | `tests/` (built from code) | Existing tests, so duplicates are tagged `covered-by:` |
| cases | approved cases in `generated/cases/` | Examples of the team's case style |

Chunks are split at `##` headings and indexed in `generated/kb_index.json` (embeddings; word overlap without an
API key). The index rebuilds when any source changes. Per FDD part the AI gets the whole catalogue plus the top 8
other chunks. Each case records `context_sources`; ids the AI invents are dropped.

```powershell
python -m ai_pipeline kb build
python -m ai_pipeline kb search "LTA journey dates" --k 5
python -m ai_pipeline read-doc requirements\FDD-001_payroll_run.docx
python -m ai_pipeline save-cases my_cases.json --source requirements\FDD-001_payroll_run.docx --id FDD-001
```

Relative dates in cases (`today`, `+7d`, `-30d`, `+2w`, `+1m`) are resolved at data time in `DATE_FORMAT`
(default `%d-%m-%Y`, set in `.env`).

## Setup

```powershell
cd C:\Users\Geetanjali\edureka\payroll_run
.venv\Scripts\Activate.ps1          # created with Python 3.11
pip install -r requirements.txt
playwright install chromium
```

`.env` (copy from `.env.example`): APP_URL, APP_USER, APP_PASSWORD (quote values containing `#`),
DB_* for the **test** database, and OPENAI_API_KEY.

## Run the pipeline

```powershell
# 1. AI writes cases from the FDD, with knowledge base context (skill: .claude/skills/test-case-generation)
python -m ai_pipeline generate requirements\FDD-001_payroll_run.docx
python -m ai_pipeline generate requirements\FDD-001_payroll_run.docx --instructions "only section 2.2, negative cases"
python -m ai_pipeline generate requirements\MyFDD.docx --id FDD-002 --no-kb     # without knowledge base context

# Review generated\cases\FDD-001.json (edit it if needed), then approve
python -m ai_pipeline cases FDD-001
python -m ai_pipeline approve FDD-001 --all            # or: approve FDD-001 TC-FDD-001-01 TC-FDD-001-03
python -m ai_pipeline reject  FDD-001 TC-FDD-001-04

# 2-4a. Search existing tests, build data, AI writes tests for new cases
python -m ai_pipeline prepare FDD-001

# Review tests\generated\*.py, then approve
python -m ai_pipeline approve-tests FDD-001 --all

# 4b-5. Run and report (add --headed to watch the browser)
python -m ai_pipeline run FDD-001 --headed
```

Run tests directly: `pytest -m smoke --headed`, `pytest tests/web`, `pytest -m db`.

## Recording real locators

The page objects in `pages/` hold placeholder locators. Record the real flow and copy the locators in:

```powershell
playwright codegen --target=python-pytest --output=recordings\payroll.py <APP_URL>
```

Move locators into the page class, keep the method names (the AI uses them), and add a docstring to any
new public method - the docstring is what the AI sees in its catalogue.

Use a **test** environment and test user only. Tests sign in, submit runs and change database rows.
