# Phase 1B.1 — OULAD Data Exploration and Verification

**Date**: 2026-12-11  
**Status**: ✅ COMPLETE (verification and exploration only; awaiting review)  
**Scope**: Isolated PostgreSQL test verification, Pandas/NumPy setup, OULAD acquisition verification, read-only data exploration, day-28 cohort analysis, feature availability checks, and schema-compatibility review

---

## Executive Summary

Phase 1B.1 verified the data foundation for the day-28 prediction project without importing OULAD into PostgreSQL, changing the database schema, or building any feature/model pipeline.

Key results:

- All **14 existing Django tests pass** against an isolated PostgreSQL 16 test cluster.
- Pandas **3.1.2** and NumPy **2.5.5** are installed in the project virtualenv; `pip check` reports no broken requirements.
- All seven OULAD CSV files were verified **byte-for-byte** against the official UCI archive. Every SHA-256 hash matches. The raw files were not modified.
- A reproducible read-only exploration script profiles the files and writes `datasets/processed/oulad_profile.json`.
- The verified dataset contains **32,593 enrollment records** for **28,785 unique students**, across **7 modules** and **22 module presentations**.
- Actual outcomes: Pass 12,361; Distinction 3,024; Fail 7,052; Withdrawn 10,156. Binary at-risk rate is **52.80%** overall.
- The plan-aligned day-28 cohort (exclude `date_unregistration < 28`) contains **27,553 enrollments** with **44.16%** at-risk. A stricter cohort that also requires registration before day 28 contains 27,528 enrollments at 44.14% at-risk.
- **Critical schema finding:** `studentVle.csv` is not unique at the grain enforced by `VLEInteraction`. There are 2,195,960 duplicate rows at the (`module`, `presentation`, `student`, `site`, `day`) grain, including 787,170 exact duplicate rows. This must be resolved before a full OULAD import.
- Banked assessments are not new activity and must be excluded from early-submission features. All 1,909 banked rows have `date_submitted = -1`.
- `early_mean_score` cannot be proven available by day 28 because OULAD has no score-release timestamp; it is excluded from the primary baseline.
- No OULAD records were imported. All academic tables in the application database remain at **0 rows**.

The detailed analysis is in `docs/oulad_data_exploration.md`.

---

## 1. Scope and Constraints Respected

Completed:

- Read the project plan, implementation checklist, database schema documentation, and prior-phase report before implementation.
- Configured and verified a dedicated local PostgreSQL test role/database/settings.
- Installed only Pandas and NumPy (and their required dependencies), updated `requirements.txt`, and ran `pip check`.
- Verified the seven OULAD source files against the official archive without changing them.
- Added a read-only exploratory script and generated a machine-readable profile.
- Analysed outcomes, duplicate keys, foreign keys, categorical values, missing values, negative dates, assessment scores, banked assessments, and Django model compatibility.
- Documented cohort exclusions, feature availability, and bulk-import integrity risks.

Explicitly **not** done:

- No OULAD import into PostgreSQL.
- No synthetic data generation.
- No full feature-computation pipeline.
- No model training or evaluation.
- No dashboard, API, or later-phase work.
- No Django model or schema changes.
- No update to `is_in_analytic_sample`.
- No modification of raw OULAD CSVs.

---

## 2. Deliverables

| Path | Status | Purpose |
|---|---|---|
| `scripts/explore_oulad.py` | New | Read-only, chunked OULAD profiler and verifier |
| `datasets/processed/oulad_profile.json` | Generated (Git-ignored) | Machine-readable exploration profile |
| `docs/oulad_data_exploration.md` | New | Detailed findings, data dictionary, cohort and feature analysis |
| `docs/database_schema.md` | Modified | Added the VLE interaction grain warning and import options |
| `PHASE_1B1_COMPLETION_REPORT.md` | New | This report |
| `scripts/setup_test_postgres.sh` | New | Reproducible isolated test-cluster setup |
| `student_prediction/test_settings.py` | New | Dedicated PostgreSQL test settings |
| `requirements.txt` | Modified | Added pinned Pandas, NumPy, and required dependencies |
| `.env.example` | Modified | Added `TEST_DB_*` placeholders |
| `.gitignore` | Modified | Explicitly excludes `datasets/raw/oulad/` |
| `IMPLEMENTATION_CHECKLIST.md` | Modified | Marked verified 1b source/mapping subtasks |

