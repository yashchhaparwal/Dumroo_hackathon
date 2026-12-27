"""Each test builds a small folder, runs the real pipeline on it, and checks the result."""
import base64
import random
import re
import zlib
from datetime import date, timedelta

import duckdb
import pytest
from fastapi.testclient import TestClient

from clinical import pipeline, query, sample, verify, visitor
from clinical.__main__ import RESEARCH_QUESTION, ask, load_question
from clinical.api import create_app
from clinical.drugs import generic_name
from clinical.history import History
from clinical.ingest import InputError
from clinical.privacy import PrivacyError

QUESTION = load_question(RESEARCH_QUESTION)
HIDDEN = "hidden: small group"


@pytest.fixture
def build(tmp_path):
    def _build(tables, name="run", **options):
        db = tmp_path / name / "out.duckdb"
        report = pipeline.run(sample.write(tmp_path / name / "data", tables), db, tmp_path / "key", **options)
        return db, report
    return _build


def rows(db, sql):
    con = duckdb.connect(str(db), read_only=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def reasons(report):
    return {(r["file"], r["reason"]): r["rows"] for r in report["removed"]}


# --- the research question ---

def test_boundaries_of_the_research_question(build):
    """Ten clear matches, plus near misses that must not count."""
    t = sample.baseline(10)
    near_misses = {
        11: dict(lab=sample.hba1c(11, "5.7")),                                 # not above 5.7
        12: dict(lab=sample.hba1c(12, date="2010-06-01T23:59:59Z")),           # same day as metformin
        13: dict(lab=sample.hba1c(13, date="2010-05-31T09:00:00Z")),           # day before
        14: dict(who=sample.person(14, "1992-06-02")),                         # 18 the next day
        15: dict(dx=sample.diagnosis(15, code="15777000", name="Prediabetes")),
        16: dict(med=sample.drug(16, name="lisinopril 10 MG Oral Tablet")),
    }
    for n, change in near_misses.items():
        t["patients"].append(change.get("who", sample.person(n)))
        t["conditions"].append(change.get("dx", sample.diagnosis(n)))
        t["medications"].append(change.get("med", sample.drug(n)))
        t["observations"].append(change.get("lab", sample.hba1c(n)))
    assert ask(build(t, "misses")[0], QUESTION)["count"] == 10

    # 18 today counts, a diagnosis from any date counts, and so does 5.8.
    t["patients"].append(sample.person(17, "1992-06-01"))
    t["conditions"].append(sample.diagnosis(17, "2019-01-01"))
    t["medications"].append(sample.drug(17))
    t["observations"].append(sample.hba1c(17, "5.8", date="2010-06-02T00:00:00Z"))
    assert ask(build(t, "hit")[0], QUESTION)["count"] == 11


def test_first_metformin_date_is_the_earliest_and_includes_combinations(build):
    t = sample.baseline(12)
    t["medications"].append(sample.drug(1, "2012-01-01T09:00:00Z"))  # a later refill changes nothing
    t["medications"][1] = sample.drug(2, name="Metformin hydrochloride 500 MG / sitagliptin 50 MG Oral Tablet")
    assert ask(build(t)[0], QUESTION)["count"] == 12


@pytest.mark.parametrize("seed", range(4))
def test_random_folders_agree_with_the_independent_method_with_and_without_shift(build, seed):
    rng = random.Random(seed)
    def day(first, last):
        return str(date(first, 1, 1) + timedelta(days=rng.randrange((last - first) * 365)))
    t = {name: [] for name in sample.COLUMNS}
    for n in range(1, 151):
        t["patients"].append(sample.person(n, rng.choice([day(1950, 2000), "1992-02-29"])))
        if rng.random() < 0.8:
            t["conditions"].append(sample.diagnosis(n, day(2001, 2020)))
        for _ in range(rng.randrange(3)):
            t["medications"].append(sample.drug(n, day(2008, 2014) + "T09:00:00Z"))
        for _ in range(rng.randrange(4)):
            t["observations"].append(sample.hba1c(n, str(rng.choice([5.6, 5.7, 5.8])), date=day(2008, 2016) + "T09:00:00Z"))
    shifted, _ = build(t, "shifted")
    plain, _ = build(t, "plain", shift_dates=False)
    expected = verify.answer(shifted.parent / "data")
    assert expected >= 10
    assert ask(shifted, QUESTION)["count"] == ask(plain, QUESTION)["count"] == expected


# --- cleaning ---

@pytest.mark.parametrize("what,file,row,reason", sample.bad_inputs(), ids=lambda v: v if isinstance(v, str) else "")
def test_bad_input_is_logged_and_does_not_change_the_answer(build, what, file, row, reason):
    t = sample.baseline()
    t[file].append(row)
    db, report = build(t)
    assert reasons(report) == {(file, reason): 1}
    assert ask(db, QUESTION)["count"] == 20


def lab(n, code, value, unit):
    return ["2011-01-01T09:00:00Z", sample.patient_id(n), "enc", code, "test", value, unit, "numeric"]


@pytest.mark.parametrize("code,value,unit,stored,stored_unit", [
    ("4548-4", "39", "mmol/mol", 5.7, "%"),
    ("2885-2", "68.6", "g/dL", 6.86, "g/dL"),
    ("2885-2", "6.9", "g/dL", 6.9, "g/dL"),
    ("10834-0", "2.7", "g/L", 2.7, "g/dL"),
    ("10834-0", "27", "g/L", 2.7, "g/dL"),
    ("33914-3", "71", "mL/min", 71, "mL/min/{1.73_m2}"),
    ("1742-6", "104.6", "[iU]/L", 104.6, "U/L"),
])
def test_units(build, code, value, unit, stored, stored_unit):
    t = sample.baseline()
    t["observations"] = [lab(1, code, value, unit)]
    db, _ = build(t)
    assert rows(db, "SELECT value_number, unit FROM observations") == [(stored, stored_unit)]


def test_bad_stop_date_is_blanked_but_the_prescription_is_kept(build):
    t = sample.baseline()
    t["medications"][0] = sample.drug(1, stop="2009-01-01T09:00:00Z")
    db, report = build(t)
    assert rows(db, "SELECT count(*) FROM medications WHERE stop_date IS NULL") == [(20,)]
    assert {"file": "medications", "rule": "stop date invalid or before start: blanked", "rows": 1} \
        in report["changed_or_flagged"]


def test_blank_drug_name_is_recovered_from_its_code(build):
    t = sample.baseline()
    t["medications"][0] = sample.drug(1, name="")
    assert ask(build(t)[0], QUESTION)["count"] == 20


def test_people_sharing_an_ssn_are_not_merged(build):
    t = sample.baseline()
    t["patients"][1][3] = t["patients"][0][3]
    assert rows(build(t)[0], "SELECT count(*), count(DISTINCT ssn_id) FROM patients") == [(20, 19)]


@pytest.mark.parametrize("description,expected", [
    (sample.METFORMIN, "metformin"),
    ("Camila 28 Day Pack", "norethindrone"),
    ("Insulin Lispro 100 UNT/ML Injectable Solution [Humalog]", "insulin lispro"),
    ("Acetaminophen/Hydrocodone", "acetaminophen / hydrocodone"),
    ("Acetaminophen 325 MG / oxyCODONE Hydrochloride 5 MG Oral Tablet", "acetaminophen / oxycodone"),
    ("NDA020503 200 ACTUAT Albuterol 0.09 MG/ACTUAT Metered Dose Inhaler", "albuterol"),
    ("Carbamazepine[Tegretol]", "carbamazepine"),
])
def test_generic_names(description, expected):
    assert generic_name(description) == expected


def test_missing_file_or_column_stops_the_run(build, tmp_path):
    with pytest.raises(InputError):
        pipeline.run(tmp_path, tmp_path / "x.duckdb", tmp_path / "key")


def test_empty_event_files_are_fine(build):
    t = {**sample.baseline(), "conditions": [], "medications": [], "observations": []}
    assert ask(build(t)[0], QUESTION)["refused"]


# --- privacy ---

def test_no_source_identifier_appears_anywhere_in_the_output(build):
    t = sample.baseline()
    db, _ = build(t)
    dump = " ".join(str(rows(db, f"SELECT * FROM {name}")) for (name,) in rows(db, "SHOW TABLES"))
    for p in t["patients"]:
        for secret in (p[0], *p[3:8], p[10]):
            assert secret not in dump


def test_made_up_ids_are_stable_and_depend_on_the_key(build, tmp_path):
    t, ids = sample.baseline(), "SELECT patient_id FROM patients"
    first, second = rows(build(t, "a")[0], ids), rows(build(t, "b")[0], ids)
    (tmp_path / "key").write_text("f" * 64)
    assert first == second != rows(build(t, "c")[0], ids)


def test_dates_move_together_for_one_patient(build):
    t = sample.baseline()
    gap = """SELECT DISTINCT o.observed_date - m.start_date, m.start_date - c.start_date,
             c.start_date - p.birth_date FROM patients p JOIN conditions c USING (patient_id)
             JOIN medications m USING (patient_id) JOIN observations o USING (patient_id)"""
    shifted, plain = build(t, "s")[0], build(t, "p", shift_dates=False)[0]
    assert rows(shifted, gap) == rows(plain, gap)
    assert rows(shifted, "SELECT count(*) FROM medications WHERE start_date = '2010-06-01'") == [(0,)]


def test_a_name_typed_into_a_result_is_withheld(build):
    t = sample.baseline()
    t["observations"].append(["2011-01-01T09:00:00Z", sample.patient_id(1), "enc", "75325-1", "Symptom",
                              "Test1 Person1 reports pain", "", "text"])
    assert rows(build(t)[0], "SELECT value_text FROM observations WHERE code = '75325-1'") \
        == [("[withheld: rare text]",)]


def test_an_identifier_in_a_code_blocks_the_release(build, tmp_path):
    t = sample.baseline()
    t["conditions"].append(sample.diagnosis(1, code="999-00-0001"))
    with pytest.raises(PrivacyError):
        build(t, "leak")
    assert not list((tmp_path / "leak").glob("out.duckdb*"))


# --- queries ---

def test_small_groups_get_one_identical_refusal(build):
    db, _ = build(sample.baseline(9))
    nine = ask(db, QUESTION)
    none = ask(db, query.Query(criteria=[query.Criterion(type="drug", code="aspirin")]))
    assert nine == none and nine["refused"] and nine["count"] is None


def first(n):
    """A group holding the first n patients."""
    return (1 << n) - 1


@pytest.mark.parametrize("sizes,shown", [
    ([215, 215, 66], [215, 215, 66]),
    ([100, 97, 50], [100, HIDDEN, 50]),  # 100 to 97 would expose 3 people
    ([53, 50], [HIDDEN, 50]),
])
def test_receipt_hides_steps_that_reveal_a_small_group(sizes, shown):
    history = History()
    assert history.release(first(sizes[-1]))
    lines = query._receipt(["step"] * len(sizes), [first(n) for n in sizes], history)
    assert [line["patients_left"] for line in lines] == shown


def test_history_compares_people_not_just_totals():
    history = History()
    assert history.release(first(50))
    assert not history.release(first(50) << 1)  # the same total, but one person swapped
    assert not history.release(first(41)) and history.release(first(40))
    assert history.release(first(50))  # asking the same thing again is always fine


def test_api_refuses_a_question_that_exposes_people_beside_an_earlier_answer(build):
    t = sample.baseline(30)
    for n in (29, 30):
        t["observations"][n - 1] = sample.hba1c(n, "5.7")
    db, _ = build(t)
    client = TestClient(create_app(db))
    at_or_above = QUESTION.model_copy(deep=True)
    at_or_above.criteria[1].op = ">="
    ask_api = lambda q: client.post("/api/count", json=q.model_dump()).json()
    assert ask_api(QUESTION)["count"] == 28
    refused = ask_api(at_or_above)  # 30, which would show that 2 people are at exactly 5.7
    assert refused == {"refused": True, "count": None, "reason": query.REFUSAL}
    assert ask_api(QUESTION)["count"] == 28
    assert ask(db, at_or_above)["count"] == 30  # nothing to compare with, so it is safe alone


def test_web_page_and_its_data(build):
    client = TestClient(create_app(build(sample.baseline())[0]))
    page = client.get("/").text
    script = re.search(r'src="(/assets/[^"]+\.js)"', page).group(1)
    assert "javascript" in client.get(script).headers["content-type"]
    assert client.get("/api/report").json()["files"]["patients"]["kept"] == 20
    assert client.get("/api/concepts", params={"kind": "lab", "search": "HbA1c"}).json()[0]["unit"] == "%"


def test_demo_site_shows_every_example(build):
    """The examples on the page must work on the made-up population that the public site uses."""
    db, report = build(sample.population())
    assert report["files"]["patients"]["kept"] == 600
    assert {reason for _, _, _, reason in sample.bad_inputs()} == {r["reason"] for r in report["removed"]}
    first_copy, second_copy = create_app(db, demo=True), create_app(db, demo=True)
    one, two = TestClient(first_copy), TestClient(second_copy)
    assert one.get("/api/report").json()["demo"] is True

    def ask_on(client, q):
        return client.post("/api/count", json=q.model_dump()).json()
    at_or_above = QUESTION.model_copy(deep=True)
    at_or_above.criteria[1].op = ">="
    single = query.Query(criteria=[query.Criterion(type="lab", code="4548-4", op=">", value=9.5)])
    answer = ask_on(one, QUESTION)
    assert all(isinstance(step["patients_left"], int) for step in answer["receipt"]["filters"])
    assert ask_on(two, at_or_above)["count"] == answer["count"] + 4  # a different visitor
    two.cookies = one.cookies  # the same visitor, served by another copy
    assert ask_on(two, at_or_above)["refused"] and ask_on(two, single)["refused"]


def test_visitor_cookie_survives_a_round_trip_and_ignores_rubbish():
    many = [QUESTION.model_copy(update={"min_age_at_index": n}) for n in range(50)]
    packed = visitor.pack(many)
    assert len(packed) < 3500 and visitor.unpack(packed) == many[-visitor.MAX_QUESTIONS:]
    bomb = base64.urlsafe_b64encode(zlib.compress(b"[" * 10_000_000)).decode()
    for bad in (None, "", "rubbish", "\u00e9", bomb, base64.urlsafe_b64encode(zlib.compress(b"[1]")).decode()):
        assert visitor.unpack(bad) == []


def test_api(build):
    client = TestClient(create_app(build(sample.baseline())[0]))
    assert client.post("/api/count", json=QUESTION.model_dump()).json()["count"] == 20
    assert client.get("/api/concepts", params={"kind": "drug", "search": "metf"}).json() \
        == [{"code": "metformin", "description": "metformin", "unit": None}]
    for bad in ({}, {"criteria": [{"type": "lab", "code": "4548-4", "op": ">"}]},
                {"criteria": [{"type": "lab", "code": "4548-4", "when": "after_index"}]},
                {"criteria": [{"type": "drug", "code": "x", "typo": 1}]},
                {"criteria": [{"type": "lab", "code": "x' OR 1=1 --", "op": "; DROP", "value": 1}]}):
        assert client.post("/api/count", json=bad).status_code == 422
