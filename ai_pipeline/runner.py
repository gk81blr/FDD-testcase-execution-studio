"""Step 4b - Run the tests mapped to the approved cases with pytest + Playwright."""

import subprocess
import sys
from datetime import datetime

from . import config, store


def run(req_id: str, headed: bool = False) -> str:
    plan = store.load_plan(req_id)
    nodeids = sorted({e["test"] for e in plan["cases"].values() if e.get("test")})
    if not nodeids:
        raise SystemExit(f"No tests mapped for {req_id}. Run: python -m ai_pipeline prepare {req_id}")
    run_dir = config.REPORTS_DIR / f"{req_id}_{datetime.now():%Y%m%d_%H%M%S}"
    run_dir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "pytest", *nodeids, f"--junitxml={run_dir / 'junit.xml'}",
           "-o", "junit_family=xunit1", "-rA", f"--output={run_dir / 'artifacts'}",
           "--screenshot=only-on-failure", "--tracing=retain-on-failure"]
    if headed:
        cmd.append("--headed")
    print("Running:", " ".join(cmd[3:]))
    code = subprocess.call(cmd, cwd=config.ROOT)
    plan["last_run"] = {"dir": run_dir.relative_to(config.ROOT).as_posix(), "exit_code": code, "at": store.now()}
    store.save_plan(req_id, plan)
    return str(run_dir)
