"""Reusable OULAD core-data import (Phase 1B.2a).

This module imports the six OULAD files approved for Phase 1B.2a:

* ``courses.csv`` -> ``Module`` and ``CourseOffering``
* ``studentInfo.csv`` + ``studentRegistration.csv`` -> ``Student`` and ``Enrollment``
* ``assessments.csv`` -> ``Assessment``
* ``studentAssessment.csv`` -> ``Submission``
* ``vle.csv`` -> ``VLEMaterial``

``studentVle.csv`` is deliberately **not** imported and no ``VLEInteraction``
rows are created in this phase.

The raw CSV files are opened read-only. Validation completes in full before any
database write happens, and all writes happen inside one transaction. Running
the import a second time against the same complete data is a no-op.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import pandas as pd
from django.db import connection, transaction
from django.utils import timezone

from academics.models import (
    Assessment,
    CourseOffering,
    Enrollment,
    Module,
    Student,
    Submission,
    VLEMaterial,
)

REQUIRED_FILES = (
    "courses.csv",
    "studentInfo.csv",
    "studentRegistration.csv",
    "assessments.csv",
    "studentAssessment.csv",
    "vle.csv",
)

REQUIRED_COLUMNS = {
    "courses.csv": (
        "code_module",
        "code_presentation",
        "module_presentation_length",
    ),
    "studentInfo.csv": (
        "code_module",
        "code_presentation",
        "id_student",
        "gender",
        "region",
        "highest_education",
        "imd_band",
        "age_band",
        "num_of_prev_attempts",
        "studied_credits",
        "disability",
        "final_result",
    ),
    "studentRegistration.csv": (
        "code_module",
        "code_presentation",
        "id_student",
        "date_registration",
        "date_unregistration",
    ),
    "assessments.csv": (
        "code_module",
        "code_presentation",
        "id_assessment",
        "assessment_type",
        "date",
        "weight",
    ),
    "studentAssessment.csv": (
        "id_assessment",
        "id_student",
        "date_submitted",
        "is_banked",
        "score",
    ),
    "vle.csv": (
        "id_site",
        "code_module",
        "code_presentation",
        "activity_type",
        "week_from",
        "week_to",
    ),
}

VALID_FINAL_RESULTS = {choice for choice, _label in Enrollment.FinalResult.choices}
VALID_ASSESSMENT_TYPES = {choice for choice, _label in Assessment.AssessmentType.choices}
VALID_IS_BANKED = {0, 1}

BATCH_SIZE = 2000
SUBMISSION_BATCH_SIZE = 5000
MAX_REPORTED_ERRORS = 100


class OuladValidationError(Exception):
    """Raised when the source data or import environment is not safe to import."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__("OULAD validation failed:\n" + "\n".join(self.errors))


class OuladImportConflictError(Exception):
    """Raised when the database contains a partial or conflicting OULAD import."""

    def __init__(self, message: str, details: list[str] | None = None):
        self.details = list(details or [])
        super().__init__(message)


@dataclass
class PreparedImport:
    """Validated, database-ready rows derived from the six CSV files."""

    module_codes: list[str]
    offerings: list[dict[str, Any]]
    students: list[dict[str, Any]]
    enrollments: list[dict[str, Any]]
    assessments: list[dict[str, Any]]
    submissions: list[dict[str, Any]]
    materials: list[dict[str, Any]]
    file_rows: dict[str, int] = field(default_factory=dict)

    @property
    def counts(self) -> dict[str, int]:
        return {
            "Module": len(self.module_codes),
            "CourseOffering": len(self.offerings),
            "Student": len(self.students),
            "Enrollment": len(self.enrollments),
            "Assessment": len(self.assessments),
            "Submission": len(self.submissions),
            "VLEMaterial": len(self.materials),
            "VLEInteraction": 0,
        }


@dataclass
class ExistingState:
    status: str  # "empty", "complete" or "conflict"
    counts: dict[str, int]
    details: list[str] = field(default_factory=list)


@dataclass
class ImportSummary:
    dry_run: bool
    status: str
    database: dict[str, str]
    source_rows: dict[str, int]
    expected_counts: dict[str, int]
    existing_counts: dict[str, int]
    created_counts: dict[str, int]
    duration_seconds: float


