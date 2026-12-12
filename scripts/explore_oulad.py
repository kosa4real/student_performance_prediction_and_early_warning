#!/usr/bin/env python3
"""Explore and verify the raw OULAD CSV files.

This script is intentionally read-only with respect to the raw dataset. It:

* profiles every expected CSV file (rows, columns, dtypes, missing values,
  duplicates, samples, min/max, file size);
* checks the relationships between the seven OULAD tables;
* summarises the academic outcomes and the proposed day-28 cohort;
* verifies that the proposed machine-learning features can be derived;
* writes machine-readable statistics to datasets/processed/oulad_profile.json.

Large files (studentVle.csv) are scanned in chunks for the basic profile.
The duplicate/relationship checks load only the compact key columns needed for
those checks, never the full raw file into a wide DataFrame.

Usage:
    .venv/bin/python scripts/explore_oulad.py
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "datasets" / "raw" / "oulad"
PROCESSED_DIR = PROJECT_ROOT / "datasets" / "processed"
PROFILE_PATH = PROCESSED_DIR / "oulad_profile.json"

NA_VALUES = ["?"]
CHUNK_SIZE = 1_000_000

DATASET_INFO = {
    "name": "Open University Learning Analytics Dataset (OULAD)",
    "uci_url": "https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset",
    "official_source": "https://analyse.kmi.open.ac.uk/open_dataset/",
    "uci_archive_url": "https://archive.ics.uci.edu/static/public/349/open+university+learning+analytics+dataset.zip",
    "uci_archive_sha256": "f2ed1902616c1fe8d2824d872c0b7d2d72be435bf0124d077044fe4be2c6d3e4",
    "download_date": "2026-12-11",
    "license": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
    "citation": (
        "Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). Open University "
        "Learning Analytics dataset. Scientific Data, 4, 170171. "
        "https://doi.org/10.1038/sdata.2017.171. UCI Machine Learning "
        "Repository DOI: https://doi.org/10.24432/C5KK69."
    ),
}

# Grain used by the Django models. The studentVle grain is the one currently
# enforced by academics.VLEInteraction (enrollment + material + day).
ENROLLMENT_KEY = ["code_module", "code_presentation", "id_student"]
SUBMISSION_KEY = ["id_student", "id_assessment"]
VLE_INTERACTION_KEY = [
    "code_module",
    "code_presentation",
    "id_student",
    "id_site",
    "date",
]

FILES = {
    "courses.csv": {
        "rows_documented": 22,
        "grain": ["code_module", "code_presentation"],
        "numeric_columns": ["module_presentation_length"],
        "categorical_columns": ["code_module", "code_presentation"],
        "dtype": {
            "code_module": "category",
            "code_presentation": "category",
            "module_presentation_length": "int32",
        },
    },
    "studentInfo.csv": {
        "rows_documented": 32593,
        "grain": ENROLLMENT_KEY,
        "numeric_columns": ["id_student", "num_of_prev_attempts", "studied_credits"],
        "categorical_columns": [
            "code_module",
            "code_presentation",
            "gender",
            "region",
            "highest_education",
            "imd_band",
            "age_band",
            "disability",
            "final_result",
        ],
        "sample_exclude": [
            "gender",
            "region",
            "highest_education",
            "imd_band",
            "age_band",
            "disability",
        ],
        "dtype": {
            "code_module": "category",
            "code_presentation": "category",
            "id_student": "int64",
            "num_of_prev_attempts": "int16",
            "studied_credits": "int32",
            "final_result": "category",
        },
    },
    "studentRegistration.csv": {
        "rows_documented": 32593,
        "grain": ENROLLMENT_KEY,
        "numeric_columns": ["id_student", "date_registration", "date_unregistration"],
        "categorical_columns": ["code_module", "code_presentation"],
        "dtype": {
            "code_module": "category",
            "code_presentation": "category",
            "id_student": "int64",
            "date_registration": "float64",
            "date_unregistration": "float64",
        },
    },
    "assessments.csv": {
        "rows_documented": 206,
        "grain": ["code_module", "code_presentation", "id_assessment"],
        "numeric_columns": ["id_assessment", "date", "weight"],
        "categorical_columns": [
            "code_module",
            "code_presentation",
            "assessment_type",
        ],
        "dtype": {
            "code_module": "category",
            "code_presentation": "category",
            "id_assessment": "int64",
            "assessment_type": "category",
            "date": "float64",
            "weight": "float64",
        },
    },
    "studentAssessment.csv": {
        "rows_documented": 173912,
        "grain": SUBMISSION_KEY,
        "numeric_columns": [
            "id_assessment",
            "id_student",
            "date_submitted",
            "is_banked",
            "score",
        ],
        "categorical_columns": [],
        "dtype": {
            "id_assessment": "int64",
            "id_student": "int64",
            "date_submitted": "int32",
            "is_banked": "int8",
            "score": "float64",
        },
    },
    "vle.csv": {
        "rows_documented": 6364,
        "grain": ["code_module", "code_presentation", "id_site"],
        "numeric_columns": ["id_site", "week_from", "week_to"],
        "categorical_columns": [
            "code_module",
            "code_presentation",
            "activity_type",
        ],
        "dtype": {
            "id_site": "int64",
            "code_module": "category",
            "code_presentation": "category",
            "activity_type": "category",
            "week_from": "float64",
            "week_to": "float64",
        },
    },
    "studentVle.csv": {
        "rows_documented": 10655280,
        "grain": VLE_INTERACTION_KEY,
        "numeric_columns": ["id_student", "id_site", "date", "sum_click"],
        "categorical_columns": ["code_module", "code_presentation"],
        "large": True,
        "dtype": {
            "code_module": "category",
            "code_presentation": "category",
            "id_student": "int64",
            "id_site": "int64",
            "date": "int32",
            "sum_click": "int32",
        },
    },
}

EXPECTED_FILE_ORDER = [
    "courses.csv",
    "studentInfo.csv",
    "studentRegistration.csv",
    "assessments.csv",
    "studentAssessment.csv",
    "vle.csv",
    "studentVle.csv",
]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def json_value(value):
    """Convert a pandas/numpy scalar into a JSON-serialisable value."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if value is pd.NA:
        return None
    return value


