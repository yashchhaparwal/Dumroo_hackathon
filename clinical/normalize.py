"""Apply the cleaning rules. Rejected rows go to audit_log; changed rows go to changes."""
from . import rules
from .drugs import generic_name


def _setup(con):
    # A date is accepted only as YYYY-MM-DD, optionally followed by a time. The day
    # is taken exactly as written, with no time zone conversion.
    con.execute(r"""CREATE TEMP MACRO day(t) AS CASE
        WHEN regexp_full_match(t, '\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?Z?)?')
        THEN try_cast(left(t, 10) AS DATE) END""")
    con.execute("""CREATE TEMP MACRO age_on(birth, d) AS
        date_diff('year', birth, d)
        - CASE WHEN strftime(d, '%m%d') < strftime(birth, '%m%d') THEN 1 ELSE 0 END""")
    con.execute("CREATE TEMP TABLE unit_alias (unit VARCHAR, standard VARCHAR)")
    con.executemany("INSERT INTO unit_alias VALUES (?, ?)", list(rules.UNIT_ALIASES.items()))
    con.execute("""CREATE TEMP TABLE conversion (code VARCHAR, unit VARCHAR, lo DOUBLE, hi DOUBLE,
        factor DOUBLE, plus DOUBLE, decimals INTEGER, why VARCHAR)""")
    con.executemany("INSERT INTO conversion VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rules.CONVERSIONS)
    con.execute("CREATE TEMP TABLE plausible (code VARCHAR, lo DOUBLE, hi DOUBLE)")
    con.executemany(
        "INSERT INTO plausible VALUES (?, ?, ?)", [(c, *r) for c, r in rules.PLAUSIBLE.items()]
    )


def _change(con, table, rule, query):
    """query must return (code, number of rows)."""
    con.execute(f"INSERT INTO changes SELECT '{table}', '{rule}', code, n FROM ({query}) WHERE n > 0")


def _log_rejects(con, table, code="CODE"):
    con.execute(f"""INSERT INTO audit_log
        SELECT '{table}', source_row, 'data row', {code}, reason
        FROM checked_{table} WHERE reason IS NOT NULL""")


def _patients(con):
    con.execute(f"""CREATE TEMP TABLE checked_patients AS
        SELECT *, lower(Id) AS pid, CASE
            WHEN Id IS NULL THEN 'missing_patient_id'
            WHEN row_number() OVER (PARTITION BY {_raw_columns(con, "patients")} ORDER BY source_row) > 1
                THEN 'exact_duplicate'
            WHEN row_number() OVER (PARTITION BY lower(Id) ORDER BY source_row) > 1
                THEN 'conflicting_patient_id'
        END AS reason
        FROM raw_patients r""")
    _log_rejects(con, "patients", "NULL")
    # A bad birth date costs the patient their age, not their whole record.
    con.execute(f"""CREATE TEMP TABLE clean_patients AS
        SELECT * REPLACE (CASE WHEN death < birth OR death > current_date THEN NULL ELSE death END AS death)
        FROM (SELECT *, CASE WHEN day(BIRTHDATE) BETWEEN DATE '{rules.EARLIEST_BIRTH}' AND current_date
                        THEN day(BIRTHDATE) END AS birth, day(DEATHDATE) AS death
              FROM checked_patients WHERE reason IS NULL)""")
    for column, field in (("BIRTHDATE", "birth"), ("DEATHDATE", "death")):
        _change(con, "patients", f"impossible {field} date blanked",
                f"SELECT NULL AS code, count(*) AS n FROM clean_patients "
                f"WHERE {column} IS NOT NULL AND {field} IS NULL")
    _change(con, "patients", "SSN shared by different people: kept separate",
            "SELECT NULL AS code, count(*) AS n FROM clean_patients WHERE SSN IN "
            "(SELECT SSN FROM clean_patients GROUP BY SSN HAVING count(*) > 1)")


def _raw_columns(con, table):
    names = [row[0] for row in con.execute(f"DESCRIBE raw_{table}").fetchall()]
    return ", ".join(f'r."{n}"' for n in names if n != "source_row")


def _checked_events(con, table, date_column, source=None, extra=""):
    """Give each row the first rule it breaks, or NULL. Duplicates are judged last."""
    con.execute(f"""CREATE TEMP TABLE checked_{table} AS
        SELECT * EXCLUDE (first_reason, copy),
            coalesce(first_reason, CASE WHEN copy > 1 THEN 'exact_duplicate' END) AS reason
        FROM (
            SELECT r.*, p.pid, p.birth, p.death, day(r."{date_column}") AS event_day,
                row_number() OVER (PARTITION BY {_raw_columns(con, table)} ORDER BY r.source_row) AS copy,
                CASE
                    WHEN r.PATIENT IS NULL THEN 'missing_patient_id'
                    WHEN p.pid IS NULL THEN 'unknown_patient'
                    WHEN r.CODE IS NULL THEN 'missing_code'
                    WHEN r."{date_column}" IS NULL THEN 'missing_date'
                    WHEN day(r."{date_column}") IS NULL THEN 'invalid_date'
                    WHEN day(r."{date_column}") > current_date THEN 'future_date'
                    WHEN day(r."{date_column}") < p.birth THEN 'before_birth'
                    {extra}
                END AS first_reason
            FROM {source or 'raw_' + table} r LEFT JOIN clean_patients p ON p.pid = lower(r.PATIENT))""")
    _log_rejects(con, table)
    _change(con, table, "dated after death: kept",
            f"SELECT CODE AS code, count(*) AS n FROM checked_{table} "
            "WHERE reason IS NULL AND event_day > death GROUP BY 1")


def _periods(con, table):
    """Conditions and medications: rows with a start and an optional stop."""
    _checked_events(con, table, "START")
    con.execute(f"""CREATE TEMP TABLE clean_{table} AS
        SELECT *, CASE WHEN day(STOP) >= event_day THEN day(STOP) END AS stop_day,
            age_on(birth, event_day) AS age
        FROM checked_{table} WHERE reason IS NULL""")
    _change(con, table, "stop date invalid or before start: blanked",
            f"SELECT CODE AS code, count(*) AS n FROM clean_{table} "
            "WHERE STOP IS NOT NULL AND stop_day IS NULL GROUP BY 1")


def _drug_names(con):
    # A blank name can be recovered from another row with the same RxNorm code.
    _change(con, "medications", "blank drug name filled from the same code",
            """SELECT CODE AS code, count(*) AS n FROM clean_medications WHERE DESCRIPTION IS NULL
            AND CODE IN (SELECT CODE FROM clean_medications WHERE DESCRIPTION IS NOT NULL) GROUP BY 1""")
    con.execute("""UPDATE clean_medications SET DESCRIPTION = known.name
        FROM (SELECT CODE AS code, mode(DESCRIPTION) AS name FROM clean_medications GROUP BY 1) known
        WHERE DESCRIPTION IS NULL AND clean_medications.CODE = known.code""")
    # Read every name before running another statement: that would discard the result.
    names = con.execute(
        "SELECT DISTINCT DESCRIPTION FROM clean_medications WHERE DESCRIPTION IS NOT NULL").fetchall()
    con.execute("CREATE TEMP TABLE drug (description VARCHAR, generic VARCHAR)")
    if names:
        con.executemany("INSERT INTO drug VALUES (?, ?)", [(d, generic_name(d)) for (d,) in names])
    unnamed = con.execute("""SELECT count(*) FROM clean_medications m
        ANTI JOIN drug d ON d.description = m.DESCRIPTION WHERE m.DESCRIPTION IS NOT NULL""").fetchone()[0]
    if unnamed:
        raise RuntimeError(f"{unnamed} prescriptions have no generic name")
    _change(con, "medications", "drug description replaced by generic name",
            "SELECT CODE AS code, count(*) AS n FROM clean_medications "
            "WHERE DESCRIPTION IS NOT NULL GROUP BY 1")


def _observations(con):
    # Standardise the unit's spelling, then find the one unit to store for each test.
    con.execute("""CREATE TEMP TABLE measured AS
        SELECT r.*, CASE WHEN a.unit IS NOT NULL THEN a.standard ELSE r.UNITS END AS unit,
            try_cast(r.VALUE AS DOUBLE) AS number,
            coalesce(lower(r.TYPE) = 'numeric', try_cast(r.VALUE AS DOUBLE) IS NOT NULL) AS is_number
        FROM raw_observations r LEFT JOIN unit_alias a ON a.unit = r.UNITS""")
    con.execute("""CREATE TEMP TABLE target_unit AS
        SELECT CODE AS code, unit FROM measured WHERE is_number AND unit IS NOT NULL
        GROUP BY 1, 2 QUALIFY row_number() OVER (PARTITION BY CODE ORDER BY count(*) DESC, unit) = 1""")
    con.execute("CREATE TEMP TABLE fixed_unit (code VARCHAR, unit VARCHAR)")
    con.executemany("INSERT INTO fixed_unit VALUES (?, ?)", list(rules.CANONICAL_UNITS.items()))
    con.execute("DELETE FROM target_unit WHERE code IN (SELECT code FROM fixed_unit)")
    con.execute("INSERT INTO target_unit SELECT * FROM fixed_unit")
    con.execute("""CREATE TEMP TABLE converted AS
        SELECT m.*, t.unit AS target, c.why,
            CASE WHEN c.why IS NOT NULL THEN round(m.number * c.factor + c.plus, c.decimals)
                 WHEN m.unit = t.unit THEN m.number END AS result
        FROM measured m LEFT JOIN target_unit t ON t.code = m.CODE
        LEFT JOIN conversion c ON c.code = m.CODE AND c.unit = m.unit AND m.is_number
            AND m.number >= c.lo AND m.number < c.hi""")
    _checked_events(con, "observations", "DATE", source="converted", extra="""
        WHEN r.VALUE IS NULL THEN 'missing_value'
        WHEN r.is_number AND (r.number IS NULL OR NOT isfinite(r.number)) THEN 'not_a_number'
        WHEN r.is_number AND r.unit IS NULL THEN 'missing_unit'
        WHEN r.is_number AND r.result IS NULL THEN 'unconvertible_unit'
        WHEN EXISTS (FROM plausible l WHERE l.code = r.CODE AND r.is_number
                     AND r.result NOT BETWEEN l.lo AND l.hi) THEN 'implausible_value'""")
    con.execute("""CREATE TEMP TABLE clean_observations AS
        SELECT *, age_on(birth, event_day) AS age FROM checked_observations WHERE reason IS NULL""")
    con.execute("""INSERT INTO changes SELECT 'observations', 'unit fixed: ' || why, CODE, count(*)
        FROM clean_observations WHERE why IS NOT NULL GROUP BY ALL""")
    _change(con, "observations", "unit spelling standardised",
            "SELECT CODE AS code, count(*) AS n FROM clean_observations "
            "WHERE UNITS IS DISTINCT FROM unit GROUP BY 1")
    _change(con, "observations", "text result with no unit: kept",
            "SELECT CODE AS code, count(*) AS n FROM clean_observations "
            "WHERE NOT is_number AND UNITS IS NULL GROUP BY 1")


def normalize(con):
    _setup(con)
    _patients(con)
    _periods(con, "conditions")
    _periods(con, "medications")
    _drug_names(con)
    _observations(con)
