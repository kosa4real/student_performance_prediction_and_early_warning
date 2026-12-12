"""Reusable OULAD VLE-interaction import (Phase 1B.2b).

This module imports ``studentVle.csv`` only. The six core OULAD files were
imported by :mod:`academics.services.oulad_import` in Phase 1B.2a.

The raw CSV is streamed into a session-local PostgreSQL staging table with
client-side ``COPY FROM STDIN``. Validation and aggregation are performed with
set-based SQL. The raw source is never loaded into Python or Django model
objects, and the raw file is opened read-only.

Source rows are aggregated by
``(code_module, code_presentation, id_student, id_site, date)`` and
``sum_click`` is summed. This is the approved grain of ``VLEInteraction``.
Exact duplicate source rows are *not* discarded: their clicks are included in
the sum because the dataset cannot distinguish a repeated event from a repeated
recording.

All validation and insertion happen inside one transaction. Running the same
import twice is a no-op when the destination already matches the source.
"""

from __future__ import annotations

import csv
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg
from django.db import DatabaseError, connection, transaction

from academics.services.oulad_import import (
    OuladValidationError,
    sha256_file,
    validate_target_database,
)

FILE_NAME = "studentVle.csv"
SOURCE_COLUMNS = (
    "code_module",
    "code_presentation",
    "id_student",
    "id_site",
    "date",
    "sum_click",
)

STAGE_TABLE = "oulad_vle_stage"
AGGREGATED_TABLE = "oulad_vle_aggregated"
EXPECTED_TABLE = "oulad_vle_expected"
EXISTING_TABLE = "oulad_vle_existing"
TEMP_TABLES = (STAGE_TABLE, AGGREGATED_TABLE, EXPECTED_TABLE, EXISTING_TABLE)

# Serialises concurrent executions of this command. The two-key form keeps the
# lock inside a private application namespace.
ADVISORY_LOCK_NAMESPACE = 20261212
ADVISORY_LOCK_ID = 2
MAX_POSITIVE_INTEGER = 2_147_483_647
COPY_CHUNK_SIZE = 8 * 1024 * 1024

VLE_INTERACTION_TABLE = "academics_vleinteraction"


