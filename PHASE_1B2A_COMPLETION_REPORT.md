# Phase 1B.2a — OULAD Core Data Import

**Date:** 2026-12-12  
**Status:** ✅ COMPLETE (core six-file import implemented, executed, and verified; awaiting review)  
**Scope:** Validate and import `courses.csv`, `studentInfo.csv`, `studentRegistration.csv`, `assessments.csv`, `studentAssessment.csv`, and `vle.csv` into the existing Django/PostgreSQL schema.

---

## Executive summary

Phase 1B.2a implemented a reusable Django management command that validates the
six approved OULAD files and imports them into the development database. The
import stopped short of `studentVle.csv`, analytic-cohort filtering, feature
engineering, and modelling, as required.

Key results:

- Pre-import validation checks file presence, required columns, SHA-256
  checksums, expected row counts, target database identity, source grains,
  numeric/categorical values, referential integrity, cross-course relationships,
  and date consistency.
- The dry run passed. The real import created exactly the expected records:
  **7 modules, 22 offerings, 28,785 students, 32,593 enrollments, 206
  assessments, 173,912 submissions, 6,364 VLE materials, and 0 VLE
  interactions.**
- All 37 existing and new tests pass against the isolated PostgreSQL test
  database; the 23 new import tests cover success, validation failures,
  idempotency, rollback, and preservation of unrelated records. The full suite
  now contains **37 passing tests**.
- A second identical import detected the complete state and wrote **zero**
  rows, proving idempotency.
- Raw CSV files still match their exploration-profile checksums.
- The development database row counts and data-quality values match the verified
  Phase 1B.1 profile.

## Files changed / created

| File | Change |
|---|---|
| `academics/services/__init__.py` | New package marker. |
| `academics/services/oulad_import.py` | New reusable validation and import service. |
| `academics/management/__init__.py` | New package marker. |
| `academics/management/commands/__init__.py` | New package marker. |
| `academics/management/commands/import_oulad.py` | New `import_oulad` management command. |
| `academics/test_oulad_import.py` | New PostgreSQL tests for the import. |
| `docs/oulad_import.md` | New import guide and verified results. |
| `PHASE_1B2A_COMPLETION_REPORT.md` | This report. |
| `PROJECT_PLAN.md` | Updated verified outcome counts, cohort/day-28 decisions, and import status. |
| `IMPLEMENTATION_CHECKLIST.md` | Updated Phase 1b progress for the core six-file import. |
| `docs/database_schema.md` | Added a Phase 1B.2a import-status note. |

## Scope compliance

**Imported:** the six approved CSVs only.

**Not imported:** `studentVle.csv`; no `VLEInteraction` records were created.

**Not implemented:** analytic-cohort filtering, `is_in_analytic_sample` marking,
feature computation, models, dashboards, APIs, or synthetic application data.

**Preserved:** raw CSVs were opened read-only and their checksums are unchanged.
No existing user accounts or unrelated academic records were modified or
deleted.

## Implementation summary

The command supports:

```bash
python manage.py import_oulad --data-dir datasets/raw/oulad --dry-run
python manage.py import_oulad --data-dir datasets/raw/oulad
```

Optional `--profile` selects an alternate exploration profile.

The service validates all six files completely before any write, then performs
the import inside one `transaction.atomic()` block. It uses batched
`bulk_create` calls and preloaded ID maps rather than per-row queries. Pandas
missing markers (`?`) become Python `None` before insertion.

No new third-party dependencies were introduced in this phase; the importer
reuses the Django and pandas/numpy pins already present from Phase 1B.1.

Idempotency behaviour:

- Empty database for the validated source keys → import.
- Complete exact match → report “already complete” and write nothing.
- Partial/conflicting state → stop without writing and list missing/unexpected
  records.

## Pre-import validation results

| Check | Result |
|---|---|
| Six required files present | Pass |
| Required columns present | Pass |
| SHA-256 checksums vs `oulad_profile.json` | Pass |
| Row counts vs profile: 22 / 32,593 / 32,593 / 206 / 173,912 / 6,364 | Pass |
| Target database `student_prediction_db` (PostgreSQL, `localhost:5432`) | Pass |
| Duplicate source grains | None |
| Assessment, enrollment, offering, and material references resolve | Pass |
| Cross-course submission references | None |
| Numeric ranges (weights/scores 0–100; integer days) | Pass |
| Categorical values (`final_result`, `assessment_type`, `is_banked`) | Pass |
| `date_unregistration >= date_registration` where both exist | Pass |
| VLE `week_to >= week_from` where both exist | Pass |

The command refuses test database names and aborts before writing on any
validation failure.

## Dry-run results

Command:

```bash
.venv/bin/python manage.py import_oulad --data-dir datasets/raw/oulad --dry-run
```

- Database state: `empty`
- Existing related records: 0 for every model
- Validation: passed
- Elapsed: **12.22 s**
- Rows written: **0**

## Actual import results

Command:

```bash
.venv/bin/python manage.py import_oulad --data-dir datasets/raw/oulad
```

- Database state: `empty`
- Import completed successfully
- Command-reported elapsed: **28.66 s**
- `/usr/bin/time` wall clock: **30.30 s**
- Maximum resident set size: ~396 MB

### Expected vs actual counts

