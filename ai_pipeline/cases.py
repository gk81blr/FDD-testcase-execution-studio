"""Step 1 - Test case generation skill: FDD (Word .docx, .md or .txt) + knowledge base context -> test cases.

Instructions come from the skill folder .claude/skills/test-case-generation/ (references/instructions.md),
the JSON contract from references/output_format.md. The same skill is used by Claude Code in chat.
For each FDD part the knowledge base supplies context: app catalogue, domain notes, existing tests and
approved cases. The FDD stays the source of truth. A person reviews and approves the cases.
"""

import json
import re
from pathlib import Path

from . import config, knowledge, llm, store
from .documents import read_document, split_sections
from .models import CaseSet


def skill_file(name: str) -> Path:
    return config.SKILL_DIR / "references" / name


CORE_REFERENCES = {"instructions.md", "output_format.md"}


def team_rule_files() -> list[Path]:
    """Extra rule documents the team drops into the skill's references/ folder (e.g. RULES.docx).
    Word lock files (~$...) are skipped. FDDs belong in requirements/, not here."""
    folder = config.SKILL_DIR / "references"
    return sorted(p for p in folder.iterdir()
                  if p.suffix.lower() in (".docx", ".md", ".txt") and p.name not in CORE_REFERENCES
                  and not p.name.startswith("~$"))


def load_instructions(prompt_file: str | None = None) -> str:
    path = Path(prompt_file) if prompt_file else skill_file("instructions.md")
    if not path.exists():
        raise SystemExit(f"Instructions not found: {path}")
    text = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S).strip()
    for rule in team_rule_files():
        text += (f"\n\n## Team rules from {rule.name} (follow these; they override the general instructions)\n"
                 + read_document(rule))
    return text


def output_contract() -> str:
    return "\n\n---\n" + skill_file("output_format.md").read_text(encoding="utf-8")


def file_sha1(data: bytes) -> str:
    """Fingerprint of an FDD's bytes: the same document always gets the same value."""
    import hashlib

    return hashlib.sha1(data).hexdigest()


def find_cases_for(data: bytes) -> str | None:
    """Requirement id of a case set already generated from exactly this document, or None.
    Lets the app reuse earlier results instead of calling the AI again for an unchanged FDD."""
    sha = file_sha1(data)
    for path in sorted(config.CASES_DIR.glob("*.json")):
        if json.loads(path.read_text(encoding="utf-8")).get("source_sha1") == sha:
            return path.stem
    return None


def requirement_id_from(path: Path) -> str:
    m = re.match(r"[A-Za-z]+-\d+", path.stem)
    return m.group(0).upper() if m else re.sub(r"[^A-Z0-9]+", "-", path.stem.upper()).strip("-")


def generate(document: str, prompt_file: str | None = None, instructions: str = "", req_id: str | None = None,
             use_kb: bool = True, kb_k: int = 8) -> str:
    path = Path(document)
    req_id = (req_id or requirement_id_from(path)).upper()
    text = read_document(path)
    system = load_instructions(prompt_file) + output_contract()
    parts = split_sections(text, config.MAX_DOC_CHARS)
    if use_kb:
        print(f"Knowledge base: {knowledge.summary(knowledge.build())}")
    print(f"{path.name}: {len(text):,} characters, {len(parts)} part(s) -> {config.LLM_MODEL}")

    # One AI call per part, each with its own retrieved context.
    criteria, raw_cases, used_context = [], [], set()
    for n, part in enumerate(parts, start=1):
        user = f"Requirement id: {req_id}\nDocument: {path.name}" + (f" (part {n} of {len(parts)})" if len(parts) > 1 else "")
        if instructions:
            user += f"\n\nExtra instructions from the tester:\n{instructions}"
        context_ids: list[str] = []
        if use_kb:
            context_text, context_ids = knowledge.context_for(part, k=kb_k, exclude_req=req_id)
            user += ("\n\n=== KNOWLEDGE BASE CONTEXT (not requirements) ===\n" + context_text
                     + "\n=== END CONTEXT ===")
        user += f"\n\n=== DOCUMENT START ===\n{part}\n=== DOCUMENT END ==="
        result = llm.chat_json(system, user, CaseSet)

        remap = {}
        for ac in result.acceptance_criteria:
            remap[ac.id] = f"AC{len(criteria) + 1}"
            criteria.append({"id": remap[ac.id], "text": ac.text})
        for case in result.cases:
            case.covers = [remap[a] for a in case.covers if a in remap]
            # Guardrail: keep only context ids that were really supplied for this part.
            case.context_sources = [s for s in case.context_sources if any(s.startswith(i) or i.startswith(s)
                                                                            for i in context_ids)]
            used_context.update(case.context_sources)
            raw_cases.append(case.model_dump())

    meta = {"prompt": str(Path(prompt_file) if prompt_file else skill_file("instructions.md").relative_to(config.ROOT)),
            "instructions": instructions, "model": config.LLM_MODEL,
            "knowledge_base": sorted(used_context) if use_kb else "off"}
    return finalize(req_id, str(path), criteria, raw_cases, meta)


