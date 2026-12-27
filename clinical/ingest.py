"""Load the four CSVs as text, keeping a row number and logging unreadable lines."""
import csv
from pathlib import Path

REQUIRED = {
    "patients": "Id BIRTHDATE DEATHDATE SSN DRIVERS PASSPORT FIRST LAST MAIDEN GENDER ADDRESS CITY ZIP",
    "conditions": "START STOP PATIENT ENCOUNTER CODE DESCRIPTION",
    "medications": "START STOP PATIENT ENCOUNTER CODE DESCRIPTION",
    "observations": "DATE PATIENT ENCOUNTER CODE DESCRIPTION VALUE UNITS TYPE",
}


class InputError(Exception):
    """The folder cannot be processed at all."""


def _header(path: Path, required: list[str]) -> list[str]:
    if not path.is_file():
        raise InputError(f"{path.name} is missing from {path.parent}")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        header = next(csv.reader(handle), [])
    missing = [name for name in required if name not in header]
    if missing:
        raise InputError(f"{path.name} has no column: {', '.join(missing)}")
    return header


def load(con, folder: Path) -> dict[str, int]:
    """Create raw_<table> for each file. Returns data rows seen, readable or not."""
    seen = {}
    for table, required in REQUIRED.items():
        path = folder / f"{table}.csv"
        header = _header(path, required.split())
        columns = ", ".join(f"'{name}': 'VARCHAR'" for name in header)
        tidy = ", ".join(f"nullif(trim(\"{name}\"), '') AS \"{name}\"" for name in header)
        con.execute(
            f"""CREATE TEMP TABLE raw_{table} AS
            SELECT row_number() OVER () AS source_row, {tidy}
            FROM read_csv(?, auto_detect=false, header=true, delim=',', quote='"', escape='"',
                          columns={{{columns}}}, store_rejects=true,
                          rejects_table='bad_{table}', rejects_scan='scan_{table}')""",
            [str(path)],
        )
        # Only the line number is logged: the line itself may hold a name or SSN.
        con.execute(
            f"""INSERT INTO audit_log
            SELECT DISTINCT '{table}', line, 'file line', NULL, 'malformed_line' FROM bad_{table}"""
        )
        seen[table] = con.execute(
            f"SELECT (SELECT count(*) FROM raw_{table}) + (SELECT count(DISTINCT line) FROM bad_{table})"
        ).fetchone()[0]
    return seen