| Model | Expected | Actual | Match |
|---|---:|---:|---|
| `Module` | 7 | 7 | ✅ |
| `CourseOffering` | 22 | 22 | ✅ |
| `Student` (`data_source=OULAD`) | 28,785 | 28,785 | ✅ |
| `Enrollment` | 32,593 | 32,593 | ✅ |
| `Assessment` | 206 | 206 | ✅ |
| `Submission` | 173,912 | 173,912 | ✅ |
| `VLEMaterial` | 6,364 | 6,364 | ✅ |
| `VLEInteraction` | 0 | 0 | ✅ |

## Post-import verification

### Outcome distribution

| `final_result` | Count |
|---|---:|
| Pass | 12,361 |
| Distinction | 3,024 |
| Fail | 7,052 |
| Withdrawn | 10,156 |
| **Total** | **32,593** |

At-risk (`Fail` + `Withdrawn`) = **17,208 (52.80%)**.

### Registration, assessment, and VLE quality checks

| Check | Result |
|---|---:|
| Missing `date_registration` | 45 |
| Missing `date_unregistration` | 22,521 |
| Negative registration days | 32,312 |
| Negative unregistration days | 2,678 |
| Withdrawn with missing unregistration | 93 |
| Non-withdrawn with unregistration | 9 |
| Missing assessment due dates | 11 |
| Assessment types: TMA / CMA / Exam | 106 / 76 / 24 |
| Missing submission scores | 173 |
| Banked submissions | 1,909 |
| Banked submissions not on day −1 | 0 |
| Negative submission days | 2,057 |
| VLE materials missing `week_from` / `week_to` | 5,243 / 5,243 |
| `is_in_analytic_sample = True` | 0 |
| Modules with a name | 0 |
| Offerings with a start date | 0 |
| Students with a non-empty name | 0 |

### Integrity checks

| Check | Result |
|---|---:|
| Duplicate OULAD student ids | 0 |
| Duplicate enrollments | 0 |
| Duplicate assessments | 0 |
| Duplicate submissions | 0 |
| Duplicate VLE materials | 0 |
| Submissions whose enrollment and assessment offerings differ | 0 |
| Orphan submissions / enrollments / assessments / materials | 0 |

### Raw file integrity

All six imported CSV files still match the SHA-256 checksums in
`datasets/processed/oulad_profile.json` after the import:

| File | SHA-256 (first 12 chars) |
|---|---|
| `courses.csv` | `4f16eee7454b` |
| `studentInfo.csv` | `815fbc3e2de2` |
| `studentRegistration.csv` | `bbc87a0de1fe` |
| `assessments.csv` | `9ce92381e4a0` |
| `studentAssessment.csv` | `b1839e17618a` |
| `vle.csv` | `d7a146497edd` |

## Repeated-import verification

A second identical import run reported:

- Database state: `complete`
- Existing related records matched the expected counts
- **No records were written**
- Elapsed: **14.26 s**

A post-run count check confirmed the same 7 / 22 / 28,785 / 32,593 / 206 /
173,912 / 6,364 / 0 totals. No duplicates were introduced.

## Automated PostgreSQL test results

Isolated test environment:

- PostgreSQL 16 cluster under `/tmp/opencode/student_prediction_test_pg`
- Port `55432`
- Dedicated test role and database from `scripts/setup_test_postgres.sh`
- Django settings: `student_prediction.test_settings`

Command:

```bash
DJANGO_SETTINGS_MODULE=student_prediction.test_settings \
    .venv/bin/python manage.py test -v 1
```

Result:

```text
Ran 37 tests in 6.230s

OK
```

- Existing model tests: 14 passing.
- New Phase 1B.2a import tests: 23 passing.
- New tests cover: successful mapping, nullable and negative values, banked
  assessments, missing files/columns, checksum mismatch, row-count mismatch,
  invalid categories/numbers/scores, duplicate keys, missing relationships,
  cross-course submissions, invalid date/week ranges, dry-run, repeated import,
  partial-import conflict, test-database rejection, unrelated-record
  preservation, and transaction rollback.

## Validation findings and resolved ambiguities

- Missing and negative dates are valid source values and were preserved.
- 93 withdrawn records have unknown withdrawal dates; 9 non-withdrawn records
  have unregistration dates. Both were imported unchanged, as schema-compatible
  source records; no correction was applied.
- Banked submissions (1,909) were imported. They will be excluded from future
  activity features, not from the core import.
- Assessment weights were preserved; no normalisation/rescaling was applied.
- `imd_band` and other demographics were not imported; they are not needed for
  the current schema or baseline model.
- `is_in_analytic_sample` remains `False`; cohort filtering is intentionally
  deferred.

## Unresolved issues / deferred work

1. **`studentVle.csv` remains unimported.** The raw file has 10,655,280 rows and
   2,195,960 duplicate rows at the current `VLEInteraction` grain. The approved
   later strategy is to aggregate interactions by enrollment/resource/day and
   sum clicks. This requires a separate implementation and verification phase.
2. **Analytic cohort not marked.** Cohort A (27,553 records; 44.16% at-risk) and
   Cohort B (27,528 records; 44.14% at-risk) are documented starting points;
   applying the final exclusion set and setting `is_in_analytic_sample` is future
   work.
3. **Automatic re-imports are intentionally strict.** A partial or conflicting
   OULAD state causes the command to stop rather than attempt a merge. Resolving
   such a state requires explicit operator action.
4. **The exploration profile is a prerequisite.** If
   `datasets/processed/oulad_profile.json` is regenerated from changed raw files,
   the import correctly treats the new checksums as authoritative.

## Next review gate

Phase 1B.2a stops here. No `studentVle` import, cohort filtering, feature
computation, model training, dashboard/API work, or later-phase changes were
started.
