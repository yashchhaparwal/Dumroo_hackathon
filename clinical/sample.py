"""A small made-up data folder, plus deliberately bad rows to break the pipeline with."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

COLUMNS = {
    "patients": "Id BIRTHDATE DEATHDATE SSN DRIVERS PASSPORT FIRST LAST MAIDEN GENDER ADDRESS CITY ZIP".split(),
    "conditions": "START STOP PATIENT ENCOUNTER CODE DESCRIPTION".split(),
    "medications": "START STOP PATIENT ENCOUNTER CODE DESCRIPTION".split(),
    "observations": "DATE PATIENT ENCOUNTER CODE DESCRIPTION VALUE UNITS TYPE".split(),
}
METFORMIN = "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet"


def patient_id(n: int) -> str:
    return f"00000000-0000-4000-8000-{n:012d}"


def person(n, born="1960-05-01", died=""):
    return [patient_id(n), born, died, f"999-00-{n:04d}", f"S{n:08d}", f"X{n:08d}X",
            f"Test{n}", f"Person{n}", "", "F" if n % 2 else "M", f"{n} Sample Street", "Testville", "00000"]


def diagnosis(n, start="2010-01-01", code="44054006", name="Diabetes"):
    return [start, "", patient_id(n), f"enc-{n}-c", code, name]


def drug(n, start="2010-06-01T09:00:00Z", stop="", name=METFORMIN):
    return [start, stop, patient_id(n), f"enc-{n}-m", "860975", name]


def hba1c(n, value="6.5", unit="%", date="2011-01-01T09:00:00Z"):
    return [date, patient_id(n), f"enc-{n}-o", "4548-4", "Hemoglobin A1c", value, unit, "numeric"]


def baseline(size=20) -> dict[str, list]:
    """`size` adults who all match the research question."""
    people = range(1, size + 1)
    return {
        "patients": [person(n) for n in people],
        "conditions": [diagnosis(n) for n in people],
        "medications": [drug(n) for n in people],
        "observations": [hba1c(n) for n in people],
    }


def write(folder: Path, tables: dict[str, list]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with (folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(COLUMNS[name])
            writer.writerows(rows)
    return folder


OTHER_DRUGS = ["lisinopril 10 MG Oral Tablet", "Simvastatin 20 MG Oral Tablet", "Amlodipine 5 MG Oral Tablet"]
OTHER_DIAGNOSES = [("59621000", "Hypertension"), ("15777000", "Prediabetes"), ("162864005", "Obesity")]


def population(size=600, seed=2026) -> dict[str, list]:
    """A varied made-up population for the public demo site, with the bad inputs mixed in."""
    rng = random.Random(seed)

    def day(first, last):
        return date(first, 1, 1) + timedelta(days=rng.randrange((last - first) * 365))

    tables = {name: [] for name in COLUMNS}
    # Patient 1 keeps the default birth date, which the "before birth" bad input relies on.
    tables["patients"] = [person(1), *(person(n, str(day(1935, 1990))) for n in range(2, size + 1))]
    for n in range(1, size + 1):
        for code, name in OTHER_DIAGNOSES:
            if rng.random() < 0.3:
                tables["conditions"].append(diagnosis(n, str(day(2009, 2020)), code, name))
        for name in OTHER_DRUGS:
            if rng.random() < 0.3:
                tables["medications"].append(drug(n, f"{day(2009, 2020)}T09:00:00Z", name=name))
        diabetic = n % 3 == 0
        started = day(2010, 2015)
        if diabetic:
            tables["conditions"].append(diagnosis(n, str(started - timedelta(days=90))))
            tables["medications"].append(drug(n, f"{started}T09:00:00Z"))
        for _ in range(3):
            taken = started + timedelta(days=rng.randrange(-300, 1500))
            value = rng.uniform(5.9, 8.8) if diabetic and rng.random() < 0.4 else rng.uniform(4.6, 5.6)
            tables["observations"].append(hba1c(n, f"{value:.1f}", date=f"{taken}T09:00:00Z"))
        if n in (3, 6, 9, 12):  # exactly on the 5.7 line, for the "comparing two counts" example
            tables["observations"][-3:] = [hba1c(n, "5.7", date=f"{started + timedelta(days=200)}T09:00:00Z")]
    tables["observations"].append(hba1c(15, "9.9", date="2016-01-01T09:00:00Z"))  # the one to single out
    for _, file, row, _ in bad_inputs():
        # Copies of patient 1's own rows are already covered by the "sent twice" case.
        tables[file] += [row, row] if row == hba1c(1) else [row]
    return tables


def bad_inputs() -> list[tuple[str, str, list, str]]:
    """(what is wrong, file, bad row, expected reason). Every row must be refused."""
    text = [*hba1c(1)[:3], "4548-4", "Hemoglobin A1c", "high", "%", "numeric"]
    return [
        ("HbA1c of 48 labelled % (really mmol/mol)", "observations", hba1c(1, "48"), "implausible_value"),
        ("HbA1c in a unit it is never measured in", "observations", hba1c(1, "6.5", "kg"), "unconvertible_unit"),
        ("HbA1c with no unit", "observations", hba1c(1, "6.5", ""), "missing_unit"),
        ("HbA1c of 'high'", "observations", text, "not_a_number"),
        ("Diagnosis on 30 February", "conditions", diagnosis(1, "2015-02-30"), "invalid_date"),
        ("Diagnosis before the patient was born", "conditions", diagnosis(1, "1950-01-01"), "before_birth"),
        ("Lab test in the year 2999", "observations", hba1c(1, date="2999-01-01T00:00:00Z"), "future_date"),
        ("Prescription for an unknown patient", "medications", drug(9999), "unknown_patient"),
        ("Lab test with no patient ID", "observations",
         ["2011-01-01T09:00:00Z", "", "enc", "4548-4", "Hemoglobin A1c", "9", "%", "numeric"],
         "missing_patient_id"),
        ("The same lab row sent twice", "observations", hba1c(1), "exact_duplicate"),
        ("Second person using an existing patient ID", "patients",
         [patient_id(1), *person(500)[1:]], "conflicting_patient_id"),
        ("Line with columns missing", "conditions", ["2015-01-01", "", patient_id(1)], "malformed_line"),
    ]
