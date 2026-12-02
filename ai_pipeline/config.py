import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

REQUIREMENTS_DIR = ROOT / "requirements"
# Documents longer than this are split at their top headings, one AI call per part.
MAX_DOC_CHARS = int(os.getenv("MAX_DOC_CHARS", "60000"))
CASES_DIR = ROOT / "generated" / "cases"
PLANS_DIR = ROOT / "generated" / "plans"
EMBED_CACHE = ROOT / "generated" / "embedding_cache.json"
KB_DOMAIN_DIR = ROOT / "knowledge_base" / "domain"
KB_INDEX = ROOT / "generated" / "kb_index.json"
SKILL_DIR = ROOT / ".claude" / "skills" / "test-case-generation"
PAGES_DIR = ROOT / "pages"
DATE_FORMAT = os.getenv("DATE_FORMAT", "%d-%m-%Y")  # format the app shows dates in
TESTS_DIR = ROOT / "tests"
GENERATED_TESTS_DIR = TESTS_DIR / "generated"
TESTDATA_DIR = ROOT / "testdata"
REPORTS_DIR = ROOT / "reports"

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "120"))

# Search thresholds (cosine similarity of embeddings). Without an API key a text
# similarity fallback is used, which scores lower, so it has its own thresholds.
REUSE_AT = float(os.getenv("SEARCH_REUSE_AT", "0.80"))
EXTEND_AT = float(os.getenv("SEARCH_EXTEND_AT", "0.62"))
FALLBACK_REUSE_AT, FALLBACK_EXTEND_AT = 0.60, 0.40

GENERATED_STATUS_NEEDS_REVIEW = "STATUS: needs_review"
GENERATED_STATUS_APPROVED = "STATUS: approved"

for d in (CASES_DIR, PLANS_DIR, GENERATED_TESTS_DIR, TESTDATA_DIR, REPORTS_DIR):
    d.mkdir(parents=True, exist_ok=True)
