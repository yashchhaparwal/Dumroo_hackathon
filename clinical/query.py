"""Count patients. Nothing here can return a record, or a group smaller than MIN_GROUP."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .history import History
from .rules import MIN_GROUP

REFUSAL = (f"This count, or its difference from an earlier answer, covers fewer than {MIN_GROUP} "
           "patients, so it is not released.")

When = Literal["any", "before_index", "on_or_after_index", "after_index"]
_WHEN = {
    "any": "true",
    "before_index": "{day} < i.index_date",
    "on_or_after_index": "{day} >= i.index_date",
    "after_index": "{day} > i.index_date",
}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a misspelt filter must fail, not be ignored


class Index(_Strict):
    """The first time a patient had this drug or diagnosis."""
    type: Literal["drug", "diagnosis"]
    code: str = Field(description="Generic drug name, or SNOMED code")


class Criterion(_Strict):
    type: Literal["drug", "diagnosis", "lab"]
    code: str = Field(description="Generic drug name, SNOMED code or LOINC code")
    op: Literal[">", ">=", "<", "<="] | None = None
    value: float | None = Field(None, allow_inf_nan=False)
    when: When = "any"


class Query(_Strict):
    index: Index | None = None
    min_age_at_index: int | None = Field(None, ge=0, le=90)
    max_age_at_index: int | None = Field(None, ge=0, le=90)
    criteria: list[Criterion] = Field(default_factory=list, max_length=10)


# Everyday names that the source descriptions do not use.
SYNONYMS = {"hba1c": "hemoglobin a1c", "a1c": "hemoglobin a1c", "type 2 diabetes": "diabetes"}


class QueryError(ValueError):
    """The question does not make sense as asked."""


_EVENTS = {
    # A combination product counts for each of its ingredients.
    "drug": ("medications", "start_date", "list_contains(string_split(e.generic_name, ' / '), lower(?))"),
    "diagnosis": ("conditions", "start_date", "e.code = ?"),
    "lab": ("observations", "observed_date", "e.code = ?"),
}


def _validate(q: Query):
    if not q.index and not q.criteria:
        raise QueryError("ask for at least one diagnosis, drug or lab test")
    if not q.index and (q.min_age_at_index is not None or q.max_age_at_index is not None
                        or any(c.when != "any" for c in q.criteria)):
        raise QueryError("ages and before/after need an index event")
    for c in q.criteria:
        if (c.op is None) != (c.value is None):
            raise QueryError("a lab comparison needs both op and value")
        if c.op and c.type != "lab":
            raise QueryError("only lab tests can be compared with a value")


def _steps(q: Query) -> list[tuple[str, str, list]]:
    """(label, SQL condition, parameters) for each filter, in order."""
    steps = []
    if q.index:
        steps.append((f"has {q.index.type} {q.index.code}", "i.index_date IS NOT NULL", []))
    if q.min_age_at_index is not None:
        steps.append((f"aged {q.min_age_at_index} or over at index", "i.age >= ?", [q.min_age_at_index]))
    if q.max_age_at_index is not None:
        steps.append((f"aged {q.max_age_at_index} or under at index", "i.age <= ?", [q.max_age_at_index]))
    for c in q.criteria:
        table, day, match = _EVENTS[c.type]
        params, compare = [c.code], ""
        if c.op:
            compare = f" AND e.value_number {c.op} ?"  # op is one of four literals
            params.append(c.value)
        label = " ".join(str(x) for x in ("has", c.type, c.code, c.op, c.value) if x is not None)
        if c.when != "any":
            label += f" ({c.when.replace('_', ' ')})"
        steps.append((label, f"EXISTS (FROM {table} e WHERE e.patient_id = p.patient_id AND {match}"
                             f"{compare} AND {_WHEN[c.when].format(day='e.' + day)})", params))
    return steps


def _receipt(labels: list[str], groups: list[int], history: History) -> list[dict]:
    """Each step is a count too, so it is shown only if it is safe beside the others."""
    return [{"filter": label,
             "patients_left": group.bit_count() if history.release(group) else "hidden: small group"}
            for label, group in zip(labels, groups)]


def _cleaning(con, q: Query):
    """How cleaning touched the records behind this answer."""
    items = {(c.type, c.code.lower()) for c in q.criteria} | (
        {(q.index.type, q.index.code.lower())} if q.index else set())
    lines = []
    for kind, code in sorted(items):
        table, _, match = _EVENTS[kind]
        rows = con.execute(f"""
            WITH codes AS (SELECT DISTINCT e.code FROM {table} e WHERE {match})
            SELECT 'removed: ' || replace(reason, '_', ' '), count(*) FROM audit_log
            WHERE source_file = '{table}' AND code IN (FROM codes) GROUP BY 1
            UNION ALL SELECT rule, sum(n_rows) FROM changes
            WHERE source_file = '{table}' AND code IN (FROM codes) GROUP BY 1 ORDER BY 1""", [code]).fetchall()
        lines += [{"records": f"{kind} {code}", "rule": rule,
                   "rows": int(n) if n >= MIN_GROUP else f"fewer than {MIN_GROUP}"} for rule, n in rows]
    return lines


def _groups(con, q: Query, steps) -> list[int]:
    """The patients left after each step, as one bit per patient in patient_id order."""
    params = []
    if q.index:
        table, day, match = _EVENTS[q.index.type]
        index = (f"SELECT e.patient_id, min(e.{day}) AS index_date, min_by(e.age_at_start, e.{day}) AS age "
                 f"FROM {table} e WHERE {match} GROUP BY 1")
        params.append(q.index.code)
    else:
        index = "SELECT NULL::VARCHAR AS patient_id, NULL::DATE AS index_date, NULL::INTEGER AS age"
    flags = ", ".join(f"coalesce({sql}, false) AS s{n}" for n, (_, sql, _) in enumerate(steps))
    passed = " ".join(f"WHEN NOT s{n} THEN {n}" for n in range(len(steps)))
    for _, _, step_params in steps:
        params += step_params
    rows = con.execute(f"""WITH i AS ({index}),
        f AS (SELECT p.patient_id, {flags} FROM patients p LEFT JOIN i ON i.patient_id = p.patient_id)
        SELECT CASE {passed} ELSE {len(steps)} END FROM f ORDER BY patient_id""", params).fetchall()
    return [sum(1 << bit for bit, (steps_passed,) in enumerate(rows) if steps_passed > n)
            for n in range(len(steps))]


def count(con, q: Query, history: History | None = None) -> dict:
    """Answer one question. Pass the same `history` each time to guard against comparisons."""
    _validate(q)
    history = history or History()
    steps = _steps(q)
    groups = _groups(con, q, steps)
    with history.lock:
        if not history.release(groups[-1]):
            # One reply for every cause, and no receipt: anything more would narrow it down.
            return {"refused": True, "count": None, "reason": REFUSAL}
        filters = _receipt([label for label, _, _ in steps], groups, history)
    return {"refused": False, "count": groups[-1].bit_count(),
            "receipt": {"filters": filters, "cleaning": _cleaning(con, q)}}


def concepts(con, kind: str, search: str) -> list[dict]:
    """Codes a researcher can ask about. Codes held by few patients are not listed."""
    wanted = SYNONYMS.get(search.strip().lower(), search)
    rows = con.execute("""SELECT c.code, coalesce(c.description, c.code), any_value(o.unit)
        FROM concepts c LEFT JOIN observations o
            ON c.kind = 'lab' AND o.code = c.code AND o.value_number IS NOT NULL
        WHERE c.kind = ? AND c.patients >= ? AND (contains(lower(c.description), lower(?)) OR c.code = ?)
        GROUP BY ALL ORDER BY max(c.patients) DESC, c.code LIMIT 50""",
                       [kind, MIN_GROUP, wanted, wanted]).fetchall()
    # Only a test measured in numbers has a unit, and only those can be compared with a value.
    return [{"code": c, "description": d, "unit": u} for c, d, u in rows]