def records(df: pd.DataFrame, n: int = 2, exclude=()) -> list[dict]:
    """Return up to ``n`` sample records with excluded columns removed."""
    columns = [c for c in df.columns if c not in set(exclude)]
    rows = df.head(n)[columns].to_dict(orient="records")
    return [{key: json_value(value) for key, value in row.items()} for row in rows]


def counts(series: pd.Series) -> dict:
    """Return a JSON-safe value-count dictionary."""
    return {
        str(key): int(value)
        for key, value in series.value_counts(dropna=False).items()
    }


def human_size(size_bytes: int) -> str:
    size = float(size_bytes)
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def optional_int(value):
    """Return an int for whole-number day fields, or None when missing."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return int(value)


def read_csv(name: str, **kwargs) -> pd.DataFrame:
    """Read a raw OULAD CSV file with the documented missing-value marker."""
    path = RAW_DIR / name
    return pd.read_csv(
        path,
        na_values=NA_VALUES,
        dtype=FILES[name]["dtype"],
        **kwargs,
    )


# ---------------------------------------------------------------------------
# 1. File profiles
# ---------------------------------------------------------------------------


def profile_file(name: str, path: Path) -> dict:
    """Profile one CSV in chunks without loading a wide large DataFrame."""
    spec = FILES[name]
    row_count = 0
    missing = None
    min_max = {}
    categorical_counts = {c: Counter() for c in spec["categorical_columns"]}
    sample = []
    dtypes = {}

    for chunk in pd.read_csv(
        path,
        na_values=NA_VALUES,
        dtype=spec["dtype"],
        chunksize=CHUNK_SIZE,
    ):
        if not sample:
            dtypes = {column: str(dtype) for column, dtype in chunk.dtypes.items()}
            sample = records(chunk, n=2, exclude=spec.get("sample_exclude", []))

        row_count += len(chunk)

        chunk_missing = chunk.isna().sum()
        missing = chunk_missing if missing is None else missing + chunk_missing

        for column in spec["numeric_columns"]:
            values = pd.to_numeric(chunk[column], errors="coerce").dropna()
            if values.empty:
                continue
            low, high = values.min(), values.max()
            if column not in min_max:
                min_max[column] = [low, high]
            else:
                min_max[column][0] = min(min_max[column][0], low)
                min_max[column][1] = max(min_max[column][1], high)

        for column in spec["categorical_columns"]:
            for key, value in chunk[column].value_counts(dropna=True).items():
                categorical_counts[column][str(key)] += int(value)

    missing_counts = {
        column: int(missing[column]) for column in missing.index
    }
    missing_percent = {
        column: round(value / row_count * 100, 4) if row_count else None
        for column, value in missing_counts.items()
    }

    return {
        "file": name,
        "file_size_bytes": path.stat().st_size,
        "file_size_human": human_size(path.stat().st_size),
        "sha256": sha256_file(path),
        "rows": row_count,
        "columns": len(dtypes),
        "column_names": list(dtypes),
        "dtypes": dtypes,
        "documented_rows": spec.get("rows_documented"),
        "row_count_matches_documentation": row_count == spec.get("rows_documented"),
        "missing_values": missing_counts,
        "missing_percent": missing_percent,
        "sample_records": sample,
        "sample_excluded_columns": spec.get("sample_exclude", []),
        "min_max": {
            column: [json_value(low), json_value(high)]
            for column, (low, high) in min_max.items()
        },
        "categorical_value_counts": {
            column: dict(sorted(counter.items()))
            for column, counter in categorical_counts.items()
        },
    }


def duplicate_summary(name: str, df: pd.DataFrame) -> dict:
    """Count exact duplicate rows and duplicate rows at the model grain."""
    spec = FILES[name]
    result = {
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "grain": spec["grain"],
    }
    if spec["grain"]:
        duplicate_rows = int(df.duplicated(subset=spec["grain"]).sum())
        distinct_keys = int(len(df.drop_duplicates(subset=spec["grain"])))
        result.update(
            {
                "duplicate_rows_at_grain": duplicate_rows,
                "distinct_grain_keys": distinct_keys,
                "grain_is_unique": duplicate_rows == 0,
            }
        )
    return result


# ---------------------------------------------------------------------------
# 2. Relationship checks
# ---------------------------------------------------------------------------


def analyse_relationships(
    courses: pd.DataFrame,
    student_info: pd.DataFrame,
    registration: pd.DataFrame,
    assessments: pd.DataFrame,
    student_assessment: pd.DataFrame,
    vle: pd.DataFrame,
    student_vle: pd.DataFrame,
) -> dict:
    result = {}

    # --- Course structure -------------------------------------------------
    course_pairs = courses[["code_module", "code_presentation"]].drop_duplicates()
    result["course_structure"] = {
        "course_rows": int(len(courses)),
        "unique_modules": int(courses["code_module"].nunique()),
        "unique_module_presentations": int(len(course_pairs)),
        "duplicate_module_presentation_rows": int(
            courses.duplicated(["code_module", "code_presentation"]).sum()
        ),
        "module_codes": sorted(courses["code_module"].astype(str).unique().tolist()),
        "presentation_codes": sorted(
            courses["code_presentation"].astype(str).unique().tolist()
        ),
        "duration_days_min": int(courses["module_presentation_length"].min()),
        "duration_days_max": int(courses["module_presentation_length"].max()),
    }

    # Every referenced module/presentation must exist in courses.csv.
    course_keys = set(
        course_pairs.itertuples(index=False, name=None)
    )
    course_reference_checks = {}
    for label, frame in [
        ("studentInfo.csv", student_info),
        ("studentRegistration.csv", registration),
        ("assessments.csv", assessments),
        ("vle.csv", vle),
        ("studentVle.csv", student_vle),
    ]:
        referenced = set(
            frame[["code_module", "code_presentation"]]
            .drop_duplicates()
            .itertuples(index=False, name=None)
        )
        course_reference_checks[label] = {
            "distinct_module_presentation_pairs": int(len(referenced)),
            "unresolved_pairs": int(len(referenced - course_keys)),
        }
    result["course_reference_checks"] = course_reference_checks

    # --- Student / enrollment identity ------------------------------------
    info_keys = student_info[ENROLLMENT_KEY].drop_duplicates()
    result["enrollment_identity"] = {
        "enrollment_rows": int(len(student_info)),
        "unique_students": int(student_info["id_student"].nunique()),
        "duplicate_enrollment_rows": int(
            student_info.duplicated(ENROLLMENT_KEY).sum()
        ),
        "students_with_multiple_enrollments": int(
            (student_info.groupby("id_student").size() > 1).sum()
        ),
        "max_enrollments_per_student": int(
            student_info.groupby("id_student").size().max()
        ),
        "enrollments_per_student_distribution": {
            str(k): int(v)
            for k, v in student_info.groupby("id_student")
            .size()
            .value_counts()
            .sort_index()
            .items()
        },
    }

    # --- Registration ------------------------------------------------------
    registration_merged = registration.merge(
        student_info[ENROLLMENT_KEY + ["final_result"]],
        on=ENROLLMENT_KEY,
        how="left",
        validate="one_to_one",
    )
    key_match = student_info[ENROLLMENT_KEY].merge(
        registration[ENROLLMENT_KEY].assign(in_registration=1),
        on=ENROLLMENT_KEY,
        how="outer",
        indicator=True,
    )["_merge"].value_counts()
    early_withdrawal = registration_merged["date_unregistration"] < 28

    result["registration"] = {
        "registration_rows": int(len(registration)),
        "duplicate_registration_rows": int(
            registration.duplicated(ENROLLMENT_KEY).sum()
        ),
        "key_match_with_studentInfo": {
            str(key): int(value) for key, value in key_match.items()
        },
        "registration_date_min": optional_int(
            registration["date_registration"].min()
        ),
        "registration_date_max": optional_int(
            registration["date_registration"].max()
        ),
        "unregistration_date_min": optional_int(
            registration["date_unregistration"].min()
        ),
        "unregistration_date_max": optional_int(
            registration["date_unregistration"].max()
        ),
        "missing_registration_dates": int(
            registration["date_registration"].isna().sum()
        ),
        "missing_unregistration_dates": int(
            registration["date_unregistration"].isna().sum()
        ),
        "negative_registration_dates": int(
            (registration["date_registration"] < 0).sum()
        ),
        "negative_unregistration_dates": int(
            (registration["date_unregistration"] < 0).sum()
        ),
        "registered_on_day_28": int(
            (registration["date_registration"] == 28).sum()
        ),
        "registered_after_day_28": int(
            (registration["date_registration"] > 28).sum()
        ),
        "withdrawn_before_day_28": int(early_withdrawal.sum()),
        "withdrawn_on_day_28": int(
            (registration["date_unregistration"] == 28).sum()
        ),
        "withdrawn_after_day_28": int(
            (registration["date_unregistration"] > 28).sum()
        ),
        "withdrawn_missing_unregistration": int(
            (
                (registration_merged["final_result"] == "Withdrawn")
                & registration_merged["date_unregistration"].isna()
            ).sum()
        ),
        "not_withdrawn_with_unregistration": int(
            (
                (registration_merged["final_result"] != "Withdrawn")
                & registration_merged["date_unregistration"].notna()
            ).sum()
        ),
        "not_withdrawn_with_unregistration_outcomes": counts(
            registration_merged.loc[
                (registration_merged["final_result"] != "Withdrawn")
                & registration_merged["date_unregistration"].notna(),
                "final_result",
            ]
        ),
        "unregistration_before_registration": int(
            (
                registration_merged["date_unregistration"].notna()
                & registration_merged["date_registration"].notna()
                & (
                    registration_merged["date_unregistration"]
                    < registration_merged["date_registration"]
                )
            ).sum()
        ),
        "outcomes_by_early_withdrawal": {
            str(bool(early)): {
                str(outcome): int(value)
                for outcome, value in row.items()
            }
            for early, row in pd.crosstab(
                early_withdrawal, registration_merged["final_result"]
            ).iterrows()
        },
    }

    # --- Assessments -------------------------------------------------------
    total_weight = assessments.groupby(
        ["code_module", "code_presentation"], observed=True
    )["weight"].sum()
    result["assessments"] = {
        "assessment_rows": int(len(assessments)),
        "unique_assessment_ids": int(assessments["id_assessment"].nunique()),
        "duplicate_assessment_rows": int(
            assessments.duplicated(
                ["code_module", "code_presentation", "id_assessment"]
            ).sum()
        ),
        "assessment_type_counts": counts(assessments["assessment_type"]),
        "weight_min": float(assessments["weight"].min()),
        "weight_max": float(assessments["weight"].max()),
        "weight_outside_0_100": int(
            ((assessments["weight"] < 0) | (assessments["weight"] > 100)).sum()
        ),
        "due_date_min": optional_int(assessments["date"].min()),
        "due_date_max": optional_int(assessments["date"].max()),
        "missing_due_dates": int(assessments["date"].isna().sum()),
        "negative_due_dates": int((assessments["date"] < 0).sum()),
        "due_dates_in_window": int(
            ((assessments["date"] >= 0) & (assessments["date"] < 28)).sum()
        ),
        "presentation_weight_sum_min": float(total_weight.min()),
        "presentation_weight_sum_max": float(total_weight.max()),
    }

    # --- Submissions -------------------------------------------------------
    assessment_map = assessments[
        ["id_assessment", "code_module", "code_presentation", "assessment_type", "date"]
    ]
    submissions = student_assessment.merge(
        assessment_map, on="id_assessment", how="left", validate="many_to_one"
    )
    submissions = submissions.merge(
        info_keys.assign(matched_enrollment=1),
        on=ENROLLMENT_KEY,
        how="left",
    )
    early_submissions = submissions[
        (submissions["is_banked"] == 0)
        & (submissions["date_submitted"] >= 0)
        & (submissions["date_submitted"] < 28)
    ]
    banked = submissions[submissions["is_banked"] == 1]

    result["submissions"] = {
        "submission_rows": int(len(student_assessment)),
        "missing_scores": int(student_assessment["score"].isna().sum()),
        "duplicate_submission_rows": int(
            student_assessment.duplicated(SUBMISSION_KEY).sum()
        ),
        "submissions_with_unknown_assessment": int(
            submissions["code_module"].isna().sum()
        ),
        "submissions_without_enrollment": int(
            submissions["matched_enrollment"].isna().sum()
        ),
        "submission_date_min": int(student_assessment["date_submitted"].min()),
        "submission_date_max": int(student_assessment["date_submitted"].max()),
        "negative_submission_dates": int(
            (student_assessment["date_submitted"] < 0).sum()
        ),
        "negative_non_banked_submission_dates": int(
            (
                (student_assessment["is_banked"] == 0)
                & (student_assessment["date_submitted"] < 0)
            ).sum()
        ),
        "score_min": float(student_assessment["score"].min()),
        "score_max": float(student_assessment["score"].max()),
        "scores_outside_0_100": int(
            (
                (student_assessment["score"] < 0)
                | (student_assessment["score"] > 100)
            ).sum()
        ),
        "banked_submission_count": int((student_assessment["is_banked"] == 1).sum()),
        "banked_submission_students": int(banked["id_student"].nunique()),
        "banked_submission_assessments": int(banked["id_assessment"].nunique()),
        "banked_date_values": [
            int(value) for value in sorted(banked["date_submitted"].unique())
        ],
        "banked_with_missing_score": int(banked["score"].isna().sum()),
        "early_non_banked_submissions": int(len(early_submissions)),
        "early_non_banked_students": int(early_submissions["id_student"].nunique()),
        "early_non_banked_distinct_assessments": int(
            early_submissions[["id_student", "id_assessment"]].drop_duplicates().shape[0]
        ),
        "early_non_banked_with_score": int(early_submissions["score"].notna().sum()),
        "early_non_banked_without_score": int(early_submissions["score"].isna().sum()),
        "early_non_banked_by_assessment_type": counts(
            early_submissions["assessment_type"]
        ),
        "early_banked_submissions_in_window": int(
            (
                (submissions["is_banked"] == 1)
                & (submissions["date_submitted"] >= 0)
                & (submissions["date_submitted"] < 28)
            ).sum()
        ),
    }

    # --- VLE materials -----------------------------------------------------
    result["vle_materials"] = {
        "material_rows": int(len(vle)),
        "unique_site_ids": int(vle["id_site"].nunique()),
        "duplicate_material_rows": int(
            vle.duplicated(["code_module", "code_presentation", "id_site"]).sum()
        ),
        "activity_type_counts": counts(vle["activity_type"]),
        "missing_week_from": int(vle["week_from"].isna().sum()),
        "missing_week_to": int(vle["week_to"].isna().sum()),
        "week_from_min": optional_int(vle["week_from"].min()),
        "week_from_max": optional_int(vle["week_from"].max()),
        "week_to_before_week_from": int(
            (
                vle["week_from"].notna()
                & vle["week_to"].notna()
                & (vle["week_to"] < vle["week_from"])
            ).sum()
        ),
    }

    # --- VLE interactions --------------------------------------------------
    grouped = student_vle.groupby(VLE_INTERACTION_KEY, observed=True, sort=False)[
        "sum_click"
    ].agg(["size", "nunique"])

    window = student_vle[
        (student_vle["date"] >= 0) & (student_vle["date"] < 28)
    ]
    window_with_type = window.merge(
        vle[["id_site", "activity_type"]], on="id_site", how="left"
    )

    interaction_keys = student_vle[ENROLLMENT_KEY].drop_duplicates()
    missing_enrollments = interaction_keys.merge(
        info_keys.assign(found=1), on=ENROLLMENT_KEY, how="left"
    )["found"].isna().sum()

    site_lookup = vle[["code_module", "code_presentation", "id_site"]].assign(
        found=1
    )
    material_keys = student_vle[
        ["code_module", "code_presentation", "id_site"]
    ].drop_duplicates()
    missing_materials = material_keys.merge(
        site_lookup, on=["code_module", "code_presentation", "id_site"], how="left"
    )["found"].isna().sum()

    weekly = {}
    for label, low, high in [
        ("week_1_days_0_6", 0, 6),
        ("week_2_days_7_13", 7, 13),
        ("week_3_days_14_20", 14, 20),
        ("week_4_days_21_27", 21, 27),
    ]:
        subset = window[(window["date"] >= low) & (window["date"] <= high)]
        weekly[label] = {
            "rows": int(len(subset)),
            "clicks": int(subset["sum_click"].sum()),
        }

    result["vle_interactions"] = {
        "interaction_rows": int(len(student_vle)),
        "distinct_enrollment_keys": int(len(interaction_keys)),
        "missing_values": {
            column: int(value)
            for column, value in student_vle.isna().sum().items()
        },
        "date_min": int(student_vle["date"].min()),
        "date_max": int(student_vle["date"].max()),
        "negative_date_rows": int((student_vle["date"] < 0).sum()),
        "sum_click_min": int(student_vle["sum_click"].min()),
        "sum_click_max": int(student_vle["sum_click"].max()),
        "zero_sum_click_rows": int((student_vle["sum_click"] == 0).sum()),
        "negative_sum_click_rows": int((student_vle["sum_click"] < 0).sum()),
        "exact_duplicate_rows": int(student_vle.duplicated().sum()),
        "duplicate_rows_at_grain": int(
            student_vle.duplicated(VLE_INTERACTION_KEY).sum()
        ),
        "distinct_grain_keys": int(len(grouped)),
        "duplicate_groups": int((grouped["size"] > 1).sum()),
        "duplicate_groups_identical_clicks": int(
            ((grouped["size"] > 1) & (grouped["nunique"] == 1)).sum()
        ),
        "duplicate_groups_different_clicks": int(
            ((grouped["size"] > 1) & (grouped["nunique"] > 1)).sum()
        ),
        "duplicate_group_size_distribution": {
            str(k): int(v)
            for k, v in grouped["size"].value_counts().sort_index().items()
            if k > 1
        },
        "missing_material_references": int(missing_materials),
        "missing_enrollment_references": int(missing_enrollments),
        "window": {
            "definition": "0 <= relative_day < 28",
            "rows": int(len(window)),
            "total_clicks": int(window["sum_click"].sum()),
            "distinct_enrollments": int(
                window[ENROLLMENT_KEY].drop_duplicates().shape[0]
            ),
            "distinct_sites": int(window["id_site"].nunique()),
            "distinct_dates": int(window["date"].nunique()),
            "distinct_activity_types": int(
                window_with_type["activity_type"].nunique()
            ),
            "rows_without_activity_type": int(
                window_with_type["activity_type"].isna().sum()
            ),
            "weekly_click_totals": weekly,
        },
    }

    return result


# ---------------------------------------------------------------------------
# 3. Outcomes and day-28 cohort
# ---------------------------------------------------------------------------


def analyse_outcomes(student_info: pd.DataFrame) -> dict:
    outcome_counts = counts(student_info["final_result"])
    total = len(student_info)
    at_risk = int(student_info["final_result"].isin(["Fail", "Withdrawn"]).sum())

    return {
        "total_enrollment_records": total,
        "total_unique_students": int(student_info["id_student"].nunique()),
        "total_modules": int(student_info["code_module"].nunique()),
        "total_module_presentations": int(
            student_info[["code_module", "code_presentation"]]
            .drop_duplicates()
            .shape[0]
        ),
        "outcome_counts": outcome_counts,
        "outcome_percentages": {
            outcome: round(count / total * 100, 2)
            for outcome, count in outcome_counts.items()
        },
        "binary_target_definition": {
            "at_risk": ["Fail", "Withdrawn"],
            "not_at_risk": ["Pass", "Distinction"],
        },
        "at_risk_enrollments": at_risk,
        "not_at_risk_enrollments": total - at_risk,
        "overall_at_risk_percentage": round(at_risk / total * 100, 2),
        "students_with_multiple_enrollments": int(
            (student_info.groupby("id_student").size() > 1).sum()
        ),
    }


def analyse_day28_cohort(
    student_info: pd.DataFrame, registration: pd.DataFrame
) -> dict:
    merged = registration.merge(
        student_info[ENROLLMENT_KEY + ["final_result"]],
        on=ENROLLMENT_KEY,
        how="left",
        validate="one_to_one",
    )
    merged["at_risk"] = merged["final_result"].isin(["Fail", "Withdrawn"])

    early_withdrawal = merged["date_unregistration"] < 28

    # Plan-aligned cohort: exclude only withdrawals known to happen before day 28.
    cohort_a = merged[~early_withdrawal].copy()
    # Stricter sensitivity: also require a registration date before day 28.
    cohort_b = cohort_a[cohort_a["date_registration"] < 28].copy()

    def outcome_summary(frame: pd.DataFrame) -> dict:
        total = len(frame)
        at_risk = int(frame["at_risk"].sum())
        return {
            "enrollments": total,
            "outcome_counts": counts(frame["final_result"]),
            "at_risk_enrollments": at_risk,
            "not_at_risk_enrollments": total - at_risk,
            "at_risk_percentage": round(at_risk / total * 100, 2) if total else None,
        }

    return {
        "cutoff_convention": {
            "day_0": "first course day",
            "week_1": "days 0-6",
            "week_2": "days 7-13",
            "week_3": "days 14-20",
            "week_4": "days 21-27",
            "prediction_checkpoint": "start of day 28",
            "observation_window": "0 <= relative_day < 28",
            "early_withdrawal_rule": "date_unregistration < 28 is excluded",
            "day_28_rule": "date_unregistration == 28 is reported separately and kept in the plan-aligned cohort",
        },
        "ambiguous_record_counts": {
            "missing_registration_dates": int(
                merged["date_registration"].isna().sum()
            ),
            "registered_on_day_28": int((merged["date_registration"] == 28).sum()),
            "registered_after_day_28": int((merged["date_registration"] > 28).sum()),
            "withdrawn_before_day_28": int(early_withdrawal.sum()),
            "withdrawn_on_day_28": int((merged["date_unregistration"] == 28).sum()),
            "withdrawn_missing_unregistration": int(
                (
                    (merged["final_result"] == "Withdrawn")
                    & merged["date_unregistration"].isna()
                ).sum()
            ),
            "not_withdrawn_with_unregistration": int(
                (
                    (merged["final_result"] != "Withdrawn")
                    & merged["date_unregistration"].notna()
                ).sum()
            ),
            "unregistration_before_registration": int(
                (
                    merged["date_unregistration"].notna()
                    & merged["date_registration"].notna()
                    & (merged["date_unregistration"] < merged["date_registration"])
                ).sum()
            ),
        },
        "outcomes_of_early_withdrawals": counts(
            merged.loc[early_withdrawal, "final_result"]
        ),
        "outcomes_of_missing_registration_dates": counts(
            merged.loc[merged["date_registration"].isna(), "final_result"]
        ),
        "missing_registration_cohort_composition": {
            "in_cohort_a": int(cohort_a["date_registration"].isna().sum()),
            "in_cohort_a_outcomes": counts(
                cohort_a.loc[cohort_a["date_registration"].isna(), "final_result"]
            ),
            "already_excluded_by_early_withdrawal": int(
                (
                    merged["date_registration"].isna()
                    & early_withdrawal
                ).sum()
            ),
        },
        "proposed_primary_cohort": {
            "name": "Cohort A - plan-aligned (exclude date_unregistration < 28)",
            **outcome_summary(cohort_a),
        },
        "stricter_sensitivity_cohort": {
            "name": "Cohort B - Cohort A and date_registration < 28",
            **outcome_summary(cohort_b),
        },
        "cohort_b_exclusions_by_reason": {
            "registered_on_day_28": int(
                (cohort_a["date_registration"] == 28).sum()
            ),
            "registered_after_day_28": int(
                (cohort_a["date_registration"] > 28).sum()
            ),
            "missing_registration_date": int(
                cohort_a["date_registration"].isna().sum()
            ),
        },
        "excluded_early_withdrawals": len(merged) - len(cohort_a),
        "raw_data_modified": False,
        "is_in_analytic_sample_updated": False,
    }


# ---------------------------------------------------------------------------
# 4. Feature availability checks
# ---------------------------------------------------------------------------


def analyse_feature_availability(
    student_info: pd.DataFrame,
    registration: pd.DataFrame,
    assessments: pd.DataFrame,
    student_assessment: pd.DataFrame,
    vle: pd.DataFrame,
    student_vle: pd.DataFrame,
) -> dict:
    cohort = registration.merge(
        student_info[ENROLLMENT_KEY + ["final_result"]],
        on=ENROLLMENT_KEY,
        how="left",
        validate="one_to_one",
    )
    cohort = cohort[~(cohort["date_unregistration"] < 28)]
    cohort_keys = set(
        cohort[ENROLLMENT_KEY].itertuples(index=False, name=None)
    )

    window = student_vle[
        (student_vle["date"] >= 0) & (student_vle["date"] < 28)
    ].copy()
    window["enrollment_key"] = list(
        window[ENROLLMENT_KEY].itertuples(index=False, name=None)
    )
    active_keys = set(window["enrollment_key"])
    cohort_active_keys = cohort_keys & active_keys

    window_with_type = window.merge(
        vle[["id_site", "activity_type"]], on="id_site", how="left"
    )

    weekly_clicks = {}
    for label, low, high in [
        ("week_1", 0, 6),
        ("week_2", 7, 13),
        ("week_3", 14, 20),
        ("week_4", 21, 27),
    ]:
        weekly_clicks[label] = int(
            window.loc[
                (window["date"] >= low) & (window["date"] <= high), "sum_click"
            ].sum()
        )

    assessment_map = assessments[
        ["id_assessment", "code_module", "code_presentation", "assessment_type", "date"]
    ]
    submissions = student_assessment.merge(
        assessment_map, on="id_assessment", how="left", validate="many_to_one"
    )
    early_non_banked = submissions[
        (submissions["is_banked"] == 0)
        & (submissions["date_submitted"] >= 0)
        & (submissions["date_submitted"] < 28)
    ]
    early_banked = submissions[
        (submissions["is_banked"] == 1)
        & (submissions["date_submitted"] >= 0)
        & (submissions["date_submitted"] < 28)
    ]

    return {
        "window": "0 <= relative_day < 28",
        "total_clicks": {
            "source_file": "studentVle.csv",
            "source_columns": ["code_module", "code_presentation", "id_student", "date", "sum_click"],
            "available_before_day_28": True,
            "verification": {
                "rows_in_window": int(len(window)),
                "total_clicks": int(window["sum_click"].sum()),
                "distinct_enrollments_with_activity": int(len(active_keys)),
                "cohort_enrollments_with_activity": int(len(cohort_active_keys)),
            },
        },
        "active_days": {
            "source_file": "studentVle.csv",
            "source_columns": ["code_module", "code_presentation", "id_student", "date"],
            "available_before_day_28": True,
            "verification": {
                "distinct_dates_in_window": int(window["date"].nunique()),
                "possible_days": 28,
                "days_present": sorted(int(d) for d in window["date"].unique()),
            },
        },
        "n_sites": {
            "source_file": "studentVle.csv",
            "source_columns": ["id_site"],
            "requires_join": "studentVle.id_site -> vle.id_site",
            "available_before_day_28": True,
            "verification": {"distinct_sites_in_window": int(window["id_site"].nunique())},
        },
        "n_activity_types": {
            "source_file": "studentVle.csv + vle.csv",
            "source_columns": ["id_site", "activity_type"],
            "requires_join": "studentVle.id_site = vle.id_site",
            "available_before_day_28": True,
            "verification": {
                "distinct_activity_types_in_window": int(
                    window_with_type["activity_type"].nunique()
                ),
                "activity_types_in_window": sorted(
                    window_with_type["activity_type"].dropna().astype(str).unique().tolist()
                ),
                "rows_without_activity_type": int(
                    window_with_type["activity_type"].isna().sum()
                ),
            },
        },
        "trend": {
            "definition": "(clicks_week_3 + clicks_week_4) - (clicks_week_1 + clicks_week_2)",
            "available_before_day_28": True,
            "weekly_click_totals": weekly_clicks,
            "trend_value_for_all_enrollments": (
                (weekly_clicks["week_3"] + weekly_clicks["week_4"])
                - (weekly_clicks["week_1"] + weekly_clicks["week_2"])
            ),
        },
        "no_vle_activity": {
            "definition": "1 if total_clicks == 0 else 0",
            "available_before_day_28": True,
            "verification": {
                "cohort_enrollments": int(len(cohort_keys)),
                "cohort_enrollments_with_activity": int(len(cohort_active_keys)),
                "cohort_enrollments_without_activity": int(
                    len(cohort_keys) - len(cohort_active_keys)
                ),
            },
        },
        "n_early_submissions": {
            "source_file": "studentAssessment.csv + assessments.csv",
            "source_columns": [
                "id_student",
                "id_assessment",
                "date_submitted",
                "is_banked",
                "score",
            ],
            "requires_join": "studentAssessment.id_assessment = assessments.id_assessment; then student + module/presentation -> enrollment",
            "available_before_day_28": True,
            "verification": {
                "early_non_banked_submissions": int(len(early_non_banked)),
                "distinct_students": int(early_non_banked["id_student"].nunique()),
                "distinct_student_assessment_pairs": int(
                    early_non_banked[["id_student", "id_assessment"]]
                    .drop_duplicates()
                    .shape[0]
                ),
                "with_score": int(early_non_banked["score"].notna().sum()),
                "without_score": int(early_non_banked["score"].isna().sum()),
                "banked_submissions_in_window": int(len(early_banked)),
            },
        },
        "early_mean_score": {
            "source_file": "studentAssessment.csv + assessments.csv",
            "available_before_day_28": "conditional - OULAD lacks score-release timestamps",
            "recommended_use": "exploratory only; excluded from the primary baseline model",
            "verification": {
                "early_non_banked_submissions_with_score": int(
                    early_non_banked["score"].notna().sum()
                ),
                "early_non_banked_submissions_without_score": int(
                    early_non_banked["score"].isna().sum()
                ),
            },
        },
        "banked_assessments": {
            "count": int((student_assessment["is_banked"] == 1).sum()),
            "date_submitted_values": sorted(
                int(v)
                for v in student_assessment.loc[
                    student_assessment["is_banked"] == 1, "date_submitted"
                ].unique()
            ),
            "treatment": (
                "Exclude is_banked == 1 from n_early_submissions and "
                "early_mean_score. Banked results are carried over from an "
                "earlier presentation and are not new student activity."
            ),
            "note": (
                "All banked rows have date_submitted = -1, so the strict "
                "0 <= day < 28 window already excludes them. The explicit "
                "is_banked filter is still recommended for safety."
            ),
        },
    }


# ---------------------------------------------------------------------------
# 5. Data-quality summary
# ---------------------------------------------------------------------------


def build_data_quality_issues(
    relationships: dict, outcomes: dict
) -> list[dict]:
    interactions = relationships["vle_interactions"]
    submissions = relationships["submissions"]
    registration = relationships["registration"]
    assessments = relationships["assessments"]
    vle_materials = relationships["vle_materials"]

    return [
        {
            "issue": "studentVle rows are not unique at the Django VLEInteraction grain",
            "count": interactions["duplicate_rows_at_grain"],
            "detail": (
                f"{interactions['distinct_grain_keys']:,} distinct grain keys for "
                f"{interactions['interaction_rows']:,} rows; "
                f"{interactions['exact_duplicate_rows']:,} exact duplicate rows."
            ),
            "severity": "high",
            "recommended_action": (
                "Review the VLEInteraction unique constraint before import. "
                "Either relax the constraint/add a source-row identifier, or "
                "explicitly aggregate sum_click by grain in a documented import step. "
                "Do not silently deduplicate raw data."
            ),
        },
        {
            "issue": "Banked assessment results are not new activity",
            "count": submissions["banked_submission_count"],
            "detail": (
                "All banked rows have date_submitted = -1 and represent results "
                "carried over from an earlier presentation."
            ),
            "severity": "medium",
            "recommended_action": (
                "Exclude is_banked = 1 from n_early_submissions and early_mean_score."
            ),
        },
        {
            "issue": "Withdrawn students with missing unregistration dates",
            "count": registration["withdrawn_missing_unregistration"],
            "detail": "final_result = Withdrawn but date_unregistration is missing.",
            "severity": "medium",
            "recommended_action": (
                "Flag for review; their withdrawal date cannot be compared with day 28."
            ),
        },
        {
            "issue": "Non-withdrawn students with an unregistration date",
            "count": registration["not_withdrawn_with_unregistration"],
            "detail": (
                "final_result is Pass/Fail/Distinction but date_unregistration is present. "
                f"Outcome counts: {registration['not_withdrawn_with_unregistration_outcomes']}."
            ),
            "severity": "medium",
            "recommended_action": "Flag as inconsistent registration records; do not silently change.",
        },
        {
            "issue": "Missing registration dates",
            "count": registration["missing_registration_dates"],
            "detail": "date_registration is missing for these enrollments.",
            "severity": "low",
            "recommended_action": (
                "Keep the records; report them separately. The stricter Cohort B "
                "excludes them because a full day-28 observation cannot be confirmed."
            ),
        },
        {
            "issue": "Submissions with missing scores",
            "count": submissions["missing_scores"],
            "detail": "Score is null; the submission still exists.",
            "severity": "low",
            "recommended_action": (
                "Count early submissions without requiring a non-null score. "
                "Do not use early_mean_score when score-release timing is uncertain."
            ),
        },
        {
            "issue": "Assessments with missing due dates",
            "count": assessments["missing_due_dates"],
            "detail": "date is null for these assessment definitions.",
            "severity": "low",
            "recommended_action": "Keep as nullable; do not infer due dates.",
        },
        {
            "issue": "VLE materials with missing week_from/week_to",
            "count": vle_materials["missing_week_from"],
            "detail": "Week range is optional in the source data.",
            "severity": "low",
            "recommended_action": "Keep nullable; not required for the baseline features.",
        },
        {
            "issue": "Negative relative dates exist",
            "count": {
                "studentVle_rows": interactions["negative_date_rows"],
                "studentAssessment_rows": submissions["negative_submission_dates"],
                "registration_rows": registration["negative_registration_dates"],
                "unregistration_rows": registration["negative_unregistration_dates"],
            },
            "detail": "OULAD uses negative days for pre-course activity/registration.",
            "severity": "low",
            "recommended_action": (
                "Keep signed integer fields. Feature calculations use 0 <= day < 28."
            ),
        },
        {
            "issue": "Actual outcome counts differ slightly from the planning document",
            "count": outcomes["outcome_counts"],
            "detail": (
                "The planning document quoted Pass=12,361, Distinction=3,024, "
                "Fail=7,044, Withdrawn=10,164. The verified CSV has "
                f"Fail={outcomes['outcome_counts'].get('Fail')} and "
                f"Withdrawn={outcomes['outcome_counts'].get('Withdrawn')}."
            ),
            "severity": "low",
            "recommended_action": "Use the verified counts from this phase in all reports.",
        },
        {
            "issue": "Assessment weights do not always sum to 100 per presentation",
            "count": {
                "min": assessments["presentation_weight_sum_min"],
                "max": assessments["presentation_weight_sum_max"],
            },
            "detail": "The source data is preserved as provided.",
            "severity": "low",
            "recommended_action": "Do not rescale weights; document the source values.",
        },
    ]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    missing_files = [
        name for name in EXPECTED_FILE_ORDER if not (RAW_DIR / name).is_file()
    ]
    if missing_files:
        raise SystemExit(
            "Missing expected OULAD files in "
            f"{RAW_DIR}: {', '.join(missing_files)}. "
            "Download the official dataset before running this script."
        )

    print("Profiling OULAD files (read-only)...")
    profiles = {}
    for name in EXPECTED_FILE_ORDER:
        print(f"  - {name}")
        profiles[name] = profile_file(name, RAW_DIR / name)

    print("Loading compact tables for relationship checks...")
    courses = read_csv("courses.csv")
    student_info = read_csv("studentInfo.csv")
    registration = read_csv("studentRegistration.csv")
    assessments = read_csv("assessments.csv")
    student_assessment = read_csv("studentAssessment.csv")
    vle = read_csv("vle.csv")
    student_vle = read_csv("studentVle.csv")

    print("Counting duplicates...")
    for name, frame in [
        ("courses.csv", courses),
        ("studentInfo.csv", student_info),
        ("studentRegistration.csv", registration),
        ("assessments.csv", assessments),
        ("studentAssessment.csv", student_assessment),
        ("vle.csv", vle),
        ("studentVle.csv", student_vle),
    ]:
        profiles[name]["duplicates"] = duplicate_summary(name, frame)

    print("Checking relationships...")
    relationships = analyse_relationships(
        courses,
        student_info,
        registration,
        assessments,
        student_assessment,
        vle,
        student_vle,
    )

    print("Analysing outcomes and day-28 cohort...")
    outcomes = analyse_outcomes(student_info)
    day28 = analyse_day28_cohort(student_info, registration)

    print("Verifying feature availability...")
    features = analyse_feature_availability(
        student_info,
        registration,
        assessments,
        student_assessment,
        vle,
        student_vle,
    )

    data_quality_issues = build_data_quality_issues(relationships, outcomes)

    profile = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "script": "scripts/explore_oulad.py",
        "dataset": {
            **DATASET_INFO,
            "raw_directory": str(RAW_DIR.relative_to(PROJECT_ROOT)),
            "expected_files": EXPECTED_FILE_ORDER,
            "all_expected_files_present": True,
        },
        "files": profiles,
        "relationships": relationships,
        "outcomes": outcomes,
        "day_28_cohort": day28,
        "features": features,
        "data_quality_issues": data_quality_issues,
    }

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    with PROFILE_PATH.open("w", encoding="utf-8") as handle:
        json.dump(profile, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    # Concise console summary (never prints the raw dataset).
    print("\n=== OULAD exploration summary ===")
    print(f"Profile written to: {PROFILE_PATH}")
    print(f"Enrollments: {outcomes['total_enrollment_records']:,}")
    print(f"Unique students: {outcomes['total_unique_students']:,}")
    print(f"Modules: {outcomes['total_modules']}")
    print(f"Module presentations: {outcomes['total_module_presentations']}")
    print(f"Outcomes: {outcomes['outcome_counts']}")
    print(
        "At-risk (Fail+Withdrawn): "
        f"{outcomes['at_risk_enrollments']:,} "
        f"({outcomes['overall_at_risk_percentage']:.2f}%)"
    )
    print(
        "Proposed day-28 cohort A: "
        f"{day28['proposed_primary_cohort']['enrollments']:,} enrollments, "
        f"{day28['proposed_primary_cohort']['at_risk_percentage']:.2f}% at-risk"
    )
    print(
        "Stricter cohort B: "
        f"{day28['stricter_sensitivity_cohort']['enrollments']:,} enrollments, "
        f"{day28['stricter_sensitivity_cohort']['at_risk_percentage']:.2f}% at-risk"
    )
    print(
        "studentVle duplicate rows at model grain: "
        f"{relationships['vle_interactions']['duplicate_rows_at_grain']:,}"
    )
    print("Done.")


if __name__ == "__main__":
    main()
