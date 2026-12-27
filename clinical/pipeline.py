"""Raw folder in, private dataset and report out."""
import json
import os
from pathlib import Path

import duckdb

from . import ingest, normalize, privacy
from .rules import REASONS

TABLES = ("patients", "conditions", "medications", "observations")


def run(data: Path, out: Path, key_file: Path, shift_dates: bool = True) -> dict:
    """Build the dataset at `out`. It appears only if every step and check succeeds."""
    key = privacy.load_key(key_file)
    out.parent.mkdir(parents=True, exist_ok=True)
    partial = out.with_name(out.name + ".partial")
    partial.unlink(missing_ok=True)
    con = duckdb.connect(":memory:")  # raw records are held in memory, never in a file of ours
    try:
        con.execute("SET temp_directory = ''")
        con.execute(f"ATTACH '{partial.as_posix().replace(chr(39), chr(39) * 2)}' AS store")
        con.execute("""CREATE TEMP TABLE audit_log
            (source_file VARCHAR, row_number BIGINT, counted_as VARCHAR, code VARCHAR, reason VARCHAR)""")
        con.execute("""CREATE TEMP TABLE changes
            (source_file VARCHAR, rule VARCHAR, code VARCHAR, n_rows BIGINT)""")
        seen = ingest.load(con, data)
        normalize.normalize(con)
        privacy.protect(con, key, shift_dates)
        columns_checked = privacy.check_for_leaks(con)
        report = _report(con, seen, columns_checked, shift_dates)
        con.execute("DETACH store")
    except BaseException:
        con.close()
        partial.unlink(missing_ok=True)
        raise
    con.close()
    os.replace(partial, out)
    out.with_name("report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def _report(con, seen, columns_checked, shift_dates):
    files = {}
    for table in TABLES:
        kept = con.execute(f"SELECT count(*) FROM store.{table}").fetchone()[0]
        removed = con.execute(
            "SELECT count(*) FROM audit_log WHERE source_file = ?", [table]).fetchone()[0]
        if kept + removed != seen[table]:
            raise RuntimeError(f"{table}: {seen[table]} rows in, {kept} kept, {removed} logged")
        files[table] = {"rows_in": seen[table], "kept": kept, "removed": removed}
    removed = con.execute(
        "SELECT source_file, reason, count(*) FROM audit_log GROUP BY ALL ORDER BY ALL").fetchall()
    changed = con.execute(
        "SELECT source_file, rule, sum(n_rows)::BIGINT FROM changes GROUP BY ALL ORDER BY ALL").fetchall()
    return {
        "files": files,
        "removed": [{"file": f, "reason": r, "meaning": REASONS[r], "rows": n} for f, r, n in removed],
        "changed_or_flagged": [{"file": f, "rule": r, "rows": n} for f, r, n in changed],
        "privacy": {"text_columns_checked": columns_checked, "identifiers_found": 0,
                    "dates_shifted": shift_dates},
    }
