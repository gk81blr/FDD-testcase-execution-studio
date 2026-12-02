import json
from pathlib import Path

TESTDATA_DIR = Path(__file__).resolve().parent.parent / "testdata"


def read_json(path: str | Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_case_data(case_id: str) -> dict:
    """Data built for one test case by the pipeline: testdata/<case_id>.json."""
    path = TESTDATA_DIR / f"{case_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"No test data for {case_id}. Run: python -m ai_pipeline data <REQ>")
    return read_json(path)["values"]