class _Errors:
    """Collect validation errors without flooding the terminal."""

    def __init__(self) -> None:
        self.items: list[str] = []
        self.omitted = 0

    def add(self, message: str) -> None:
        if len(self.items) < MAX_REPORTED_ERRORS:
            self.items.append(message)
        else:
            self.omitted += 1

    def raise_if_any(self) -> None:
        if self.items:
            if self.omitted:
                self.items.append(f"... {self.omitted} additional error(s) omitted")
            raise OuladValidationError(self.items)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_profile(profile_path: Path, errors: _Errors) -> dict[str, Any]:
    try:
        return json.loads(Path(profile_path).read_text())
    except FileNotFoundError:
        errors.add(f"Exploration profile not found: {profile_path}")
    except (OSError, json.JSONDecodeError) as exc:
        errors.add(f"Could not read exploration profile {profile_path}: {exc}")
    return {}


def _verify_files_and_checksums(
    data_dir: Path, profile_path: Path, errors: _Errors
) -> dict[str, Path]:
    paths: dict[str, Path] = {}
    for name in REQUIRED_FILES:
        path = data_dir / name
        if not path.is_file():
            errors.add(f"Required file is missing: {path}")
        else:
            paths[name] = path

    profile = _load_profile(profile_path, errors)
    if errors.items:
        return paths

    profile_files = profile.get("files", {})
    for name, path in paths.items():
        meta = profile_files.get(name)
        if not isinstance(meta, dict) or not meta.get("sha256"):
            errors.add(f"Exploration profile has no SHA-256 checksum for {name}")
            continue
        actual = sha256_file(path)
        if actual != meta["sha256"]:
            errors.add(
                f"{name}: SHA-256 checksum does not match the exploration profile "
                f"(expected {meta['sha256']}, got {actual}). The raw file may have "
                "changed; refusing to import."
            )
    return paths


def _read_csv(path: Path, errors: _Errors) -> pd.DataFrame:
    try:
        return pd.read_csv(
            path,
            dtype=str,
            keep_default_na=False,
            na_values=["?"],
        )
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        errors.add(f"Could not parse {path.name}: {exc}")
        return pd.DataFrame()


def _verify_columns(
    frames: dict[str, pd.DataFrame], errors: _Errors
) -> None:
    for name, frame in frames.items():
        if frame.empty and len(frame.columns) == 0:
            errors.add(f"{name}: file contains no readable columns")
            continue
        for column in REQUIRED_COLUMNS[name]:
            if column not in frame.columns:
                errors.add(f"{name}: missing required column '{column}'")


def _verify_profile_row_counts(
    frames: dict[str, pd.DataFrame], profile: dict[str, Any], errors: _Errors
) -> None:
    profile_files = profile.get("files", {})
    for name, frame in frames.items():
        meta = profile_files.get(name, {})
        expected_rows = meta.get("rows")
        if expected_rows is not None and len(frame) != expected_rows:
            errors.add(
                f"{name}: row count {len(frame)} does not match the exploration "
                f"profile ({expected_rows})"
            )


def _text(value: Any) -> str | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return text or None


def _check_length(
    text: str | None, max_length: int, column: str, label: str, errors: _Errors
) -> None:
    if text is not None and len(text) > max_length:
        errors.add(
            f"{label}: '{column}' is longer than the model maximum "
            f"({len(text)} > {max_length})"
        )