def finalize(req_id: str, source: str, criteria: list[dict], raw_cases: list[dict], meta: dict) -> str:
    """Guardrails shared by the pipeline and the Claude Code skill: ids, known criteria, steps, coverage."""
    known = {c["id"] for c in criteria}
    cases = []
    for case in raw_cases:
        if not case.get("steps"):
            continue
        case["covers"] = [a for a in case.get("covers", []) if a in known]
        case["id"] = f"TC-{req_id}-{len(cases) + 1:02d}"
        case["review"] = "draft"
        cases.append(case)
    uncovered = sorted(known - {a for c in cases for a in c["covers"]}, key=lambda a: int(re.sub(r"\D", "", a) or 0))

    src = Path(source)
    doc = {"requirement_id": req_id, "source": source, "generated_at": store.now(), **meta,
           "source_sha1": file_sha1(src.read_bytes()) if src.is_file() else "",
           "acceptance_criteria": criteria, "uncovered_criteria": uncovered, "cases": cases}
    store.save_cases(req_id, doc)
    print(f"{len(cases)} case(s) written to {store.cases_path(req_id)}")
    if uncovered:
        print(f"WARNING: no case covers {', '.join(uncovered)} - add cases or regenerate.")
    show(req_id)
    from . import excel

    excel.export(req_id)
    print(f"\nReview the file, then: python -m ai_pipeline approve {req_id} --all   (or list case ids)")
    return req_id


def save_from_json(json_file: str, source: str, req_id: str | None = None) -> str:
    """Used by the Claude Code skill: validate cases written in chat, then save them like the pipeline does."""
    result = CaseSet.model_validate_json(Path(json_file).read_text(encoding="utf-8"))
    req_id = (req_id or result.requirement_id or requirement_id_from(Path(source))).upper()
    criteria = [c.model_dump() for c in result.acceptance_criteria]
    meta = {"prompt": "Claude Code skill: test-case-generation", "instructions": "", "model": "claude-code",
            "knowledge_base": sorted({s for c in result.cases for s in c.context_sources})}
    return finalize(req_id, source, criteria, [c.model_dump() for c in result.cases], meta)


def show(req_id: str) -> None:
    doc = store.load_cases(req_id)
    print(f"\n{req_id}: {len(doc['acceptance_criteria'])} criteria, {len(doc['cases'])} cases")
    for ac in doc["acceptance_criteria"]:
        print(f"  {ac['id']}: {ac['text']}")
    print()
    for c in doc["cases"]:
        print(f"  [{c['review']:<8}] {c['id']}  {c['type']:<8} {','.join(c['covers']):<10} {c['title']}")


def set_review(req_id: str, ids: list[str], status: str, all_cases: bool = False) -> None:
    doc = store.load_cases(req_id)
    wanted = {i.upper() for i in ids}
    changed = 0
    for c in doc["cases"]:
        if all_cases or c["id"].upper() in wanted:
            c["review"] = status
            changed += 1
    store.save_cases(req_id, doc)
    print(f"{changed} case(s) marked {status}.")
    show(req_id)


def case_text(case: dict) -> str:
    steps = "; ".join(s["action"] for s in case["steps"])
    return f"{case['title']}. {steps}. Expected: {case['expected_result']}"


def dump(case: dict) -> str:
    keep = {k: case[k] for k in ("id", "title", "type", "preconditions", "steps", "expected_result", "data_fields", "db_check")}
    return json.dumps(keep, indent=2)