`datasets/raw/oulad/` remains untracked and ignored. `datasets/processed/oulad_profile.json` is also ignored by the existing `datasets/processed/*` rule.

---

## 3. Task 1 — PostgreSQL Test Verification

### 3.1 Isolated test environment

System PostgreSQL administration requires interactive sudo in this environment, so an isolated unprivileged PostgreSQL 16 cluster was created:

| Setting | Value |
|---|---|
| Cluster data directory | `/tmp/opencode/student_prediction_test_pg` |
| Socket directory | `/tmp/opencode/student_prediction_test_sock` |
| Host / port | `127.0.0.1:55432` |
| PostgreSQL version | `PostgreSQL 16.15` |
| Dedicated test role | `student_prediction_test_user` |
| Test role attributes | `LOGIN`, `CREATEDB`; **not** superuser, **not** create-role |
| Test database | `student_prediction_test_db` (owner: test role) |
| Django test database | `test_student_prediction_test_db` |
| Test settings module | `student_prediction.test_settings` |

The application database role remains restricted:

| Role | Superuser | Create DB | Create role |
|---|---|---|---|
| `student_prediction_user` | No | No | No |
| `student_prediction_test_user` | No | Yes | No |

Test credentials are generated randomly and stored only in the Git-ignored `.env`. `.env.example` contains placeholders only. The setup script loads `.env` safely through `python-dotenv` and `shlex.quote` rather than shell-sourcing it.

### 3.2 Test result

Command:

```bash
DJANGO_SETTINGS_MODULE=student_prediction.test_settings \
  .venv/bin/python manage.py test -v 2
```

Result:

```text
Ran 14 tests in ~2.0s

OK
Destroying test database for alias 'default' ('test_student_prediction_test_db')...
 OK
System check identified no issues (0 silenced).
```

The test database was created and destroyed cleanly. The development/application database was not used by the test run.

Re-run `scripts/setup_test_postgres.sh` to recreate the isolated test cluster after a reboot or `/tmp` cleanup.

---

## 4. Task 2 — Pandas / NumPy Setup

Installed in the existing `.venv` (Python 3.14.4):

| Package | Version |
|---|---|
| `pandas` | 3.1.2 |
| `numpy` | 2.5.5 |
| `python-dateutil` | 4.0.0 |
| `tzdata` | 2026.6 |

`requirements.txt` now pins these versions. No additional ML, statistics, or visualization libraries were installed.

Verification:

```text
$ .venv/bin/python -m pip check
No broken requirements found.
```

---

## 5. Task 3 — OULAD Acquisition and Integrity

### 5.1 Expected files

All seven required CSV files, plus `OULAD.names`, are present in `datasets/raw/oulad/`:

- `courses.csv`
- `studentInfo.csv`
- `studentRegistration.csv`
- `assessments.csv`
- `studentAssessment.csv`
- `vle.csv`
- `studentVle.csv`

### 5.2 Official-source verification

The source files were already present. To confirm they were genuine, the official UCI archive was downloaded to a temporary directory on 2026-12-11:

```text
/tmp/opencode/oulad_verify/oulad.zip
Size:   ~45 MB
SHA-256: f2ed1902616c1fe8d2824d872c0b7d2d72be435bf0124d077044fe4be2c6d3e4
```

Every raw CSV was compared byte-for-byte with the archive using SHA-256.

