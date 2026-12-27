"""Answer the research question a second way: plain Python over the raw CSVs.

Shares no code with the pipeline, so agreement between the two means something.
It assumes HbA1c is already in %, which holds for the supplied data.
"""
import csv
from pathlib import Path


def _rows(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        yield from csv.DictReader(handle)


def answer(folder: Path) -> int:
    born = {p["Id"]: p["BIRTHDATE"] for p in _rows(folder / "patients.csv")}
    diabetic = {c["PATIENT"] for c in _rows(folder / "conditions.csv") if c["CODE"] == "44054006"}
    started = {}
    for m in _rows(folder / "medications.csv"):
        if "metformin" in m["DESCRIPTION"].lower():
            day = m["START"][:10]
            started[m["PATIENT"]] = min(day, started.get(m["PATIENT"], day))

    def adult(patient):
        birth, start = born[patient], started[patient]
        return f"{int(birth[:4]) + 18}{birth[4:]}" <= start  # ISO dates sort as text

    eligible = {p for p in started if p in diabetic and p in born and adult(p)}
    return len({o["PATIENT"] for o in _rows(folder / "observations.csv")
                if o["CODE"] == "4548-4" and o["PATIENT"] in eligible
                and float(o["VALUE"]) > 5.7 and o["DATE"][:10] > started[o["PATIENT"]]})
