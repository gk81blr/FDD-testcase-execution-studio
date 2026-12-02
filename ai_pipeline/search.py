"""Step 2 - Search existing tests for each approved case: reuse, extend or write new.

Existing tests are indexed by name + docstring. With an API key, embeddings + cosine
similarity are used; without one, a plain text similarity fallback is used.
"""

import ast
import math
from difflib import SequenceMatcher

from . import config, llm, store
from .cases import case_text


def _collect_tests() -> list[dict]:
    """Every test function under tests/, except AI-generated drafts that are not approved yet."""
    tests = []
    for path in sorted(config.TESTS_DIR.rglob("test_*.py")):
        source = path.read_text(encoding="utf-8")
        if path.parent == config.GENERATED_TESTS_DIR and config.GENERATED_STATUS_APPROVED not in source.splitlines()[0]:
            continue
        rel = path.relative_to(config.ROOT).as_posix()
        for node in ast.parse(source).body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                doc = ast.get_docstring(node) or ""
                tests.append({"nodeid": f"{rel}::{node.name}",
                              "text": f"{node.name[5:].replace('_', ' ')}. {doc}".strip()})
    return tests


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def run(req_id: str) -> dict:
    cases = store.approved_cases(req_id)
    if not cases:
        raise SystemExit(f"No approved cases for {req_id}. Run: python -m ai_pipeline approve {req_id} --all")
    tests = _collect_tests()
    plan = store.load_plan(req_id)

    use_embeddings = llm.enabled() and bool(tests)
    if use_embeddings:
        vectors = llm.embed_cached([t["text"] for t in tests] + [case_text(c) for c in cases])
        test_vecs, case_vecs = vectors[: len(tests)], vectors[len(tests):]
        reuse_at, extend_at, method = config.REUSE_AT, config.EXTEND_AT, "embeddings"
    else:
        reuse_at, extend_at, method = config.FALLBACK_REUSE_AT, config.FALLBACK_EXTEND_AT, "text similarity"

    print(f"Searching {len(tests)} existing test(s) for {len(cases)} case(s) using {method}")
    for i, case in enumerate(cases):
        best, best_score = None, 0.0
        for j, test in enumerate(tests):
            score = (_cosine(case_vecs[i], test_vecs[j]) if use_embeddings
                     else SequenceMatcher(None, case_text(case).lower(), test["text"].lower()).ratio())
            if score > best_score:
                best, best_score = test, score
        decision = "reuse" if best_score >= reuse_at else "extend" if best_score >= extend_at else "new"
        entry = plan["cases"].setdefault(case["id"], {})
        entry.update(decision=decision, match=best["nodeid"] if best else None,
                     score=round(best_score, 3), method=method)
        if decision == "reuse":
            entry["test"] = best["nodeid"]
        print(f"  {case['id']}: {decision:<6} score {best_score:.2f}  {best['nodeid'] if best else '-'}")
    store.save_plan(req_id, plan)
    return plan