| File | Rows | SHA-256 | Matches official archive |
|---|---:|---|---|
| `courses.csv` | 22 | `4f16eee7454b15e109b0a21a0e43be820e6846ed6f9301bb7feb5ab5ad737a75` | Yes |
| `studentInfo.csv` | 32,593 | `815fbc3e2de29f79900bc63f0345a35db62c9146afaa1d86e7107b8b3beffc60` | Yes |
| `studentRegistration.csv` | 32,593 | `bbc87a0de1fe2a9ec6decce1ca6c1a02cf17b54ad3bdcc673fc6413b41c61d47` | Yes |
| `assessments.csv` | 206 | `9ce92381e4a0ac457f8e251b2eb2c179ed51e023ab30d1d671a0268bd62316ba` | Yes |
| `studentAssessment.csv` | 173,912 | `b1839e17618a5de36b6d189a242d3123f7939a56c8c9ccef0c17b9199c614a6b` | Yes |
| `vle.csv` | 6,364 | `d7a146497edd0e47ef536144b58796c07b554002d3753e848b8e4cd8a56f4c38` | Yes |
| `studentVle.csv` | 10,655,280 | `52668253d876c5becbcb72185977152700cecab2942aca807fecc3dd54b937f0` | Yes |

The raw files were not replaced or modified.

### 5.3 Source and license

- Dataset: Open University Learning Analytics Dataset (OULAD)
- UCI Machine Learning Repository, dataset 349
- DOI: `https://doi.org/10.24432/C5KK69`
- License: Creative Commons Attribution 4.0 International (CC BY 4.0)
- Citation: Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). *Open University Learning Analytics dataset*. Scientific Data, 4, 170171. `https://doi.org/10.1038/sdata.2017.171`

---

## 6. Task 4 — Exploration Script

Created `scripts/explore_oulad.py`.

Design properties:

- Read-only with respect to `datasets/raw/oulad/`.
- Profiles every expected CSV in chunks (`chunksize=1,000,000`).
- Uses only compact key columns for duplicate and relationship checks.
- Never loads a wide copy of the full `studentVle.csv`.
- Writes strict JSON (no `NaN`/`Infinity` constants).
- Records file sizes, SHA-256 checksums, row counts, dtypes, missing values, samples, min/max, duplicates, relationships, outcomes, cohort statistics, feature verification, and data-quality issues.

Command and result:

```bash
$ .venv/bin/python scripts/explore_oulad.py
...
Profile written to: .../datasets/processed/oulad_profile.json
Enrollments: 32,593
Unique students: 28,785
Modules: 7
Module presentations: 22
Outcomes: {'Pass': 12361, 'Withdrawn': 10156, 'Fail': 7052, 'Distinction': 3024}
At-risk (Fail+Withdrawn): 17,208 (52.80%)
Proposed day-28 cohort A: 27,553 enrollments, 44.16% at-risk
Stricter cohort B: 27,528 enrollments, 44.14% at-risk
studentVle duplicate rows at model grain: 2,195,960
Done.
```

Runtime: approximately 16–18 seconds. The resulting JSON parses under strict JSON rules and is 39,655 bytes.

---

## 7. Key Data Findings

### 7.1 File profile

| File | Rows | Columns | Size | Missing cells | Exact duplicate rows |
|---|---:|---:|---:|---:|---:|
| `courses.csv` | 22 | 3 | 526 B | 0 | 0 |
| `studentInfo.csv` | 32,593 | 12 | 3.3 MB | 1,111 | 0 |
| `studentRegistration.csv` | 32,593 | 5 | 1.1 MB | 22,566 | 0 |
| `assessments.csv` | 206 | 6 | 8.0 KB | 11 | 0 |
| `studentAssessment.csv` | 173,912 | 5 | 5.4 MB | 173 | 0 |
| `vle.csv` | 6,364 | 6 | 264.3 KB | 10,486 | 0 |
| `studentVle.csv` | 10,655,280 | 6 | 432.8 MB | 0 | 787,170 |

### 7.2 Missing values

Only columns with at least one missing value:

| File | Column | Missing | % of rows |
|---|---|---:|---:|
| `studentInfo.csv` | `imd_band` | 1,111 | 3.41% |
| `studentRegistration.csv` | `date_registration` | 45 | 0.14% |
| `studentRegistration.csv` | `date_unregistration` | 22,521 | 69.10% |
| `assessments.csv` | `date` | 11 | 5.34% |
| `studentAssessment.csv` | `score` | 173 | 0.10% |
| `vle.csv` | `week_from` | 5,243 | 82.39% |
| `vle.csv` | `week_to` | 5,243 | 82.39% |

The high missingness of `date_unregistration` is expected: it is empty for students who completed the course. `imd_band` is a demographic field and is not used as a model feature.

