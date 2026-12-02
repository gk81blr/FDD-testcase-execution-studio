"""Command line for the AI test pipeline.

  python -m ai_pipeline generate requirements/FDD-001_payroll_run.docx  # 1. AI writes cases from the FDD
  python -m ai_pipeline cases FDD-001                                  #    show them
  python -m ai_pipeline approve FDD-001 --all                          #    human review
  python -m ai_pipeline prepare FDD-001                                # 2-4a. search, data, write tests
  python -m ai_pipeline approve-tests FDD-001 --all                    #    human review of generated code
  python -m ai_pipeline run FDD-001 [--headed]                         # 4b-5. run and report
"""

import argparse
import sys

from . import build, cases, data, excel, excel_runner, knowledge, report, runner, search
from .documents import read_document


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # FDDs contain symbols like the rupee sign
    p = argparse.ArgumentParser(prog="python -m ai_pipeline", description="AI test pipeline for payroll requirements")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="Step 1: AI writes test cases from an FDD (.docx) or requirement (.md/.txt)")
    g.add_argument("document", help="e.g. requirements/FDD-001_payroll_run.docx")
    g.add_argument("--prompt", help="instructions file (default: the skill's references/instructions.md)")
    g.add_argument("--no-kb", action="store_true", help="do not add knowledge base context")
    g.add_argument("--kb-k", type=int, default=8, help="knowledge chunks per FDD part (default 8)")
    g.add_argument("--instructions", default="", help='extra instructions, e.g. "only section 4, focus on negative cases"')
    g.add_argument("--id", dest="doc_id", help="requirement id to use in case ids (default: from the file name)")

    for name, help_text in [("cases", "Show cases and review status"), ("search", "Step 2: search existing tests"),
                            ("data", "Step 3: build test data"), ("build", "Step 4a: AI writes tests for new cases"),
                            ("prepare", "Steps 2-4a: search + data + build"), ("report", "Step 5: traceability report")]:
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("req_id")

    for name, help_text in [("approve", "Approve cases"), ("reject", "Reject cases"),
                            ("approve-tests", "Approve generated test files so pytest runs them")]:
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("req_id")
        sp.add_argument("ids", nargs="*")
        sp.add_argument("--all", action="store_true")

    kb = sub.add_parser("kb", help="Knowledge base: build or search")
    kb.add_argument("action", choices=["build", "search"])
    kb.add_argument("query", nargs="?", default="")
    kb.add_argument("--k", type=int, default=8)

    rd = sub.add_parser("read-doc", help="Print an FDD (.docx/.md/.txt) as text with headings and tables")
    rd.add_argument("document")

    sc = sub.add_parser("save-cases", help="Validate and save cases written in Claude Code (skill step 5)")
    sc.add_argument("json_file")
    sc.add_argument("--source", required=True, help="the FDD the cases come from")
    sc.add_argument("--id", dest="doc_id")

    x = sub.add_parser("export-xls", help="Export cases to Excel: test cases + traceability matrix")
    x.add_argument("req_id")

    rx = sub.add_parser("run-excel", help="Pick repo tests that match the cases in an Excel, run them, write results back")
    rx.add_argument("xlsx")
    rx.add_argument("--select-only", action="store_true", help="only show which tests would run")
    rx.add_argument("--headed", action="store_true")
    rx.add_argument("--slowmo", type=int, default=0, help="ms delay per action (demo)")
    rx.add_argument("--threshold", type=float)

    r = sub.add_parser("run", help="Steps 4b-5: run the tests and write the report")
    r.add_argument("req_id")
    r.add_argument("--headed", action="store_true", help="show the browser")

    a = p.parse_args()
    req = getattr(a, "req_id", "").upper()
    if a.cmd == "generate":
        cases.generate(a.document, a.prompt, a.instructions, a.doc_id, use_kb=not a.no_kb, kb_k=a.kb_k)
    elif a.cmd == "kb":
        index = knowledge.build(force=a.action == "build")
        print(knowledge.summary(index))
        if a.action == "search":
            for c in knowledge.search(a.query, k=a.k):
                print()
                print(f"[{c['kind']}] {c['id']}  (score {c['score']})")
                print(c["text"][:600])
    elif a.cmd == "read-doc":
        print(read_document(a.document))
    elif a.cmd == "run-excel":
        excel_runner.run(a.xlsx, a.select_only, a.headed, a.slowmo, a.threshold)
    elif a.cmd == "export-xls":
        excel.export(req)
    elif a.cmd == "save-cases":
        cases.save_from_json(a.json_file, a.source, a.doc_id)
    elif a.cmd == "cases":
        cases.show(req)
    elif a.cmd in ("approve", "reject"):
        if not a.ids and not a.all:
            p.error("give case ids or --all")
        cases.set_review(req, a.ids, "approved" if a.cmd == "approve" else "rejected", a.all)
    elif a.cmd == "search":
        search.run(req)
    elif a.cmd == "data":
        data.run(req)
    elif a.cmd == "build":
        build.run(req)
    elif a.cmd == "prepare":
        print("Step 2 - search existing tests");  search.run(req)
        print("\nStep 3 - test data");            data.run(req)
        print("\nStep 4a - write tests for new cases"); build.run(req)
        print(f"\nReview tests/generated/, then: python -m ai_pipeline approve-tests {req} --all")
    elif a.cmd == "approve-tests":
        if not a.ids and not a.all:
            p.error("give case ids or --all")
        build.approve_tests(req, a.ids, a.all)
    elif a.cmd == "run":
        runner.run(req, a.headed)
        report.run(req)
    elif a.cmd == "report":
        report.run(req)


if __name__ == "__main__":
    main()
