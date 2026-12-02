"""Knowledge base: context for test case generation, retrieved per FDD section.

Four sources, each split into small labelled chunks:
  domain     knowledge_base/domain/*.md, split at '## ' headings (written by the team)
  catalogue  page objects in pages/: screens and the actions automation can do (built from code)
  tests      existing test functions in tests/: name + docstring (built from code)
  cases      approved cases in generated/cases/*.json (examples of good cases)

The index (generated/kb_index.json) is rebuilt automatically when any source file changes.
Search uses embeddings + cosine similarity; without an API key, word overlap is used.
"""

import json
import math
import re

from . import config, llm

KINDS = ("domain", "catalogue", "tests", "cases")


# ── building ─────────────────────────────────────────────────────────────────
def _domain_chunks() -> list[dict]:
    chunks = []
    for path in sorted(config.KB_DOMAIN_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = next((l[2:].strip() for l in text.splitlines() if l.startswith("# ")), path.stem)
        for part in re.split(r"(?m)^(?=## )", text):
            heading = part.splitlines()[0][3:].strip() if part.startswith("## ") else "Overview"
            body = part.strip()
            if len(body) > 40:
                chunks.append({"id": f"domain/{path.name}#{heading}", "kind": "domain",
                               "text": f"{title} - {body}"})
    return chunks


def _catalogue_chunks() -> list[dict]:
    import inspect

    from .build import PAGE_FIXTURES, catalogue

    chunks = []
    for fixture, methods in catalogue().items():
        cls = PAGE_FIXTURES[fixture]
        doc = (inspect.getdoc(cls) or "").replace("\n", " ")
        lines = [f"Screen {cls.__name__} (fixture {fixture}): {doc}"] + [f"- {sig}" for sig in methods.values()]
        chunks.append({"id": f"catalogue/{cls.__name__}", "kind": "catalogue", "text": "\n".join(lines)})
    return chunks


def _test_chunks() -> list[dict]:
    from .search import _collect_tests

    return [{"id": f"tests/{t['nodeid']}", "kind": "tests", "text": f"Existing test {t['nodeid']}: {t['text']}"}
            for t in _collect_tests()]


def _case_chunks() -> list[dict]:
    chunks = []
    for path in sorted(config.CASES_DIR.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for c in doc.get("cases", []):
            if c.get("review") != "approved":
                continue
            steps = "; ".join(s["action"] for s in c.get("steps", []))
            chunks.append({"id": f"cases/{doc['requirement_id']}/{c['id']}", "kind": "cases",
                           "req": doc["requirement_id"],
                           "text": f"Approved case ({c['type']}, {c['priority']}): {c['title']}. Steps: {steps}. "
                                   f"Expected: {c['expected_result']}"})
    return chunks


def _source_files():
    yield from config.KB_DOMAIN_DIR.glob("*.md")
    yield from config.PAGES_DIR.glob("*.py")
    yield from config.TESTS_DIR.rglob("test_*.py")
    yield from config.CASES_DIR.glob("*.json")


def _fingerprint() -> str:
    files = sorted(_source_files())
    return f"{config.EMBEDDING_MODEL if llm.enabled() else 'words'}|" + "|".join(
        f"{p.name}:{p.stat().st_mtime_ns}" for p in files)


def build(force: bool = False) -> dict:
    """Build (or reuse) the index. Returns {fingerprint, method, chunks}."""
    fp = _fingerprint()
    if not force and config.KB_INDEX.exists():
        index = json.loads(config.KB_INDEX.read_text(encoding="utf-8"))
        if index.get("fingerprint") == fp:
            return index
    chunks = _domain_chunks() + _catalogue_chunks() + _test_chunks() + _case_chunks()
    method = "embeddings" if llm.enabled() else "word overlap"
    if llm.enabled() and chunks:
        for chunk, vec in zip(chunks, llm.embed_cached([c["text"] for c in chunks])):
            chunk["vector"] = vec
    index = {"fingerprint": fp, "method": method, "chunks": chunks}
    config.KB_INDEX.write_text(json.dumps(index), encoding="utf-8")
    return index


def summary(index: dict) -> str:
    counts = {k: sum(1 for c in index["chunks"] if c["kind"] == k) for k in KINDS}
    return f"{len(index['chunks'])} chunks ({', '.join(f'{k}: {v}' for k, v in counts.items())}) - search by {index['method']}"


# ── searching ────────────────────────────────────────────────────────────────
_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "is", "are", "be", "with", "by", "as", "it", "at"}


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 1}


def _cosine(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def search(query: str, k: int = 8, kinds: tuple[str, ...] = KINDS, exclude_req: str | None = None) -> list[dict]:
    index = build()
    pool = [c for c in index["chunks"] if c["kind"] in kinds and (exclude_req is None or c.get("req") != exclude_req)]
    if not pool:
        return []
    if index["method"] == "embeddings":
        qv = llm.embed_cached([query[:8000]])[0]
        scored = [(_cosine(qv, c["vector"]), c) for c in pool]
    else:
        q = _words(query)
        scored = [(len(q & _words(c["text"])) / math.sqrt(len(_words(c["text"])) or 1), c) for c in pool]
    scored.sort(key=lambda s: s[0], reverse=True)
    return [{**c, "score": round(s, 3)} for s, c in scored[:k] if s > 0]


def context_for(document_part: str, k: int = 8, exclude_req: str | None = None) -> tuple[str, list[str]]:
    """Context block for one FDD part: the whole app catalogue (small) + the top-k other chunks.
    Returns (text for the prompt, list of chunk ids used)."""
    index = build()
    catalogue = [c for c in index["chunks"] if c["kind"] == "catalogue"]
    others = search(document_part, k=k, kinds=("domain", "tests", "cases"), exclude_req=exclude_req)
    picked = catalogue + others
    text = "\n\n".join(f"[{c['kind']}] {c['id']}\n{c['text']}" for c in picked)
    return text, [c["id"] for c in picked]