class OuladVleValidationError(Exception):
    """Raised when the source or its relationships are not safe to import."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__("OULAD VLE validation failed:\n" + "\n".join(self.errors))


class OuladVleImportConflictError(Exception):
    """Raised when the destination contains partial or conflicting VLE data."""

    def __init__(self, message: str, details: list[str] | None = None):
        self.details = list(details or [])
        super().__init__(message)


@dataclass
class VleImportSummary:
    dry_run: bool
    status: str
    database: dict[str, str]
    raw_rows: int
    expected_raw_rows: int | None
    distinct_keys: int
    excess_rows: int
    exact_duplicate_rows: int
    raw_total_clicks: int
    aggregated_rows: int
    aggregated_total_clicks: int
    min_date: int | None
    max_date: int | None
    negative_rows: int
    max_aggregated_clicks: int
    unresolved_offerings: int
    unresolved_enrollments: int
    unresolved_materials: int
    ambiguous_sites: int
    cross_course_rows: int
    existing_rows: int
    existing_total_clicks: int
    expected_insert_rows: int
    created_rows: int
    statistics_updated: bool
    duration_seconds: float = 0.0


@dataclass
class _ExistingState:
    status: str  # "empty", "complete" or "conflict"
    rows: int
    total_clicks: int
    details: list[str]


def _load_profile(profile_path: Path) -> dict[str, Any]:
    try:
        return json.loads(profile_path.read_text())
    except FileNotFoundError as exc:
        raise OuladVleValidationError(
            [f"Exploration profile not found: {profile_path}"]
        ) from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise OuladVleValidationError(
            [f"Could not read exploration profile {profile_path}: {exc}"]
        ) from exc


def _read_header(path: Path) -> tuple[str, ...]:
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            header = next(csv.reader(handle))
    except FileNotFoundError as exc:
        raise OuladVleValidationError(
            [f"Required file is missing: {path}"]
        ) from exc
    except (OSError, UnicodeDecodeError, StopIteration, csv.Error) as exc:
        raise OuladVleValidationError(
            [f"Could not read the header of {path}: {exc}"]
        ) from exc
    return tuple(header)


def _verify_source(path: Path, profile: dict[str, Any]) -> dict[str, Any]:
    """Verify checksum, header and profile metadata before touching the DB."""

    errors: list[str] = []
    meta = profile.get("files", {}).get(FILE_NAME)
    if not isinstance(meta, dict):
        raise OuladVleValidationError(
            [f"Exploration profile has no entry for {FILE_NAME}"]
        )

    expected_hash = meta.get("sha256")
    actual_hash = sha256_file(path)
    if not expected_hash:
        errors.append(f"Exploration profile has no SHA-256 checksum for {FILE_NAME}")
    elif actual_hash != expected_hash:
        errors.append(
            f"{FILE_NAME}: SHA-256 checksum does not match the exploration profile "
            f"(expected {expected_hash}, got {actual_hash}). The raw file may have "
            "changed; refusing to import."
        )

    header = _read_header(path)
    if header != SOURCE_COLUMNS:
        errors.append(
            f"{FILE_NAME}: unexpected header {list(header)}; expected "
            f"{list(SOURCE_COLUMNS)}"
        )

    if errors:
        raise OuladVleValidationError(errors)
    return meta


def _drop_temp_tables(cursor) -> None:
    # Qualify with pg_temp so a permanent table with a similar name can never be
    # dropped by accident.
    for table in TEMP_TABLES:
        cursor.execute(f"DROP TABLE IF EXISTS pg_temp.{table}")


def _create_staging_table(cursor) -> None:
    cursor.execute(
        f"""
        CREATE TEMP TABLE {STAGE_TABLE} (
            code_module varchar(20) NOT NULL,
            code_presentation varchar(20) NOT NULL,
            id_student bigint NOT NULL,
            id_site bigint NOT NULL,
            "date" integer NOT NULL,
            sum_click integer NOT NULL
        )
        """
    )


def _copy_csv(cursor, path: Path) -> None:
    """Stream the CSV into the staging table without loading it into memory."""

    copy_sql = (
        f"COPY {STAGE_TABLE} "
        "(code_module, code_presentation, id_student, id_site, \"date\", sum_click) "
        "FROM STDIN WITH (FORMAT CSV, HEADER TRUE, ENCODING 'UTF8')"
    )
    try:
        with path.open("rb") as handle:
            with cursor.copy(copy_sql) as copy:
                while chunk := handle.read(COPY_CHUNK_SIZE):
                    copy.write(chunk)
    except (DatabaseError, psycopg.Error) as exc:
        raise OuladVleValidationError(
            [
                f"{FILE_NAME}: PostgreSQL COPY failed. The file may contain a "
                f"malformed row or value. Details: {exc}"
            ]
        ) from exc


def _fetch_one(cursor, sql: str, params: list[Any] | None = None):
    cursor.execute(sql, params or [])
    return cursor.fetchone()


def _stage_stats(cursor) -> dict[str, int | None]:
    (
        raw_rows,
        distinct_keys,
        total_clicks,
        min_date,
        max_date,
        negative_rows,
        negative_keys,
    ) = _fetch_one(
        cursor,
        f"""
        SELECT
            COUNT(*),
            COUNT(DISTINCT (
                code_module, code_presentation, id_student, id_site, "date"
            )),
            COALESCE(SUM(sum_click), 0),
            MIN("date"),
            MAX("date"),
            COUNT(*) FILTER (WHERE "date" < 0),
            COUNT(DISTINCT (
                code_module, code_presentation, id_student, id_site, "date"
            )) FILTER (WHERE "date" < 0)
        FROM {STAGE_TABLE}
        """,
    )
    exact_duplicate_rows = _fetch_one(
        cursor,
        f"""
        SELECT COALESCE(SUM(n - 1), 0)
        FROM (
            SELECT COUNT(*) AS n
            FROM {STAGE_TABLE}
            GROUP BY
                code_module, code_presentation, id_student, id_site, "date",
                sum_click
            HAVING COUNT(*) > 1
        ) duplicate_groups
        """,
    )[0]
    return {
        "raw_rows": int(raw_rows),
        "distinct_keys": int(distinct_keys),
        "excess_rows": int(raw_rows) - int(distinct_keys),
        "exact_duplicate_rows": int(exact_duplicate_rows),
        "total_clicks": int(total_clicks),
        "min_date": int(min_date) if min_date is not None else None,
        "max_date": int(max_date) if max_date is not None else None,
        "negative_rows": int(negative_rows),
        "negative_keys": int(negative_keys),
    }


def _relationship_stats(cursor) -> dict[str, int]:
    unresolved_offerings = _fetch_one(
        cursor,
        f"""
        SELECT COUNT(*)
        FROM {STAGE_TABLE} s
        LEFT JOIN academics_module m ON m.code = s.code_module
        LEFT JOIN academics_courseoffering co
            ON co.module_id = m.id
           AND co.presentation_code = s.code_presentation
        WHERE co.id IS NULL
        """,
    )[0]

    unresolved_enrollments = _fetch_one(
        cursor,
        f"""
        SELECT COUNT(*)
        FROM {STAGE_TABLE} s
        JOIN academics_module m ON m.code = s.code_module
        JOIN academics_courseoffering co
            ON co.module_id = m.id
           AND co.presentation_code = s.code_presentation
        LEFT JOIN academics_student st
            ON st.external_student_id = s.id_student::text
           AND st.data_source = 'OULAD'
        LEFT JOIN academics_enrollment e
            ON e.student_id = st.id
           AND e.course_offering_id = co.id
        WHERE e.id IS NULL
        """,
    )[0]

    unresolved_materials = _fetch_one(
        cursor,
        f"""
        SELECT COUNT(*)
        FROM {STAGE_TABLE} s
        JOIN academics_module m ON m.code = s.code_module
        JOIN academics_courseoffering co
            ON co.module_id = m.id
           AND co.presentation_code = s.code_presentation
        LEFT JOIN academics_vlematerial vm
            ON vm.course_offering_id = co.id
           AND vm.external_site_id = s.id_site::text
        WHERE vm.id IS NULL
        """,
    )[0]

    ambiguous_sites = _fetch_one(
        cursor,
        """
        SELECT COUNT(*)
        FROM (
            SELECT external_site_id
            FROM academics_vlematerial
            GROUP BY external_site_id
            HAVING COUNT(*) > 1
        ) duplicated_sites
        """,
    )[0]

    # A studentVle row must refer to a material in the same offering as the
    # enrollment. This is checked independently of the offering-keyed material
    # lookup above, so a mislabelled course/presentation cannot slip through.
    cross_course_rows = _fetch_one(
        cursor,
        f"""
        SELECT COUNT(*)
        FROM {STAGE_TABLE} s
        JOIN academics_module m ON m.code = s.code_module
        JOIN academics_courseoffering co
            ON co.module_id = m.id
           AND co.presentation_code = s.code_presentation
        JOIN academics_student st
            ON st.external_student_id = s.id_student::text
           AND st.data_source = 'OULAD'
        JOIN academics_enrollment e
            ON e.student_id = st.id
           AND e.course_offering_id = co.id
        JOIN (
            SELECT external_site_id, MIN(course_offering_id) AS course_offering_id
            FROM academics_vlematerial
            GROUP BY external_site_id
            HAVING COUNT(*) = 1
        ) site_offering ON site_offering.external_site_id = s.id_site::text
        WHERE site_offering.course_offering_id <> e.course_offering_id
        """,
    )[0]

    return {
        "unresolved_offerings": int(unresolved_offerings),
        "unresolved_enrollments": int(unresolved_enrollments),
        "unresolved_materials": int(unresolved_materials),
        "ambiguous_sites": int(ambiguous_sites),
        "cross_course_rows": int(cross_course_rows),
    }


def _value_errors(cursor) -> list[str]:
    blank_text, negative_students, negative_sites, negative_clicks = _fetch_one(
        cursor,
        f"""
        SELECT
            COUNT(*) FILTER (
                WHERE btrim(code_module) = '' OR btrim(code_presentation) = ''
            ),
            COUNT(*) FILTER (WHERE id_student < 0),
            COUNT(*) FILTER (WHERE id_site < 0),
            COUNT(*) FILTER (WHERE sum_click < 0)
        FROM {STAGE_TABLE}
        """,
    )

    errors: list[str] = []
    if blank_text:
        errors.append(
            f"{FILE_NAME}: {int(blank_text)} row(s) have a blank module or "
            "presentation code"
        )
    if negative_students:
        errors.append(
            f"{FILE_NAME}: {int(negative_students)} row(s) have a negative "
            "id_student"
        )
    if negative_sites:
        errors.append(
            f"{FILE_NAME}: {int(negative_sites)} row(s) have a negative id_site"
        )
    if negative_clicks:
        errors.append(
            f"{FILE_NAME}: {int(negative_clicks)} row(s) have a negative "
            "sum_click"
        )
    return errors


def _create_aggregated_table(cursor) -> None:
    cursor.execute(
        f"""
        CREATE TEMP TABLE {AGGREGATED_TABLE} AS
        SELECT
            code_module,
            code_presentation,
            id_student,
            id_site,
            "date" AS interaction_date_days,
            SUM(sum_click)::bigint AS sum_click
        FROM {STAGE_TABLE}
        GROUP BY code_module, code_presentation, id_student, id_site, "date"
        """
    )


def _aggregate_stats(cursor) -> dict[str, int | None]:
    rows, total_clicks, max_clicks, min_date, max_date, negative_rows = _fetch_one(
        cursor,
        f"""
        SELECT
            COUNT(*),
            COALESCE(SUM(sum_click), 0),
            COALESCE(MAX(sum_click), 0),
            MIN(interaction_date_days),
            MAX(interaction_date_days),
            COUNT(*) FILTER (WHERE interaction_date_days < 0)
        FROM {AGGREGATED_TABLE}
        """,
    )
    return {
        "rows": int(rows),
        "total_clicks": int(total_clicks),
        "max_clicks": int(max_clicks),
        "min_date": int(min_date) if min_date is not None else None,
        "max_date": int(max_date) if max_date is not None else None,
        "negative_rows": int(negative_rows),
    }


def _create_expected_table(cursor) -> None:
    cursor.execute(
        f"""
        CREATE TEMP TABLE {EXPECTED_TABLE} AS
        SELECT
            e.id::bigint AS enrollment_id,
            vm.id::bigint AS material_id,
            a.interaction_date_days::integer AS interaction_date_days,
            a.sum_click::integer AS sum_click
        FROM {AGGREGATED_TABLE} a
        JOIN academics_module m ON m.code = a.code_module
        JOIN academics_courseoffering co
            ON co.module_id = m.id
           AND co.presentation_code = a.code_presentation
        JOIN academics_student st
            ON st.external_student_id = a.id_student::text
           AND st.data_source = 'OULAD'
        JOIN academics_enrollment e
            ON e.student_id = st.id
           AND e.course_offering_id = co.id
        JOIN academics_vlematerial vm
            ON vm.course_offering_id = co.id
           AND vm.external_site_id = a.id_site::text
        WHERE e.course_offering_id = vm.course_offering_id
        """
    )


def _create_existing_table(cursor) -> None:
    cursor.execute(
        f"""
        CREATE TEMP TABLE {EXISTING_TABLE} AS
        SELECT
            vi.enrollment_id,
            vi.material_id,
            vi.interaction_date_days,
            vi.sum_click
        FROM {VLE_INTERACTION_TABLE} vi
        JOIN academics_enrollment e ON e.id = vi.enrollment_id
        JOIN academics_student st
            ON st.id = e.student_id
           AND st.data_source = 'OULAD'
        JOIN academics_courseoffering co ON co.id = e.course_offering_id
        JOIN academics_module m ON m.id = co.module_id
        WHERE m.code IN (SELECT DISTINCT code_module FROM {AGGREGATED_TABLE})
        """
    )


def _inspect_existing(cursor, expected_rows: int) -> _ExistingState:
    _create_existing_table(cursor)
    existing_rows, existing_clicks = _fetch_one(
        cursor,
        f"""
        SELECT COUNT(*), COALESCE(SUM(sum_click), 0)
        FROM {EXISTING_TABLE}
        """,
    )
    existing_rows = int(existing_rows)
    existing_clicks = int(existing_clicks)

    if existing_rows == 0:
        return _ExistingState(
            status="empty",
            rows=0,
            total_clicks=0,
            details=["No existing OULAD VLE interactions were found."],
        )

    differing_rows = _fetch_one(
        cursor,
        f"""
        SELECT COUNT(*)
        FROM (
            SELECT
                enrollment_id, material_id, interaction_date_days, sum_click
            FROM {EXPECTED_TABLE}
            EXCEPT
            SELECT
                enrollment_id, material_id, interaction_date_days, sum_click
            FROM {EXISTING_TABLE}
        ) differences
        """,
    )[0]

    if existing_rows == expected_rows and int(differing_rows) == 0:
        return _ExistingState(
            status="complete",
            rows=existing_rows,
            total_clicks=existing_clicks,
            details=[
                "A complete VLE interaction set matching the validated source "
                "already exists; no records will be written."
            ],
        )

    missing_keys = _fetch_one(
        cursor,
        f"""
        SELECT COUNT(*)
        FROM (
            SELECT enrollment_id, material_id, interaction_date_days
            FROM {EXPECTED_TABLE}
            EXCEPT
            SELECT enrollment_id, material_id, interaction_date_days
            FROM {EXISTING_TABLE}
        ) missing
        """,
    )[0]
    unexpected_keys = _fetch_one(
        cursor,
        f"""
        SELECT COUNT(*)
        FROM (
            SELECT enrollment_id, material_id, interaction_date_days
            FROM {EXISTING_TABLE}
            EXCEPT
            SELECT enrollment_id, material_id, interaction_date_days
            FROM {EXPECTED_TABLE}
        ) unexpected
        """,
    )[0]
    value_mismatches = _fetch_one(
        cursor,
        f"""
        SELECT COUNT(*)
        FROM {EXPECTED_TABLE} expected
        JOIN {EXISTING_TABLE} existing
          ON existing.enrollment_id = expected.enrollment_id
         AND existing.material_id = expected.material_id
         AND existing.interaction_date_days = expected.interaction_date_days
        WHERE existing.sum_click <> expected.sum_click
        """,
    )[0]

    details = [
        f"Expected interaction rows: {expected_rows:,}",
        f"Existing interaction rows: {existing_rows:,}",
        f"Expected total clicks: source validated",
        f"Existing total clicks: {existing_clicks:,}",
        f"Missing interaction keys: {int(missing_keys):,}",
        f"Unexpected interaction keys: {int(unexpected_keys):,}",
        f"Click-value mismatches: {int(value_mismatches):,}",
    ]
    return _ExistingState(
        status="conflict",
        rows=existing_rows,
        total_clicks=existing_clicks,
        details=details,
    )


def _insert_expected(cursor) -> int:
    cursor.execute(
        f"""
        INSERT INTO {VLE_INTERACTION_TABLE}
            (enrollment_id, material_id, interaction_date_days, sum_click)
        SELECT enrollment_id, material_id, interaction_date_days, sum_click
        FROM {EXPECTED_TABLE}
        """
    )
    return int(cursor.rowcount)


def _update_statistics() -> bool:
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"ANALYZE {VLE_INTERACTION_TABLE}")
        return True
    except DatabaseError:
        return False


def run_vle_import(
    data_dir: str | Path,
    profile_path: str | Path,
    *,
    dry_run: bool = False,
) -> VleImportSummary:
    """Validate and (unless ``dry_run``) import ``studentVle.csv``."""

    started = time.monotonic()
    path = Path(data_dir) / FILE_NAME
    profile = _load_profile(Path(profile_path))
    meta = _verify_source(path, profile)

    try:
        database = validate_target_database()
    except OuladValidationError as exc:
        raise OuladVleValidationError(exc.errors) from exc

    summary: VleImportSummary | None = None

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL work_mem = '256MB'")
            cursor.execute("SET LOCAL maintenance_work_mem = '512MB'")
            cursor.execute(
                "SELECT pg_advisory_xact_lock(%s, %s)",
                [ADVISORY_LOCK_NAMESPACE, ADVISORY_LOCK_ID],
            )

            _drop_temp_tables(cursor)
            _create_staging_table(cursor)
            _copy_csv(cursor, path)

            stage = _stage_stats(cursor)
            errors = _value_errors(cursor)

            expected_rows = meta.get("rows")
            if expected_rows is not None and stage["raw_rows"] != int(expected_rows):
                errors.append(
                    f"{FILE_NAME}: actual row count {stage['raw_rows']:,} does not "
                    f"match the exploration profile ({int(expected_rows):,})"
                )

            expected_duplicates = meta.get("duplicates") or {}
            expected_distinct = expected_duplicates.get("distinct_grain_keys")
            expected_excess = expected_duplicates.get("duplicate_rows_at_grain")
            expected_exact = expected_duplicates.get("exact_duplicate_rows")
            if expected_distinct is not None and stage["distinct_keys"] != int(
                expected_distinct
            ):
                errors.append(
                    f"{FILE_NAME}: distinct interaction keys "
                    f"{stage['distinct_keys']:,} do not match the exploration "
                    f"profile ({int(expected_distinct):,})"
                )
            if expected_excess is not None and stage["excess_rows"] != int(
                expected_excess
            ):
                errors.append(
                    f"{FILE_NAME}: duplicate rows at the interaction grain "
                    f"{stage['excess_rows']:,} do not match the exploration "
                    f"profile ({int(expected_excess):,})"
                )
            if expected_exact is not None and stage["exact_duplicate_rows"] != int(
                expected_exact
            ):
                errors.append(
                    f"{FILE_NAME}: exact duplicate rows "
                    f"{stage['exact_duplicate_rows']:,} do not match the "
                    f"exploration profile ({int(expected_exact):,})"
                )

            relationships = _relationship_stats(cursor)
            if relationships["unresolved_offerings"]:
                errors.append(
                    f"{FILE_NAME}: {relationships['unresolved_offerings']:,} row(s) "
                    "refer to a module/presentation that does not exist in the "
                    "imported courses"
                )
            if relationships["unresolved_enrollments"]:
                errors.append(
                    f"{FILE_NAME}: {relationships['unresolved_enrollments']:,} "
                    "row(s) have no OULAD enrollment for the student and offering"
                )
            if relationships["unresolved_materials"]:
                errors.append(
                    f"{FILE_NAME}: {relationships['unresolved_materials']:,} "
                    "row(s) refer to a VLE site that does not exist in the same "
                    "offering"
                )
            if relationships["ambiguous_sites"]:
                errors.append(
                    f"VLEMaterial data contains {relationships['ambiguous_sites']:,} "
                    "site id(s) present in more than one offering; cross-course "
                    "resolution would be ambiguous"
                )
            if relationships["cross_course_rows"]:
                errors.append(
                    f"{FILE_NAME}: {relationships['cross_course_rows']:,} row(s) "
                    "refer to a VLE site whose offering differs from the student's "
                    "enrollment offering"
                )

            if errors:
                raise OuladVleValidationError(errors)

            _create_aggregated_table(cursor)
            aggregate = _aggregate_stats(cursor)

            aggregate_errors: list[str] = []
            if aggregate["rows"] != stage["distinct_keys"]:
                aggregate_errors.append(
                    f"Aggregation produced {aggregate['rows']:,} rows but "
                    f"{stage['distinct_keys']:,} distinct source keys were expected"
                )
            if aggregate["total_clicks"] != stage["total_clicks"]:
                aggregate_errors.append(
                    "Aggregation changed the total click count: raw "
                    f"{stage['total_clicks']:,}, aggregated "
                    f"{aggregate['total_clicks']:,}"
                )
            if aggregate["max_clicks"] > MAX_POSITIVE_INTEGER:
                aggregate_errors.append(
                    "An aggregated click value exceeds the VLEInteraction "
                    f"PositiveIntegerField maximum ({MAX_POSITIVE_INTEGER:,}): "
                    f"{aggregate['max_clicks']:,}"
                )
            if aggregate["negative_rows"] != stage["negative_keys"]:
                aggregate_errors.append(
                    "Aggregation changed the number of negative interaction keys: "
                    f"source {stage['negative_keys']:,}, aggregated "
                    f"{aggregate['negative_rows']:,}"
                )
            if (
                aggregate["min_date"] != stage["min_date"]
                or aggregate["max_date"] != stage["max_date"]
            ):
                aggregate_errors.append(
                    "Aggregation changed the interaction date range: source "
                    f"{stage['min_date']}..{stage['max_date']}, aggregated "
                    f"{aggregate['min_date']}..{aggregate['max_date']}"
                )
            if aggregate_errors:
                raise OuladVleValidationError(aggregate_errors)

            _create_expected_table(cursor)
            expected_interactions = _fetch_one(
                cursor,
                f"SELECT COUNT(*), COALESCE(SUM(sum_click), 0) FROM {EXPECTED_TABLE}",
            )
            expected_rows_resolved, expected_clicks_resolved = (
                int(expected_interactions[0]),
                int(expected_interactions[1]),
            )
            if expected_rows_resolved != aggregate["rows"]:
                raise OuladVleValidationError(
                    [
                        "Could not resolve every aggregated interaction to an "
                        f"enrollment and VLE material: {expected_rows_resolved:,} "
                        f"of {aggregate['rows']:,} rows resolved"
                    ]
                )
            if expected_clicks_resolved != stage["total_clicks"]:
                raise OuladVleValidationError(
                    [
                        "Resolved interactions changed the total click count: raw "
                        f"{stage['total_clicks']:,}, resolved "
                        f"{expected_clicks_resolved:,}"
                    ]
                )

            # Serialise against other writers only after the expensive staging
            # and aggregation work has completed.
            cursor.execute(
                f"LOCK TABLE {VLE_INTERACTION_TABLE} IN SHARE ROW EXCLUSIVE MODE"
            )
            existing = _inspect_existing(cursor, aggregate["rows"])
            if existing.status == "conflict":
                raise OuladVleImportConflictError(
                    "The target database contains a partial or conflicting OULAD "
                    "VLE interaction dataset. Nothing was written. Resolve the "
                    "differences before importing.",
                    existing.details,
                )

            expected_insert_rows = (
                aggregate["rows"] if existing.status == "empty" else 0
            )
            created_rows = 0
            if not dry_run and existing.status == "empty":
                max_existing_id = int(
                    _fetch_one(
                        cursor,
                        f"SELECT COALESCE(MAX(id), 0) FROM {VLE_INTERACTION_TABLE}",
                    )[0]
                )
                created_rows = _insert_expected(cursor)
                if created_rows != aggregate["rows"]:
                    raise OuladVleValidationError(
                        [
                            f"Inserted {created_rows:,} interaction rows but "
                            f"{aggregate['rows']:,} were expected"
                        ]
                    )

                # The unique constraint guarantees one row per interaction key.
                # Re-read only the newly inserted id range and confirm that the
                # stored click total still matches the validated source total.
                new_rows, new_clicks = _fetch_one(
                    cursor,
                    f"""
                    SELECT COUNT(*), COALESCE(SUM(sum_click), 0)
                    FROM {VLE_INTERACTION_TABLE}
                    WHERE id > %s
                    """,
                    [max_existing_id],
                )
                if (
                    int(new_rows) != aggregate["rows"]
                    or int(new_clicks) != stage["total_clicks"]
                ):
                    raise OuladVleValidationError(
                        [
                            "Post-insert verification failed: expected "
                            f"{aggregate['rows']:,} rows and "
                            f"{stage['total_clicks']:,} clicks, found "
                            f"{int(new_rows):,} rows and {int(new_clicks):,} "
                            "clicks in the newly inserted id range"
                        ]
                    )

            summary = VleImportSummary(
                dry_run=dry_run,
                status=existing.status,
                database=database,
                raw_rows=stage["raw_rows"],
                expected_raw_rows=(
                    int(expected_rows) if expected_rows is not None else None
                ),
                distinct_keys=stage["distinct_keys"],
                excess_rows=stage["excess_rows"],
                exact_duplicate_rows=stage["exact_duplicate_rows"],
                raw_total_clicks=stage["total_clicks"],
                aggregated_rows=aggregate["rows"],
                aggregated_total_clicks=aggregate["total_clicks"],
                min_date=aggregate["min_date"],
                max_date=aggregate["max_date"],
                negative_rows=aggregate["negative_rows"],
                max_aggregated_clicks=aggregate["max_clicks"],
                unresolved_offerings=relationships["unresolved_offerings"],
                unresolved_enrollments=relationships["unresolved_enrollments"],
                unresolved_materials=relationships["unresolved_materials"],
                ambiguous_sites=relationships["ambiguous_sites"],
                cross_course_rows=relationships["cross_course_rows"],
                existing_rows=existing.rows,
                existing_total_clicks=existing.total_clicks,
                expected_insert_rows=expected_insert_rows,
                created_rows=created_rows,
                statistics_updated=False,
            )

            _drop_temp_tables(cursor)
            if dry_run:
                transaction.set_rollback(True)

    assert summary is not None
    if summary.created_rows:
        summary.statistics_updated = _update_statistics()
    summary.duration_seconds = time.monotonic() - started
    return summary
