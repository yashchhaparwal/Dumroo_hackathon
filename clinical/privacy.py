"""Replace identities, shift dates, and prove that nothing identifying got through."""
import secrets
from pathlib import Path

from .rules import MIN_GROUP


class PrivacyError(Exception):
    """An identifier was found in the finished dataset, so it must not be released."""


def load_key(path: Path) -> str:
    """The key keeps made-up IDs stable between runs. Without it they cannot be recomputed."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_hex(32), encoding="ascii")
    key = path.read_text(encoding="ascii").strip()
    if len(key) < 32:
        raise PrivacyError(f"{path} is too short to be a safe key")
    return key


def protect(con, key: str, shift_dates: bool):
    """Write the final tables into the attached database `store`."""
    con.execute("SET VARIABLE secret = ?", [key])
    # Keyed hash, applied twice. `kind` stops an SSN and a passport sharing an ID.
    con.execute("""CREATE TEMP MACRO keyed(kind, v) AS
        sha256(getvariable('secret') || sha256(getvariable('secret') || kind || '|' || v))""")
    con.execute("CREATE TEMP MACRO made_up(kind, v) AS kind || '-' || left(keyed(kind, v), 16)")
    # One shift per patient: 1 to 365 days, earlier or later, never zero.
    con.execute("""CREATE TEMP TABLE identity AS
        SELECT pid, made_up('PT', pid) AS patient_id, CASE WHEN n < 365 THEN n - 365 ELSE n - 364 END AS shift
        FROM (SELECT pid, ('0x' || left(keyed('shift', pid), 12))::BIGINT % 730 AS n FROM clean_patients)""")
    if not shift_dates:
        con.execute("UPDATE identity SET shift = 0")

    # ORDER BY the made-up ID so that row order does not mirror the source files.
    con.execute("""CREATE TABLE store.patients AS
        SELECT patient_id, made_up('NAME', concat_ws(' ', FIRST, LAST, MAIDEN)) AS name_id,
            made_up('ADDR', concat_ws(' ', ADDRESS, CITY, ZIP)) AS address_id,
            made_up('SSN', SSN) AS ssn_id, made_up('DRV', DRIVERS) AS drivers_id,
            made_up('PASS', PASSPORT) AS passport_id,
            (birth + shift::INTEGER)::DATE AS birth_date, (death + shift::INTEGER)::DATE AS death_date,
            coalesce(GENDER, 'unknown') AS sex
        FROM clean_patients JOIN identity USING (pid) ORDER BY patient_id""")
    # Age is worked out from the true dates: a shift across a leap day could move a birthday.
    con.execute("""CREATE TABLE store.conditions AS
        SELECT patient_id, made_up('ENC', ENCOUNTER) AS encounter_id, CODE AS code,
            (event_day + shift::INTEGER)::DATE AS start_date, (stop_day + shift::INTEGER)::DATE AS stop_date,
            age AS age_at_start
        FROM clean_conditions JOIN identity USING (pid) ORDER BY patient_id, start_date""")
    con.execute("""CREATE TABLE store.medications AS
        SELECT patient_id, made_up('ENC', ENCOUNTER) AS encounter_id, CODE AS code, generic AS generic_name,
            (event_day + shift::INTEGER)::DATE AS start_date, (stop_day + shift::INTEGER)::DATE AS stop_date,
            age AS age_at_start
        FROM clean_medications m JOIN identity USING (pid) LEFT JOIN drug d ON d.description = m.DESCRIPTION
        ORDER BY patient_id, start_date""")
    # Free text can hold anything, so it is kept only when enough patients share it.
    con.execute(f"""CREATE TEMP TABLE common_text AS
        SELECT CODE, VALUE FROM clean_observations WHERE NOT is_number
        GROUP BY ALL HAVING count(DISTINCT pid) >= {MIN_GROUP}""")
    con.execute("""CREATE TABLE store.observations AS
        SELECT patient_id, made_up('ENC', ENCOUNTER) AS encounter_id, o.CODE AS code,
            (event_day + shift::INTEGER)::DATE AS observed_date, age AS age_at_observation,
            CASE WHEN is_number THEN result END AS value_number,
            CASE WHEN NOT is_number THEN coalesce(t.VALUE, '[withheld: rare text]') END AS value_text,
            CASE WHEN is_number THEN target ELSE unit END AS unit
        FROM clean_observations o JOIN identity USING (pid)
        LEFT JOIN common_text t ON t.CODE = o.CODE AND t.VALUE = o.VALUE AND NOT o.is_number
        ORDER BY patient_id, observed_date""")
    con.execute("""INSERT INTO changes
        SELECT 'observations', 'rare text result withheld', code, count(*)
        FROM store.observations WHERE value_text = '[withheld: rare text]' GROUP BY ALL""")
    # One description per code, so wording on a single row cannot get through.
    con.execute("""CREATE TABLE store.concepts AS
        SELECT kind, code, mode(description) AS description, count(DISTINCT pid) AS patients FROM (
            SELECT 'diagnosis' AS kind, CODE AS code, DESCRIPTION AS description, pid FROM clean_conditions
            UNION ALL SELECT 'drug', generic, generic, pid FROM clean_medications m
                JOIN drug d ON d.description = m.DESCRIPTION
            UNION ALL SELECT 'lab', CODE, DESCRIPTION, pid FROM clean_observations)
        GROUP BY ALL""")
    con.execute("CREATE TABLE store.audit_log AS SELECT * FROM audit_log ORDER BY ALL")
    con.execute("CREATE TABLE store.changes AS SELECT * FROM changes ORDER BY ALL")


def check_for_leaks(con) -> int:
    """Search every text column of the finished store for source identifiers."""
    con.execute("""CREATE TEMP TABLE secret_word AS
        SELECT DISTINCT lower(w) AS word FROM (
            SELECT unnest([Id, SSN, DRIVERS, PASSPORT]) AS w FROM raw_patients
            UNION ALL SELECT ENCOUNTER FROM raw_conditions
            UNION ALL SELECT ENCOUNTER FROM raw_medications
            UNION ALL SELECT ENCOUNTER FROM raw_observations) WHERE w IS NOT NULL""")
    con.execute("""CREATE TEMP TABLE secret_phrase AS
        SELECT DISTINCT lower(w) AS phrase FROM (
            SELECT unnest([FIRST || ' ' || LAST, LAST || ' ' || FIRST, ADDRESS]) AS w FROM raw_patients)
        WHERE w IS NOT NULL""")
    columns = con.execute("""SELECT table_name, column_name FROM duckdb_columns()
        WHERE database_name = 'store' AND data_type = 'VARCHAR'""").fetchall()
    for table, column in columns:
        con.execute(f"""CREATE OR REPLACE TEMP TABLE seen AS
            SELECT DISTINCT lower("{column}") AS t FROM store."{table}" WHERE "{column}" IS NOT NULL""")
        leaks = con.execute("""SELECT count(*) FROM
            (SELECT unnest(regexp_split_to_array(t, '[\\s,;:()]+')) AS word FROM seen)
            SEMI JOIN secret_word USING (word)""").fetchone()[0]
        if not column.endswith("_id"):  # made-up IDs are hex and cannot hold a phrase
            leaks += con.execute(
                "SELECT count(*) FROM seen JOIN secret_phrase ON contains(t, phrase)").fetchone()[0]
        if leaks:
            raise PrivacyError(f"identifying detail found in {table}.{column}; dataset not released")
    return len(columns)