### 7.3 Duplicate and relationship findings

All files except `studentVle.csv` are unique at the grain expected by their Django models.

`studentVle.csv`:

| Metric | Value |
|---|---:|
| Rows | 10,655,280 |
| Distinct model-grain keys | 8,459,320 |
| Rows duplicated at model grain | 2,195,960 |
| Grain keys occurring more than once | 1,614,505 |
| Exact duplicate rows | 787,170 |
| Duplicate groups with identical clicks | 435,431 |
| Duplicate groups with differing clicks | 1,179,074 |
| Largest duplicate group | 10 rows |

Relationship checks:

- All 32,593 `studentInfo` keys have a matching `studentRegistration` row.
- No `studentRegistration` row is missing from `studentInfo`.
- All 206 `id_assessment` values are unique and every `studentAssessment.id_assessment` resolves.
- Every submission maps to a `studentInfo` enrollment.
- All `studentVle.id_site` values resolve to `vle.csv`.
- All `studentVle` enrollment keys resolve to `studentInfo.csv`.
- Every module/presentation referenced by `studentInfo`, `studentRegistration`, `assessments`, `vle`, and `studentVle` resolves to `courses.csv` (22 pairs each, 0 unresolved).
- 29,228 distinct enrollment keys appear in `studentVle.csv`.

### 7.4 Outcome distribution

Binary target definition:

- **At-risk** = `Fail` or `Withdrawn`
- **Not at-risk** = `Pass` or `Distinction`

| Outcome | Count | Percentage |
|---|---:|---:|
| Pass | 12,361 | 37.93% |
| Distinction | 3,024 | 9.28% |
| Fail | 7,052 | 21.64% |
| Withdrawn | 10,156 | 31.16% |
| **Total enrollments** | **32,593** | **100.00%** |

*Percentages are rounded and may not sum exactly to 100.00%.*

| Metric | Value |
|---|---:|
| Total enrollment records | 32,593 |
| Total unique students | 28,785 |
| Students with multiple enrollments | 3,538 |
| Modules | 7 |
| Module presentations | 22 |
| At-risk enrollments | 17,208 |
| Not-at-risk enrollments | 15,385 |
| Overall at-risk percentage | 52.80% |

The actual counts differ slightly from `PROJECT_PLAN.md`, which quotes Fail 7,044 and Withdrawn 10,164. The verified CSV counts above must be used in all later work.

Unique students and enrollment records are not interchangeable. Any grouped train/test split must group by `id_student`.

### 7.5 Day-28 cohort

Cutoff convention used everywhere:

- Week 1: days 0–6
- Week 2: days 7–13
- Week 3: days 14–20
- Week 4: days 21–27
- Prediction checkpoint: start of day 28
- Observation window: `0 <= relative_day < 28`

Ambiguous records:

| Record type | Count |
|---|---:|
| Missing registration date | 45 |
| Registered exactly on day 28 | 2 |
| Registered after day 28 | 16 |
| Withdrawn before day 28 | 5,040 |
| Withdrawn exactly on day 28 | 15 |
| Withdrawn with missing unregistration date | 93 |
| Not withdrawn but has an unregistration date | 9 |
| Unregistration before registration | 0 |

The 5,040 early withdrawals consist of 5,032 `Withdrawn` and 8 `Fail`. The 9 non-withdrawn records with an unregistration date are all `Fail`. Of the 45 missing registration dates, 38 `Withdrawn` records are already excluded from Cohort A by `date_unregistration < 28`; the remaining 7 (5 `Fail`, 1 `Pass`, 1 `Withdrawn`) are in Cohort A. The 25-record difference between Cohorts A and B is 18 records registered on/after day 28 plus those 7 records with missing registration dates.

**Cohort A (plan-aligned): exclude `date_unregistration < 28`.**

| Metric | Value |
|---|---:|
| Enrollments | **27,553** |
| Pass | 12,361 |
| Distinction | 3,024 |
| Fail | 7,044 |
| Withdrawn | 5,124 |
| At-risk | **12,168** |
| At-risk percentage | **44.16%** |
| Excluded early withdrawals | 5,040 |

**Cohort B (stricter sensitivity): Cohort A plus `date_registration < 28`.**