def _parse_int(
    value: Any,
    *,
    column: str,
    label: str,
    errors: _Errors,
    required: bool,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int | None:
    text = _text(value)
    if text is None:
        if required:
            errors.add(f"{label}: missing required value for '{column}'")
        return None
    if not re.fullmatch(r"[+-]?\d+", text):
        errors.add(f"{label}: '{column}' must be an integer, got {text!r}")
        return None
    number = int(text)
    if minimum is not None and number < minimum:
        errors.add(f"{label}: '{column}' must be >= {minimum}, got {number}")
    if maximum is not None and number > maximum:
        errors.add(f"{label}: '{column}' must be <= {maximum}, got {number}")
    return number


def _parse_decimal(
    value: Any,
    *,
    column: str,
    label: str,
    errors: _Errors,
    required: bool,
    minimum: str | None = None,
    maximum: str | None = None,
) -> Decimal | None:
    text = _text(value)
    if text is None:
        if required:
            errors.add(f"{label}: missing required value for '{column}'")
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        errors.add(f"{label}: '{column}' must be numeric, got {text!r}")
        return None
    if not number.is_finite():
        errors.add(f"{label}: '{column}' must be finite, got {text!r}")
        return None
    if minimum is not None and number < Decimal(minimum):
        errors.add(f"{label}: '{column}' must be >= {minimum}, got {text}")
    if maximum is not None and number > Decimal(maximum):
        errors.add(f"{label}: '{column}' must be <= {maximum}, got {text}")
    return number


def _parse_final_result(value: Any, label: str, errors: _Errors) -> str | None:
    text = _text(value)
    if text is None:
        errors.add(f"{label}: missing required value for 'final_result'")
        return None
    if text not in VALID_FINAL_RESULTS:
        errors.add(
            f"{label}: invalid final_result {text!r}; expected one of "
            f"{sorted(VALID_FINAL_RESULTS)}"
        )
        return None
    return text


def _parse_assessment_type(value: Any, label: str, errors: _Errors) -> str | None:
    text = _text(value)
    if text is None:
        errors.add(f"{label}: missing required value for 'assessment_type'")
        return None
    if text not in VALID_ASSESSMENT_TYPES:
        errors.add(
            f"{label}: invalid assessment_type {text!r}; expected one of "
            f"{sorted(VALID_ASSESSMENT_TYPES)}"
        )
        return None
    return text


def _verify_unique_grain(
    frame: pd.DataFrame, grain: tuple[str, ...], name: str, errors: _Errors
) -> None:
    duplicated = frame.duplicated(subset=list(grain), keep=False)
    if duplicated.any():
        sample = (
            frame.loc[duplicated, list(grain)]
            .drop_duplicates()
            .head(5)
            .to_dict(orient="records")
        )
        errors.add(
            f"{name}: {int(duplicated.sum())} row(s) duplicate the grain "
            f"{list(grain)}; examples: {sample}"
        )


def _build_courses(frame: pd.DataFrame, errors: _Errors) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, row in frame.iterrows():
        label = f"courses.csv: row {index + 2}"
        code = _text(row["code_module"])
        presentation = _text(row["code_presentation"])
        if code is None:
            errors.add(f"{label}: missing required value for 'code_module'")
        else:
            _check_length(code, 20, "code_module", label, errors)
        if presentation is None:
            errors.add(f"{label}: missing required value for 'code_presentation'")
        else:
            _check_length(presentation, 20, "code_presentation", label, errors)
        duration = _parse_int(
            row["module_presentation_length"],
            column="module_presentation_length",
            label=label,
            errors=errors,
            required=True,
            minimum=1,
        )
        if code is not None and presentation is not None and duration is not None:
            rows.append(
                {
                    "module_code": code,
                    "presentation_code": presentation,
                    "duration_days": duration,
                }
            )
    _verify_unique_grain(
        frame, ("code_module", "code_presentation"), "courses.csv", errors
    )
    return rows


def _build_student_info(
    frame: pd.DataFrame, errors: _Errors
) -> dict[tuple[str, str, str], dict[str, Any]]:
    rows: dict[tuple[str, str, str], dict[str, Any]] = {}
    for index, row in frame.iterrows():
        label = f"studentInfo.csv: row {index + 2}"
        code = _text(row["code_module"])
        presentation = _text(row["code_presentation"])
        student_id = _parse_int(
            row["id_student"],
            column="id_student",
            label=label,
            errors=errors,
            required=True,
            minimum=0,
        )
        previous_attempts = _parse_int(
            row["num_of_prev_attempts"],
            column="num_of_prev_attempts",
            label=label,
            errors=errors,
            required=False,
            minimum=0,
        )
        studied_credits = _parse_int(
            row["studied_credits"],
            column="studied_credits",
            label=label,
            errors=errors,
            required=False,
            minimum=0,
        )
        final_result = _parse_final_result(row["final_result"], label, errors)
        if code is None:
            errors.add(f"{label}: missing required value for 'code_module'")
        if presentation is None:
            errors.add(f"{label}: missing required value for 'code_presentation'")
        if None in (code, presentation, student_id):
            continue
        key = (code, presentation, str(student_id))
        if key in rows:
            errors.add(f"{label}: duplicate enrollment key {key}")
            continue
        rows[key] = {
            "module_code": code,
            "presentation_code": presentation,
            "external_student_id": str(student_id),
            "num_of_prev_attempts": previous_attempts,
            "studied_credits": studied_credits,
            "final_result": final_result,
        }
    _verify_unique_grain(
        frame,
        ("code_module", "code_presentation", "id_student"),
        "studentInfo.csv",
        errors,
    )
    return rows


def _build_registrations(
    frame: pd.DataFrame, errors: _Errors
) -> dict[tuple[str, str, str], dict[str, Any]]:
    rows: dict[tuple[str, str, str], dict[str, Any]] = {}
    for index, row in frame.iterrows():
        label = f"studentRegistration.csv: row {index + 2}"
        code = _text(row["code_module"])
        presentation = _text(row["code_presentation"])
        student_id = _parse_int(
            row["id_student"],
            column="id_student",
            label=label,
            errors=errors,
            required=True,
            minimum=0,
        )
        registration = _parse_int(
            row["date_registration"],
            column="date_registration",
            label=label,
            errors=errors,
            required=False,
        )
        unregistration = _parse_int(
            row["date_unregistration"],
            column="date_unregistration",
            label=label,
            errors=errors,
            required=False,
        )
        if (
            registration is not None
            and unregistration is not None
            and unregistration < registration
        ):
            errors.add(
                f"{label}: date_unregistration ({unregistration}) is before "
                f"date_registration ({registration})"
            )
        if code is None:
            errors.add(f"{label}: missing required value for 'code_module'")
        if presentation is None:
            errors.add(f"{label}: missing required value for 'code_presentation'")
        if None in (code, presentation, student_id):
            continue
        key = (code, presentation, str(student_id))
        if key in rows:
            errors.add(f"{label}: duplicate registration key {key}")
            continue
        rows[key] = {
            "registration_date_days": registration,
            "unregistration_date_days": unregistration,
        }
    _verify_unique_grain(
        frame,
        ("code_module", "code_presentation", "id_student"),
        "studentRegistration.csv",
        errors,
    )
    return rows


def _build_assessments(
    frame: pd.DataFrame, errors: _Errors
) -> tuple[list[dict[str, Any]], dict[str, tuple[str, str]]]:
    rows: list[dict[str, Any]] = []
    offering_by_id: dict[str, tuple[str, str]] = {}
    id_counts: dict[str, int] = {}
    for index, row in frame.iterrows():
        label = f"assessments.csv: row {index + 2}"
        code = _text(row["code_module"])
        presentation = _text(row["code_presentation"])
        assessment_id = _parse_int(
            row["id_assessment"],
            column="id_assessment",
            label=label,
            errors=errors,
            required=True,
            minimum=0,
        )
        assessment_type = _parse_assessment_type(
            row["assessment_type"], label, errors
        )
        due_date = _parse_int(
            row["date"],
            column="date",
            label=label,
            errors=errors,
            required=False,
        )
        weight = _parse_decimal(
            row["weight"],
            column="weight",
            label=label,
            errors=errors,
            required=True,
            minimum="0",
            maximum="100",
        )
        if code is None:
            errors.add(f"{label}: missing required value for 'code_module'")
        if presentation is None:
            errors.add(f"{label}: missing required value for 'code_presentation'")
        if None in (code, presentation, assessment_id, assessment_type, weight):
            continue
        external_id = str(assessment_id)
        id_counts[external_id] = id_counts.get(external_id, 0) + 1
        offering_by_id[external_id] = (code, presentation)
        rows.append(
            {
                "module_code": code,
                "presentation_code": presentation,
                "external_assessment_id": external_id,
                "assessment_type": assessment_type,
                "due_date_days": due_date,
                "weight": weight,
            }
        )

    for external_id, count in id_counts.items():
        if count > 1:
            errors.add(
                f"assessments.csv: id_assessment {external_id} appears {count} "
                "times; studentAssessment.csv references assessments globally"
            )
    _verify_unique_grain(
        frame,
        ("code_module", "code_presentation", "id_assessment"),
        "assessments.csv",
        errors,
    )
    return rows, offering_by_id


def _build_student_assessments(
    frame: pd.DataFrame,
    enrollment_keys: set[tuple[str, str, str]],
    assessment_offering: dict[str, tuple[str, str]],
    errors: _Errors,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, row in frame.iterrows():
        label = f"studentAssessment.csv: row {index + 2}"
        assessment_id = _parse_int(
            row["id_assessment"],
            column="id_assessment",
            label=label,
            errors=errors,
            required=True,
            minimum=0,
        )
        student_id = _parse_int(
            row["id_student"],
            column="id_student",
            label=label,
            errors=errors,
            required=True,
            minimum=0,
        )
        submitted = _parse_int(
            row["date_submitted"],
            column="date_submitted",
            label=label,
            errors=errors,
            required=True,
        )
        is_banked_number = _parse_int(
            row["is_banked"],
            column="is_banked",
            label=label,
            errors=errors,
            required=True,
        )
        if is_banked_number is not None and is_banked_number not in VALID_IS_BANKED:
            errors.add(
                f"{label}: 'is_banked' must be 0 or 1, got {is_banked_number}"
            )
        score = _parse_decimal(
            row["score"],
            column="score",
            label=label,
            errors=errors,
            required=False,
            minimum="0",
            maximum="100",
        )
        if None in (assessment_id, student_id, submitted, is_banked_number):
            continue
        assessment_key = str(assessment_id)
        offering = assessment_offering.get(assessment_key)
        if offering is None:
            errors.add(
                f"{label}: id_assessment {assessment_id} does not exist in "
                "assessments.csv"
            )
            continue
        module_code, presentation_code = offering
        enrollment_key = (str(student_id), module_code, presentation_code)
        if enrollment_key not in enrollment_keys:
            errors.add(
                f"{label}: student {student_id} has no enrollment in "
                f"{module_code}-{presentation_code} for assessment "
                f"{assessment_id} (cross-course reference)"
            )
            continue
        rows.append(
            {
                "external_student_id": str(student_id),
                "module_code": module_code,
                "presentation_code": presentation_code,
                "external_assessment_id": assessment_key,
                "submission_date_days": submitted,
                "is_banked": bool(is_banked_number),
                "score": score,
            }
        )
    _verify_unique_grain(
        frame,
        ("id_student", "id_assessment"),
        "studentAssessment.csv",
        errors,
    )
    return rows


def _build_vle_materials(
    frame: pd.DataFrame, errors: _Errors
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, row in frame.iterrows():
        label = f"vle.csv: row {index + 2}"
        site_id = _parse_int(
            row["id_site"],
            column="id_site",
            label=label,
            errors=errors,
            required=True,
            minimum=0,
        )
        code = _text(row["code_module"])
        presentation = _text(row["code_presentation"])
        activity_type = _text(row["activity_type"])
        week_from = _parse_int(
            row["week_from"],
            column="week_from",
            label=label,
            errors=errors,
            required=False,
        )
        week_to = _parse_int(
            row["week_to"],
            column="week_to",
            label=label,
            errors=errors,
            required=False,
        )
        if code is None:
            errors.add(f"{label}: missing required value for 'code_module'")
        if presentation is None:
            errors.add(f"{label}: missing required value for 'code_presentation'")
        if activity_type is None:
            errors.add(f"{label}: missing required value for 'activity_type'")
        else:
            _check_length(activity_type, 64, "activity_type", label, errors)
        if week_from is not None and week_to is not None and week_to < week_from:
            errors.add(
                f"{label}: week_to ({week_to}) is before week_from ({week_from})"
            )
        if None in (site_id, code, presentation, activity_type):
            continue
        rows.append(
            {
                "module_code": code,
                "presentation_code": presentation,
                "external_site_id": str(site_id),
                "activity_type": activity_type,
                "week_from": week_from,
                "week_to": week_to,
            }
        )
    _verify_unique_grain(
        frame,
        ("code_module", "code_presentation", "id_site"),
        "vle.csv",
        errors,
    )
    return rows


def _verify_relationships(
    offerings: list[dict[str, Any]],
    student_info: dict[tuple[str, str, str], dict[str, Any]],
    registrations: dict[tuple[str, str, str], dict[str, Any]],
    assessments: list[dict[str, Any]],
    materials: list[dict[str, Any]],
    errors: _Errors,
) -> None:
    course_keys = {
        (row["module_code"], row["presentation_code"]) for row in offerings
    }

    def _report_missing(
        keys: set[tuple[str, str]], name: str, key_label: str
    ) -> None:
        for key in sorted(keys - course_keys)[:20]:
            errors.add(
                f"{name}: {key_label} {key} does not exist in courses.csv"
            )

    _report_missing(
        {(key[0], key[1]) for key in student_info},
        "studentInfo.csv",
        "module/presentation",
    )
    _report_missing(
        {(key[0], key[1]) for key in registrations},
        "studentRegistration.csv",
        "module/presentation",
    )
    _report_missing(
        {(row["module_code"], row["presentation_code"]) for row in assessments},
        "assessments.csv",
        "module/presentation",
    )
    _report_missing(
        {(row["module_code"], row["presentation_code"]) for row in materials},
        "vle.csv",
        "module/presentation",
    )

    info_keys = set(student_info)
    registration_keys = set(registrations)
    for key in sorted(info_keys - registration_keys)[:20]:
        errors.add(
            f"studentRegistration.csv: no registration row for enrollment "
            f"{key} in studentInfo.csv"
        )
    for key in sorted(registration_keys - info_keys)[:20]:
        errors.add(
            f"studentRegistration.csv: enrollment {key} does not exist in "
            "studentInfo.csv"
        )

    # submissions were already checked against the assessment/enrollment maps.


def load_and_validate(
    data_dir: str | Path, profile_path: str | Path
) -> PreparedImport:
    """Validate the six approved CSVs and build database-ready rows.

    No database access or write happens here.
    """

    data_dir = Path(data_dir)
    profile_path = Path(profile_path)
    errors = _Errors()

    paths = _verify_files_and_checksums(data_dir, profile_path, errors)
    errors.raise_if_any()

    try:
        profile = json.loads(Path(profile_path).read_text())
    except (OSError, json.JSONDecodeError) as exc:  # pragma: no cover - checked above
        raise OuladValidationError([f"Could not read exploration profile: {exc}"])

    frames: dict[str, pd.DataFrame] = {}
    for name, path in paths.items():
        frame = _read_csv(path, errors)
        frames[name] = frame
    _verify_columns(frames, errors)
    _verify_profile_row_counts(frames, profile, errors)
    errors.raise_if_any()

    offerings = _build_courses(frames["courses.csv"], errors)
    student_info = _build_student_info(frames["studentInfo.csv"], errors)
    registrations = _build_registrations(
        frames["studentRegistration.csv"], errors
    )
    assessments, assessment_offering = _build_assessments(
        frames["assessments.csv"], errors
    )
    materials = _build_vle_materials(frames["vle.csv"], errors)

    enrollment_keys = {
        (info["external_student_id"], key[0], key[1])
        for key, info in student_info.items()
    }
    submissions = _build_student_assessments(
        frames["studentAssessment.csv"],
        enrollment_keys,
        assessment_offering,
        errors,
    )

    errors.raise_if_any()

    _verify_relationships(
        offerings,
        student_info,
        registrations,
        assessments,
        materials,
        errors,
    )
    errors.raise_if_any()

    enrollments: list[dict[str, Any]] = []
    for key in sorted(student_info):
        info = student_info[key]
        registration = registrations[key]
        enrollments.append(
            {
                "external_student_id": info["external_student_id"],
                "module_code": info["module_code"],
                "presentation_code": info["presentation_code"],
                "registration_date_days": registration[
                    "registration_date_days"
                ],
                "unregistration_date_days": registration[
                    "unregistration_date_days"
                ],
                "final_result": info["final_result"],
                "studied_credits": info["studied_credits"],
                "num_of_prev_attempts": info["num_of_prev_attempts"],
            }
        )

    module_codes = sorted(
        {row["module_code"] for row in offerings}
    )
    students = sorted(
        {info["external_student_id"] for info in student_info.values()}
    )

    return PreparedImport(
        module_codes=module_codes,
        offerings=offerings,
        students=[{"external_student_id": value} for value in students],
        enrollments=enrollments,
        assessments=assessments,
        submissions=submissions,
        materials=materials,
        file_rows={name: len(frame) for name, frame in frames.items()},
    )


def validate_target_database() -> dict[str, str]:
    """Refuse to import into anything that looks like a test database."""

    errors = _Errors()
    if connection.vendor != "postgresql":
        errors.add(
            f"Target database vendor is {connection.vendor!r}; PostgreSQL is "
            "required for this import."
        )
    name = str(connection.settings_dict.get("NAME") or "")
    test_name = os.getenv("TEST_DB_TEST_NAME", "test_student_prediction_test_db")
    if not name:
        errors.add("Target database name is empty.")
    if name.startswith("test_") or name == test_name:
        errors.add(
            f"Target database {name!r} looks like an automated test database. "
            "Refusing to import into it."
        )
    errors.raise_if_any()
    return {
        "vendor": connection.vendor,
        "name": name,
        "host": str(connection.settings_dict.get("HOST") or ""),
        "port": str(connection.settings_dict.get("PORT") or ""),
    }


def _expected_sets(prepared: PreparedImport) -> dict[str, set[tuple[str, ...]]]:
    return {
        "modules": {(code,) for code in prepared.module_codes},
        "offerings": {
            (row["module_code"], row["presentation_code"])
            for row in prepared.offerings
        },
        "students": {(row["external_student_id"],) for row in prepared.students},
        "enrollments": {
            (
                row["external_student_id"],
                row["module_code"],
                row["presentation_code"],
            )
            for row in prepared.enrollments
        },
        "assessments": {
            (
                row["module_code"],
                row["presentation_code"],
                row["external_assessment_id"],
            )
            for row in prepared.assessments
        },
        "submissions": {
            (
                row["external_student_id"],
                row["module_code"],
                row["presentation_code"],
                row["external_assessment_id"],
            )
            for row in prepared.submissions
        },
        "materials": {
            (
                row["module_code"],
                row["presentation_code"],
                row["external_site_id"],
            )
            for row in prepared.materials
        },
    }


def inspect_existing(prepared: PreparedImport) -> ExistingState:
    """Compare the database with the validated source data.

    Unrelated records (for example synthetic demo students, other modules, or
    other OULAD ids) are ignored and never deleted or modified.
    """

    module_codes = prepared.module_codes
    student_ids = [row["external_student_id"] for row in prepared.students]

    existing_modules = set(
        Module.objects.filter(code__in=module_codes).values_list("code", flat=True)
    )
    existing_offerings = set(
        CourseOffering.objects.filter(
            module__code__in=module_codes
        ).values_list("module__code", "presentation_code")
    )
    existing_students = set(
        Student.objects.filter(
            data_source=Student.DataSource.OULAD,
            external_student_id__in=student_ids,
        ).values_list("external_student_id", flat=True)
    )
    existing_enrollments = set(
        Enrollment.objects.filter(
            student__data_source=Student.DataSource.OULAD,
            student__external_student_id__in=student_ids,
            course_offering__module__code__in=module_codes,
        ).values_list(
            "student__external_student_id",
            "course_offering__module__code",
            "course_offering__presentation_code",
        )
    )
    existing_assessments = set(
        Assessment.objects.filter(
            course_offering__module__code__in=module_codes
        ).values_list(
            "course_offering__module__code",
            "course_offering__presentation_code",
            "external_assessment_id",
        )
    )
    existing_submissions = set(
        Submission.objects.filter(
            enrollment__student__data_source=Student.DataSource.OULAD,
            enrollment__student__external_student_id__in=student_ids,
            assessment__course_offering__module__code__in=module_codes,
        ).values_list(
            "enrollment__student__external_student_id",
            "assessment__course_offering__module__code",
            "assessment__course_offering__presentation_code",
            "assessment__external_assessment_id",
        )
    )
    existing_materials = set(
        VLEMaterial.objects.filter(
            course_offering__module__code__in=module_codes
        ).values_list(
            "course_offering__module__code",
            "course_offering__presentation_code",
            "external_site_id",
        )
    )

    existing_sets: dict[str, set[tuple[str, ...]]] = {
        "modules": {(code,) for code in existing_modules},
        "offerings": existing_offerings,
        "students": {(value,) for value in existing_students},
        "enrollments": existing_enrollments,
        "assessments": existing_assessments,
        "submissions": existing_submissions,
        "materials": existing_materials,
    }
    expected_sets = _expected_sets(prepared)

    counts = {
        "Module": len(existing_modules),
        "CourseOffering": len(existing_offerings),
        "Student": len(existing_students),
        "Enrollment": len(existing_enrollments),
        "Assessment": len(existing_assessments),
        "Submission": len(existing_submissions),
        "VLEMaterial": len(existing_materials),
    }

    if all(value == 0 for value in counts.values()):
        status = "empty"
        details = ["The database is empty for the validated OULAD keys."]
    else:
        status = "complete"
        details = []
        for name, expected in expected_sets.items():
            existing = existing_sets[name]
            missing = expected - existing
            unexpected = existing - expected
            if missing or unexpected:
                status = "conflict"
                if missing:
                    details.append(
                        f"{name}: {len(missing)} expected record(s) are missing "
                        f"(examples: {sorted(missing)[:3]})"
                    )
                if unexpected:
                    details.append(
                        f"{name}: {len(unexpected)} unexpected record(s) exist "
                        f"(examples: {sorted(unexpected)[:3]})"
                    )
        if status == "complete":
            details.append(
                "A complete import matching the validated source files already "
                "exists; no records will be written."
            )

    return ExistingState(status=status, counts=counts, details=details)


def _bulk_create(model: type, objects: list[Any], batch_size: int = BATCH_SIZE) -> None:
    if objects:
        model.objects.bulk_create(objects, batch_size=batch_size)


def _write_prepared(prepared: PreparedImport) -> dict[str, int]:
    now = timezone.now()

    module_objects = [Module(code=code, name="") for code in prepared.module_codes]
    _bulk_create(Module, module_objects)
    module_by_code = {obj.code: obj for obj in module_objects}

    offering_objects = [
        CourseOffering(
            module=module_by_code[row["module_code"]],
            presentation_code=row["presentation_code"],
            duration_days=row["duration_days"],
            start_date=None,
        )
        for row in prepared.offerings
    ]
    _bulk_create(CourseOffering, offering_objects)
    offering_by_key = {
        (obj.module.code, obj.presentation_code): obj for obj in offering_objects
    }

    student_objects = [
        Student(
            external_student_id=row["external_student_id"],
            full_name="",
            data_source=Student.DataSource.OULAD,
            created_at=now,
            updated_at=now,
        )
        for row in prepared.students
    ]
    _bulk_create(Student, student_objects)
    student_by_external_id = {
        obj.external_student_id: obj for obj in student_objects
    }

    enrollment_objects = [
        Enrollment(
            student=student_by_external_id[row["external_student_id"]],
            course_offering=offering_by_key[
                (row["module_code"], row["presentation_code"])
            ],
            registration_date_days=row["registration_date_days"],
            unregistration_date_days=row["unregistration_date_days"],
            final_result=row["final_result"],
            studied_credits=row["studied_credits"],
            num_of_prev_attempts=row["num_of_prev_attempts"],
            created_at=now,
        )
        for row in prepared.enrollments
    ]
    _bulk_create(Enrollment, enrollment_objects)
    enrollment_by_key = {
        (
            obj.student.external_student_id,
            obj.course_offering.module.code,
            obj.course_offering.presentation_code,
        ): obj
        for obj in enrollment_objects
    }

    assessment_objects = [
        Assessment(
            external_assessment_id=row["external_assessment_id"],
            course_offering=offering_by_key[
                (row["module_code"], row["presentation_code"])
            ],
            assessment_type=row["assessment_type"],
            due_date_days=row["due_date_days"],
            weight=row["weight"],
        )
        for row in prepared.assessments
    ]
    _bulk_create(Assessment, assessment_objects)
    assessment_by_key = {
        (
            obj.course_offering.module.code,
            obj.course_offering.presentation_code,
            obj.external_assessment_id,
        ): obj
        for obj in assessment_objects
    }

    submission_objects = [
        Submission(
            enrollment=enrollment_by_key[
                (
                    row["external_student_id"],
                    row["module_code"],
                    row["presentation_code"],
                )
            ],
            assessment=assessment_by_key[
                (
                    row["module_code"],
                    row["presentation_code"],
                    row["external_assessment_id"],
                )
            ],
            submission_date_days=row["submission_date_days"],
            is_banked=row["is_banked"],
            score=row["score"],
        )
        for row in prepared.submissions
    ]
    _bulk_create(Submission, submission_objects, batch_size=SUBMISSION_BATCH_SIZE)

    material_objects = [
        VLEMaterial(
            external_site_id=row["external_site_id"],
            course_offering=offering_by_key[
                (row["module_code"], row["presentation_code"])
            ],
            activity_type=row["activity_type"],
            week_from=row["week_from"],
            week_to=row["week_to"],
        )
        for row in prepared.materials
    ]
    _bulk_create(VLEMaterial, material_objects)

    return {
        "Module": len(module_objects),
        "CourseOffering": len(offering_objects),
        "Student": len(student_objects),
        "Enrollment": len(enrollment_objects),
        "Assessment": len(assessment_objects),
        "Submission": len(submission_objects),
        "VLEMaterial": len(material_objects),
        "VLEInteraction": 0,
    }


def run_oulad_import(
    data_dir: str | Path,
    profile_path: str | Path,
    *,
    dry_run: bool = False,
) -> ImportSummary:
    """Validate and (unless ``dry_run``) import the six OULAD core files."""

    started = time.monotonic()
    prepared = load_and_validate(data_dir, profile_path)
    database = validate_target_database()
    state = inspect_existing(prepared)

    if state.status == "conflict":
        raise OuladImportConflictError(
            "The target database contains a partial or conflicting OULAD "
            "import. Nothing was written. Resolve the differences or use a "
            "clean database before importing.",
            state.details,
        )

    created_counts = {key: 0 for key in prepared.counts}
    if dry_run:
        if state.status == "empty":
            created_counts = dict(prepared.counts)
    elif state.status == "complete":
        created_counts = {key: 0 for key in prepared.counts}
    else:
        with transaction.atomic():
            created_counts = _write_prepared(prepared)

    return ImportSummary(
        dry_run=dry_run,
        status=state.status,
        database=database,
        source_rows=prepared.file_rows,
        expected_counts=prepared.counts,
        existing_counts=state.counts,
        created_counts=created_counts,
        duration_seconds=time.monotonic() - started,
    )
