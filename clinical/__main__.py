"""Command line: run, query, serve and demo."""
import argparse
import json
import sys
import tempfile
from pathlib import Path

import duckdb

from . import pipeline, query, sample, verify
from .ingest import InputError
from .privacy import PrivacyError

ROOT = Path(__file__).resolve().parent.parent
RESEARCH_QUESTION = ROOT / "queries" / "research_question.json"


def ask(database: Path, question: query.Query) -> dict:
    con = duckdb.connect(str(database), read_only=True)
    try:
        return query.count(con, question)
    finally:
        con.close()


def load_question(path: Path) -> query.Query:
    return query.Query.model_validate_json(path.read_text(encoding="utf-8"))


def print_report(report):
    print(f"\n{'File':<14}{'Rows in':>12}{'Kept':>12}{'Removed':>10}")
    for name, f in report["files"].items():
        print(f"{name:<14}{f['rows_in']:>12,}{f['kept']:>12,}{f['removed']:>10,}")
    print("\nRows removed (each one is in the audit_log table)")
    for r in report["removed"] or [{"file": "none", "rows": 0, "meaning": ""}]:
        print(f"  {r['file']:<14}{r['rows']:>10,}  {r['meaning']}")
    print("\nRows changed or flagged, but kept")
    for r in report["changed_or_flagged"]:
        print(f"  {r['file']:<14}{r['rows']:>10,}  {r['rule']}")
    p = report["privacy"]
    print(f"\nPrivacy check: {p['text_columns_checked']} text columns searched, "
          f"{p['identifiers_found']} identifiers found. Dates shifted: {p['dates_shifted']}")


def print_answer(result):
    if result["refused"]:
        print(f"  REFUSED: {result['reason']}")
        return
    print(f"  Answer: {result['count']} patients")
    print("  How we got there:")
    for step in result["receipt"]["filters"]:
        print(f"    {step['patients_left']!s:>20}  {step['filter']}")
    print("  Cleaning that touched these records:")
    for line in result["receipt"]["cleaning"]:
        print(f"    {line['rows']!s:>20}  {line['records']}: {line['rule']}")


def cmd_run(args):
    print_report(pipeline.run(args.data, args.out, args.key_file, not args.no_date_shift))
    print("\nResearch question: adults with type 2 diabetes and HbA1c above 5.7% after starting metformin")
    print_answer(ask(args.out, load_question(RESEARCH_QUESTION)))
    print(f"\nDataset: {args.out}")


def cmd_query(args):
    print(json.dumps(ask(args.db, load_question(args.file)), indent=2))


def cmd_verify(args):
    ours, independent = ask(args.db, load_question(RESEARCH_QUESTION)), verify.answer(args.data)
    # The second method has no small-group rule of its own, so apply it here.
    agree = ours["refused"] if independent < query.MIN_GROUP else ours["count"] == independent
    print("MATCH" if agree else "MISMATCH",
          "- both methods give", "a refused count" if ours["refused"] and agree else ours["count"])
    return 0 if agree else 1


def cmd_serve(args):
    import uvicorn
    from .api import create_app
    uvicorn.run(create_app(args.db), host="127.0.0.1", port=args.port)


def cmd_sample(args):
    sample.write(args.out, sample.population())
    print(f"Made-up patients written to {args.out}")


def cmd_demo(_args):
    """Break the pipeline on purpose, using made-up patients in a temporary folder."""
    failed = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        tables, cases = sample.baseline(), sample.bad_inputs()
        for _, file, row, _ in cases:
            tables[file].append(row)
        tables["observations"] += [
            sample.hba1c(2, "48", "mmol/mol", "2012-01-01T09:00:00Z"),
            sample.hba1c(3, "9.9", "%", "2012-01-01T09:00:00Z"),  # the target of the last query
        ]
        db = tmp / "out" / "demo.duckdb"
        report = pipeline.run(sample.write(tmp / "data", tables), db, tmp / "key")
        logged = {(r["file"], r["reason"]): r["rows"] for r in report["removed"]}
        print("20 made-up patients all match the research question. Then we add bad inputs.\n")
        for what, file, _, reason in cases:
            ok = logged.get((file, reason)) == 1
            failed += not ok
            print(f"  {'REJECTED' if ok else 'MISSED':<10}{what:<46}{reason.replace('_', ' ')}")
        con = duckdb.connect(str(db), read_only=True)
        converted = con.execute("SELECT count(*) FROM observations "
                                "WHERE value_number = 6.5 AND unit = '%'").fetchone()[0]
        con.close()
        ok = converted == 21  # 20 original results plus the converted one
        failed += not ok
        print(f"  {'CONVERTED' if ok else 'MISSED':<10}{'HbA1c of 48 labelled mmol/mol':<46}stored as 6.5 %")

        print("\nThe answer is still 20:")
        result = ask(db, load_question(RESEARCH_QUESTION))
        failed += result["count"] != 20
        print_answer(result)
        print("\nQuery built to single out one patient (the only HbA1c above 9):")
        single = query.Query(criteria=[query.Criterion(type="lab", code="4548-4", op=">", value=9)])
        result = ask(db, single)
        failed += not result["refused"]
        print_answer(result)
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(prog="python -m clinical", description="Mini clinical data platform")
    commands = parser.add_subparsers(required=True)
    default_db = ROOT / "build" / "clinical.duckdb"

    def command(name, function, text):
        sub = commands.add_parser(name, help=text)
        sub.set_defaults(function=function)
        return sub

    run = command("run", cmd_run, "build the private dataset and answer the research question")
    run.add_argument("--data", type=Path, required=True, help="folder holding the four CSV files")
    run.add_argument("--out", type=Path, default=default_db)
    run.add_argument("--key-file", type=Path, default=ROOT / ".secrets" / "pseudonym.key")
    run.add_argument("--no-date-shift", action="store_true", help="keep true dates (for checking only)")
    ask_ = command("query", cmd_query, "answer a question stored as JSON")
    ask_.add_argument("file", type=Path)
    ask_.add_argument("--db", type=Path, default=default_db)
    check = command("verify", cmd_verify, "recompute the research answer from the raw files")
    check.add_argument("--data", type=Path, required=True)
    check.add_argument("--db", type=Path, default=default_db)
    serve = command("serve", cmd_serve, "start the web page and API on this computer")
    serve.add_argument("--db", type=Path, default=default_db)
    serve.add_argument("--port", type=int, default=8000)
    made_up = command("sample", cmd_sample, "write a folder of made-up patients")
    made_up.add_argument("--out", type=Path, required=True)
    command("demo", cmd_demo, "show how bad inputs are handled")

    args = parser.parse_args()
    try:
        return args.function(args) or 0
    except (InputError, PrivacyError, query.QueryError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