| Metric | Value |
|---|---:|
| Enrollments | **27,528** |
| Pass | 12,355 |
| Distinction | 3,023 |
| Fail | 7,032 |
| Withdrawn | 5,118 |
| At-risk | **12,150** |
| At-risk percentage | **44.14%** |
| Difference from Cohort A | 25 enrollments |

No cohort decision was persisted. `is_in_analytic_sample` was not updated.

### 7.6 Feature availability

All seven proposed baseline features are derivable from the actual CSVs:

| Feature | Source | Verification summary |
|---|---|---|
| `total_clicks` | `studentVle` | 2,112,323 rows and 7,781,403 clicks in `0 <= day < 28` |
| `active_days` | `studentVle` | All 28 days (0–27) appear; count distinct days |
| `n_sites` | `studentVle` | 3,734 distinct sites in the window |
| `n_activity_types` | `studentVle` + `vle` | 18 of 20 defined types accessed; no missing activity types after join |
| `trend` | `studentVle` | `(W3 + W4) - (W1 + W2)`; weekly clicks: 2,013,077 / 1,797,648 / 2,307,080 / 1,663,598 |
| `no_vle_activity` | Derived from `total_clicks` | Cohort A: 1,249 without activity, 26,304 with activity |
| `n_early_submissions` | `studentAssessment` + `assessments` | 23,291 non-banked early submissions by 18,947 students; count does not require a score |

Details:

- 23,275 early non-banked submissions have a score; 16 do not. Missing scores do not remove a submission from the count.
- `early_mean_score` is **not** part of the primary baseline. OULAD provides no score-release timestamp, so day-28 availability cannot be proven. It remains exploratory only.
- 1,909 banked submissions exist for 523 students and 120 assessments. All have `date_submitted = -1`; one has a missing score. They must be excluded from early-submission features as a matter of definition, even though the strict window already excludes `-1`.

---

## 8. Django Model Compatibility

| Model / table | Finding | Compatibility |
|---|---|---|
| `Module` | 7 unique module codes | Compatible |
| `CourseOffering` | 22 unique module/presentation pairs; durations 234–269 days; no OULAD `start_date` | Compatible; `start_date` remains null |
| `Student` | 28,785 unique `id_student` values; `data_source = OULAD` possible | Compatible |
| `Enrollment` | 32,593 rows; unique enrollment grain; signed day fields; four valid `final_result` values | Compatible; cohort rules must handle ambiguous registration records |
| `Assessment` | 206 rows; globally unique `id_assessment`; valid types; weights 0–100; 11 missing due dates | Compatible |
| `Submission` | 173,912 rows; unique (`enrollment`, `assessment`); all references resolve; scores 0–100 or null | Compatible |
| `VLEMaterial` | 6,364 rows; globally unique `id_site`; 20 activity types; nullable week range | Compatible |
| `VLEInteraction` | 10,655,280 rows; all references resolve; signed days; `sum_click >= 1` | **Incompatible with the current unique constraint unless the grain strategy is resolved** |

### 8.1 Required decision before import

The `VLEInteraction` unique constraint `uniq_vle_interaction_enroll_material_day` rejects 2,195,960 source rows. No schema change was made. Two options need review:

1. **Aggregate** duplicate rows at the model grain and sum `sum_click` in a documented staging step (10,655,280 raw rows → 8,459,320 interaction rows).
2. **Preserve every source row** by adding a source-row identifier and relaxing/replacing the unique constraint.

Option 1 preserves total clicks and matches the feature definitions but deliberately transforms the source grain. Option 2 preserves raw rows but needs a schema change. Silent deduplication is not acceptable.

### 8.2 Bulk-import integrity

Django `clean()` is not called by `bulk_create()` or ordinary `save()`. Cross-table rules must therefore be validated by set-based SQL or a staging step before insertion:

- `Submission.enrollment.course_offering == Submission.assessment.course_offering`
- `VLEInteraction.enrollment.course_offering == VLEInteraction.material.course_offering`
- `Enrollment.unregistration_date_days >= registration_date_days`
- `LecturerCourse.lecturer.role == "lecturer"`

Database unique/check constraints remain the final integrity gate. No schema changes were made in this phase.

