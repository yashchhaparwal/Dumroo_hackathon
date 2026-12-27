"""Every clinical judgement in the pipeline lives here, as data rather than code."""

MIN_GROUP = 10  # smallest number of patients any output may describe
EARLIEST_BIRTH = "1900-01-01"

# Different spellings of the same unit. "null" is literal text in the source.
UNIT_ALIASES = {
    "[iU]/L": "U/L",
    "IU/L": "U/L",
    "ng/dl": "ng/dL",
    "K/uL": "10*3/uL",
    "null": None,
}

# The one unit we store for each of these tests. For any other test we use the
# most common unit in the folder and reject units we cannot convert.
CANONICAL_UNITS = {
    "4548-4": "%",
    "2885-2": "g/dL",
    "10834-0": "g/dL",
    "33914-3": "mL/min/{1.73_m2}",
    "2339-0": "mg/dL",
    "2345-7": "mg/dL",
    "38483-4": "mg/dL",
    "2160-0": "mg/dL",
    "2093-3": "mg/dL",
    "2085-9": "mg/dL",
    "18262-6": "mg/dL",
    "2571-8": "mg/dL",
}

# (code, unit as written, value from, value below, multiply, add, decimals, why)
# A row applies only when from <= value < below. The result is in the canonical unit.
_ANY = (float("-inf"), float("inf"))
CONVERSIONS = [
    ("4548-4", "mmol/mol", *_ANY, 0.09148, 2.152, 1, "HbA1c IFCC to NGSP %"),
    ("2885-2", "g/L", *_ANY, 0.1, 0, 2, "protein g/L to g/dL"),
    # Values are 6-10 or 50-80 with nothing between: the high group is g/L.
    ("2885-2", "g/dL", 15, float("inf"), 0.1, 0, 2, "protein mislabelled g/dL, really g/L"),
    # A globulin of 2-4 g/L is not survivable; 2-4 g/dL is normal.
    ("10834-0", "g/L", float("-inf"), 10, 1, 0, 2, "globulin mislabelled g/L, really g/dL"),
    ("10834-0", "g/L", 10, float("inf"), 0.1, 0, 2, "globulin g/L to g/dL"),
    # The test's own name says "/1.73 sq M", so only the label is short.
    ("33914-3", "mL/min", *_ANY, 1, 0, 1, "eGFR label completed"),
    ("2339-0", "mmol/L", *_ANY, 18.016, 0, 1, "glucose mmol/L to mg/dL"),
    ("2345-7", "mmol/L", *_ANY, 18.016, 0, 1, "glucose mmol/L to mg/dL"),
    ("38483-4", "umol/L", *_ANY, 1 / 88.42, 0, 2, "creatinine umol/L to mg/dL"),
    ("2160-0", "umol/L", *_ANY, 1 / 88.42, 0, 2, "creatinine umol/L to mg/dL"),
    ("2093-3", "mmol/L", *_ANY, 38.67, 0, 1, "cholesterol mmol/L to mg/dL"),
    ("2085-9", "mmol/L", *_ANY, 38.67, 0, 1, "cholesterol mmol/L to mg/dL"),
    ("18262-6", "mmol/L", *_ANY, 38.67, 0, 1, "cholesterol mmol/L to mg/dL"),
    ("2571-8", "mmol/L", *_ANY, 88.57, 0, 1, "triglycerides mmol/L to mg/dL"),
]

# Outside these limits (in the canonical unit) the number or its label is wrong.
PLAUSIBLE = {
    "4548-4": (2, 20),
    "2339-0": (10, 2000),
    "2345-7": (10, 2000),
}

REASONS = {
    "malformed_line": "line does not match the file's columns",
    "missing_patient_id": "patient ID is blank",
    "conflicting_patient_id": "patient ID already used by an earlier, different row",
    "unknown_patient": "patient ID is not in patients.csv",
    "missing_code": "clinical code is blank",
    "missing_date": "event date is blank",
    "invalid_date": "event date is not a real YYYY-MM-DD date",
    "future_date": "event date is in the future",
    "before_birth": "event is dated before the patient was born",
    "missing_value": "result is blank",
    "not_a_number": "numeric result is not a number",
    "missing_unit": "numeric result has no unit",
    "unconvertible_unit": "unit cannot be converted to this test's standard unit",
    "implausible_value": "value is impossible in its stated unit",
    "exact_duplicate": "every field matches an earlier row",
}