---

## 9. Data-Quality Issues

| Issue | Count | Severity | Action |
|---|---:|---|---|
| `studentVle` duplicates at `VLEInteraction` grain | 2,195,960 rows | **High** | Decide aggregation vs source-row identifier before import |
| Banked assessments are not new activity | 1,909 rows | Medium | Exclude `is_banked = 1` from early-submission features |
| Withdrawn with missing unregistration date | 93 | Medium | Flag; withdrawal date cannot be compared with day 28 |
| Non-withdrawn with unregistration date | 9 | Medium | Flag inconsistent records; do not silently correct |
| Missing registration date | 45 | Low | Keep/report; 38 already excluded by early withdrawal, 7 remain in A and are excluded by B |
| Submissions with missing score | 173 | Low | Count submissions without requiring score |
| Assessments with missing due date | 11 | Low | Keep nullable; do not infer |
| VLE materials with missing week range | 5,243 | Low | Keep nullable; not needed for baseline |
| Negative relative dates | 688,988 VLE / 2,057 submissions / 32,312 registrations / 2,678 unregistrations | Low | Valid OULAD convention; keep signed integers |
| Actual outcome counts differ from plan | Fail 7,052; Withdrawn 10,156 | Low | Use verified counts in all reports |
| Assessment weights do not always sum to 100 | 100–300 per presentation | Low | Preserve source values; do not rescale |

---

## 10. Commands Run

Representative commands (run from the project root):

```bash
# Isolated PostgreSQL test cluster
scripts/setup_test_postgres.sh

# All existing automated tests against PostgreSQL
DJANGO_SETTINGS_MODULE=student_prediction.test_settings \
  .venv/bin/python manage.py test -v 2

# Dependency installation and verification
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check

# OULAD integrity
sha256sum datasets/raw/oulad/*.csv

# Read-only exploration and profile generation
.venv/bin/python scripts/explore_oulad.py

# Repository state
git status --short
git check-ignore -v datasets/raw/oulad/studentInfo.csv \
  datasets/processed/oulad_profile.json .env
```

Final verification results:

```text
Ran 14 tests in ~2.0s
OK

No broken requirements found.

PostgreSQL test role: LOGIN, CREATEDB (not superuser)
Application DB academic table row counts: all 0
All seven raw OULAD hashes unchanged
```

---

## 11. Final State

- All existing tests pass on PostgreSQL.
- `pip check` is clean.
- Raw OULAD files are unchanged and Git-ignored.
- The generated profile exists at `datasets/processed/oulad_profile.json` and is Git-ignored.
- The application database contains no OULAD rows.
- No model, migration, or schema change was made.
- No later-phase work was started.

### Files modified/created in this phase

```text
scripts/explore_oulad.py                     (new)
scripts/setup_test_postgres.sh               (new)
student_prediction/test_settings.py          (new)
docs/oulad_data_exploration.md               (new)
docs/database_schema.md                      (modified)
PHASE_1B1_COMPLETION_REPORT.md               (new)
datasets/processed/oulad_profile.json        (generated, ignored)
requirements.txt                             (modified)
.env.example                                 (modified)
.gitignore                                   (modified)
IMPLEMENTATION_CHECKLIST.md                  (modified)
.env                                         (modified, ignored)
```

`PHASE_1A2_COMPLETION_REPORT.md` remains an existing untracked file from the prior phase and was not modified here.

---

## 12. Decisions Awaiting Review

1. **VLE interaction grain:** aggregate duplicate `studentVle` rows (summing clicks), or preserve raw rows with a source-row identifier and schema change.
2. **Final analytic cohort:** Cohort A (27,553; 44.16% at-risk) or Cohort B (27,528; 44.14% at-risk).
3. **Ambiguous registration records:** how to treat the 93 withdrawn records with missing unregistration dates and the 9 non-withdrawn records with unregistration dates.
4. **Banked assessments:** confirm exclusion from `n_early_submissions` and `early_mean_score`.
5. **`early_mean_score`:** confirm exclusion from the primary baseline until score-release timing can be established.

**Stopping here for review.** No import, feature pipeline, model, dashboard, or API work has begun.
