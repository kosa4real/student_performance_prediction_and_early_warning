# OULAD Data Import (Phases 1B.2a and 1B.2b)

**Implementation date:** 2026-12-12  
**Core command:** `academics/management/commands/import_oulad.py`  
**Core service:** `academics/services/oulad_import.py`  
**VLE command:** `academics/management/commands/import_oulad_vle.py`  
**VLE service:** `academics/services/oulad_vle_import.py`  
**Tests:** `academics/test_oulad_import.py`, `academics/test_oulad_vle_import.py`

This document describes how the approved OULAD data is validated and imported
into the existing Django/PostgreSQL schema.

> **Scope guard:** Phase 1B.2a imports the six core CSV files. Phase 1B.2b
> imports `studentVle.csv` as aggregated `VLEInteraction` rows. Neither phase
> filters the analytic cohort, computes model features, trains a model, or
> builds dashboards/APIs.

---

## 1. Files imported

| CSV | Target models | Rows in verified dataset |
|---|---|---:|
| `courses.csv` | `Module`, `CourseOffering` | 22 |
| `studentInfo.csv` + `studentRegistration.csv` | `Student`, `Enrollment` | 32,593 |
| `assessments.csv` | `Assessment` | 206 |
| `studentAssessment.csv` | `Submission` | 173,912 |
| `vle.csv` | `VLEMaterial` | 6,364 |
| `studentVle.csv` | `VLEInteraction` | 10,655,280 raw → 8,459,320 aggregated |

The raw VLE file is not unique at the `VLEInteraction` grain. It is aggregated
by enrollment/material/day and `sum_click` is summed; see Section 8.

## 2. Prerequisites

1. The raw OULAD files are present in `datasets/raw/oulad/`.
2. The exploration profile `datasets/processed/oulad_profile.json` exists. It is
   produced by `scripts/explore_oulad.py` and contains the expected SHA-256
   checksums and row counts for every raw file.
3. The application database is reachable through the normal `DB_*` environment
   variables and `academics` migrations are applied.
4. The command is **not** pointed at an automated test database. It refuses any
   database whose name starts with `test_` or equals `TEST_DB_TEST_NAME`.

The raw files must not be edited. The importer opens them read-only and aborts if
their checksums no longer match the exploration profile.

## 3. Usage

Always run a dry run first:

```bash
.venv/bin/python manage.py import_oulad \
    --data-dir datasets/raw/oulad \
    --dry-run
```

If validation passes and the target database is empty for these source keys,
run the real import:

```bash
.venv/bin/python manage.py import_oulad \
    --data-dir datasets/raw/oulad
```

Optional arguments:

- `--profile PATH` — alternate exploration profile (default:
  `datasets/processed/oulad_profile.json`).
- `--dry-run` — validates everything and reports what would be written, without
  writing.

## 4. Pre-import validation

Validation must complete successfully before any row is inserted. The command
reports the specific failing file/row and exits non-zero on failure.

Checks performed:

1. **File presence** — all six required CSVs exist.
2. **Required columns** — the expected source header is present for each CSV.
   Demographic columns are checked for presence but are not persisted.
3. **Checksums** — each file's SHA-256 matches the exploration profile.
4. **Row counts** — each file's row count matches the exploration profile.
5. **Target database** — connection is PostgreSQL and is not a test database.
6. **Source grains** — no duplicate keys at the model grain:
   - `courses`: (`code_module`, `code_presentation`)
   - `studentInfo`: (`code_module`, `code_presentation`, `id_student`)
   - `studentRegistration`: (`code_module`, `code_presentation`, `id_student`)
   - `assessments`: (`code_module`, `code_presentation`, `id_assessment`)
   - `studentAssessment`: (`id_student`, `id_assessment`)
   - `vle`: (`code_module`, `code_presentation`, `id_site`)
7. **Numeric and categorical values** — integers are parsed strictly; negative
   relative days are accepted; weights and scores must be 0–100; `final_result`
   and `assessment_type` must match the model choices; `is_banked` must be 0/1.
8. **Referential integrity** — every module/presentation in the five dependent
   files exists in `courses.csv`; every `id_assessment` resolves; every
   `studentAssessment` row resolves to an enrollment in the assessment's
   offering; every VLE material resolves to an offering.
9. **Cross-course rules** — a submission's enrollment and assessment must belong
   to the same course offering; `studentInfo` and `studentRegistration` must have
   the same enrollment keys.
10. **Date consistency** — `date_unregistration` may not precede
    `date_registration`; missing dates are preserved as `NULL`. Negative dates are
    preserved, not corrected.
11. **VLE week ranges** — `week_to >= week_from` when both are present; missing
    weeks stay `NULL`.

If any check fails, the command stops before opening a write transaction.

## 5. Mapping details

| Source | Target | Notes |
|---|---|---|
| `courses.code_module` | `Module.code` | One row per OULAD module. `Module.name` stays empty. |
| `courses.code_presentation` | `CourseOffering.presentation_code` | Together with module forms the offering. |
| `courses.module_presentation_length` | `CourseOffering.duration_days` | Kept exactly. `start_date` stays `NULL`. |
| `studentInfo.id_student` | `Student.external_student_id` | One `Student` per unique OULAD id, `data_source=OULAD`, `full_name=""`. |
| `studentInfo` outcome/credits/attempts | `Enrollment.final_result`, `studied_credits`, `num_of_prev_attempts` | All four outcomes imported; negative dates allowed; no demographic fields imported. |
| `studentRegistration` dates | `Enrollment.registration_date_days`, `unregistration_date_days` | `?` becomes `NULL`; ambiguous but schema-compatible records are kept. |
| `assessments.id_assessment` | `Assessment.external_assessment_id` | Original id preserved. |
| `assessments.assessment_type` | `Assessment.assessment_type` | `TMA`, `CMA`, `Exam`. |
| `assessments.date` | `Assessment.due_date_days` | Missing stays `NULL`. |
| `assessments.weight` | `Assessment.weight` | Source weights preserved; not rescaled. |
| `studentAssessment` | `Submission` | Resolved by student + assessment; offering consistency checked. |
| `studentAssessment.date_submitted` | `Submission.submission_date_days` | Negative values preserved. |
| `studentAssessment.is_banked` | `Submission.is_banked` | Banked rows imported, not discarded. |
| `studentAssessment.score` | `Submission.score` | Missing stays `NULL`; 0–100 validated. |
| `vle.id_site` | `VLEMaterial.external_site_id` | Original id preserved. |
| `vle.week_from` / `week_to` | `VLEMaterial.week_from` / `week_to` | Missing stays `NULL`. |

`Enrollment.is_in_analytic_sample` is left at its default (`False`). The import
does not mark an analytic cohort.

## 6. Idempotency and conflict handling

Before writing, the importer compares the database with the validated source
keys:

- **Empty for these keys** — the import proceeds.
- **Complete exact match** — nothing is written; the command reports that the
  import is already complete. Running the same import twice is safe.
- **Partial or conflicting state** — the command stops without writing anything
  and lists missing/unexpected records.

The importer never deletes records, never updates existing students, and never
touches unrelated modules, synthetic demo students, or user accounts. For the
core six-file import, all inserts happen inside a single `transaction.atomic()`
block using batched `bulk_create` calls with preloaded ID maps. The VLE importer
uses the COPY-based transaction described in Section 8.

## 7. Verified results

The real dataset was imported into the development database on 2026-12-12.

| Model | Expected | Actual |
|---|---:|---:|
| `Module` | 7 | 7 |
| `CourseOffering` | 22 | 22 |
| `Student` (OULAD) | 28,785 | 28,785 |
| `Enrollment` | 32,593 | 32,593 |
| `Assessment` | 206 | 206 |
| `Submission` | 173,912 | 173,912 |
| `VLEMaterial` | 6,364 | 6,364 |
| `VLEInteraction` | 8,459,320 | 8,459,320 |

Verified data-quality results:

| Check | Result |
|---|---:|
| `final_result`: Pass / Distinction / Fail / Withdrawn | 12,361 / 3,024 / 7,052 / 10,156 |
| Missing `date_registration` | 45 |
| Missing `date_unregistration` | 22,521 |
| Negative registration days | 32,312 |
| Negative unregistration days | 2,678 |
| Withdrawn with missing unregistration | 93 |
| Non-withdrawn with an unregistration date | 9 |
| Missing assessment due dates | 11 |
| Missing submission scores | 173 |
| Banked submissions | 1,909 |
| Banked submissions not on day −1 | 0 |
| Negative submission days | 2,057 |
| VLE materials missing week bounds | 5,243 each |
| Duplicate source keys / cross-course submissions / orphan FKs | 0 |
| `is_in_analytic_sample = True` | 0 |

Execution time (verified run): validation-only dry run ≈ 12.2 s; real import
≈ 28.7 s (command-reported) and ≈ 30.3 s wall clock; second identical run
≈ 14.3 s and wrote zero rows.

The six core raw CSV files were verified in Phase 1B.2a, and `studentVle.csv`
still matches its exploration-profile SHA-256 checksum after the VLE import.

## 8. VLE interaction import (Phase 1B.2b)

### 8.1 Why the data must be aggregated first

`studentVle.csv` contains 10,655,280 rows, but the `VLEInteraction` table stores
one row per **enrollment + VLE material + day**. The raw file is not unique at
that grain:

| Measure | Count |
|---|---:|
| Raw rows | 10,655,280 |
| Distinct interaction keys | 8,459,320 |
| Excess rows at the interaction grain | 2,195,960 |
| Exact duplicate raw rows | 787,170 |

The approved rule is to group by
`(code_module, code_presentation, id_student, id_site, date)` and sum
`sum_click`. Exact duplicate rows are **not** discarded. The dataset does not
say whether an identical row is a repeated event or a repeated recording, so
both are treated as activity and their clicks are added. This assumption is
documented in the completion report and should be covered by a sensitivity
analysis if exact duplicates are later suspected to be recording artefacts.

### 8.2 COPY instead of one INSERT per row

Loading 10.6 million rows through Django model objects would create millions of
Python objects and issue either millions of `INSERT` statements or very large
`bulk_create` batches. The VLE importer instead uses Psycopg 3's client-side
`COPY ... FROM STDIN`:

1. The CSV is opened read-only and streamed in 8 MiB chunks into a
   session-local PostgreSQL temporary table, `oulad_vle_stage`.
2. PostgreSQL parses and type-checks the CSV. No superuser role, server-side
   file access, or `pg_read_server_files` permission is required.
3. All validation and aggregation use set-based SQL on that staging table.
4. Temporary tables are dropped explicitly and also disappear automatically if
   the transaction rolls back.

This keeps the Python process small: the measured peak resident memory was about
138 MiB for the real import, while PostgreSQL did the heavy sorting and
aggregation.

### 8.3 Usage

The six core files must already be imported. Always run the dry run first:

```bash
.venv/bin/python manage.py import_oulad_vle \
    --data-dir datasets/raw/oulad \
    --dry-run
```

Then run the real import:

```bash
.venv/bin/python manage.py import_oulad_vle \
    --data-dir datasets/raw/oulad
```

Optional arguments:

- `--profile PATH` — alternate exploration profile (default:
  `datasets/processed/oulad_profile.json`).
- `--dry-run` — performs checksum/header checks, staging COPY, all validation,
  aggregation, FK resolution and destination-state detection, reports the
  result, then rolls back without writing `VLEInteraction` rows.

### 8.4 Validation performed

The import aborts before any permanent write if any of these checks fails. It
does not silently skip malformed or unresolved rows.

1. **File identity** — SHA-256 and row count match the exploration profile, and
   the header is exactly `code_module,code_presentation,id_student,id_site,date,sum_click`.
2. **Duplicate statistics** — distinct keys (8,459,320), excess grain rows
   (2,195,960) and exact duplicate rows (787,170) match the profile.
3. **Required/numeric values** — module/presentation text is non-blank; student
   and site ids are non-negative integers; `date` is an integer (negative values
   are valid); `sum_click` is a non-negative integer.
4. **Course references** — every module/presentation exists in `Module` and
   `CourseOffering`.
5. **Enrollment references** — every `(id_student, offering)` resolves to an
   OULAD `Student` and `Enrollment`.
6. **Material references** — every `(offering, id_site)` resolves to a
   `VLEMaterial` in the same offering. The current dataset has 6,364 distinct
   site ids, so a site id maps to exactly one material.
7. **Same-offering rule** — an independently written SQL join confirms that the
   interaction's enrollment offering and material offering are identical.
8. **Aggregation integrity** — aggregated row count equals distinct source keys;
   aggregated total clicks equals raw total clicks; the date range and number of
   negative-day keys are unchanged; the largest aggregated click value fits the
   `PositiveIntegerField` range (2,147,483,647).
9. **FK resolution integrity** — resolved rows and clicks equal the aggregated
   rows and clicks; no row is silently dropped by a join.
10. **Destination state** — the existing OULAD interaction keys and click values
    are compared with the expected set before writing.

All of these are set-based SQL checks. They are fast enough for 10.6 million
rows and avoid loading the CSV into pandas or Django model instances.

### 8.5 Aggregation and insertion SQL

The core aggregation is one statement:

```sql
CREATE TEMP TABLE oulad_vle_aggregated AS
SELECT
    code_module,
    code_presentation,
    id_student,
    id_site,
    "date" AS interaction_date_days,
    SUM(sum_click)::bigint AS sum_click
FROM oulad_vle_stage
GROUP BY code_module, code_presentation, id_student, id_site, "date";
```

`DISTINCT` is deliberately not used: it would discard click counts. The
aggregated table is then resolved to database ids:

```sql
CREATE TEMP TABLE oulad_vle_expected AS
SELECT e.id AS enrollment_id,
       vm.id AS material_id,
       a.interaction_date_days,
       a.sum_click::integer AS sum_click
FROM oulad_vle_aggregated a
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
WHERE e.course_offering_id = vm.course_offering_id;
```

The final write is a single set-based statement:

```sql
INSERT INTO academics_vleinteraction
    (enrollment_id, material_id, interaction_date_days, sum_click)
SELECT enrollment_id, material_id, interaction_date_days, sum_click
FROM oulad_vle_expected;
```

Because this bypasses Django's `Model.clean()`, the same-offering rule is
enforced explicitly in the SQL validation above. The existing unique constraint
`uniq_vle_interaction_enroll_material_day` is the final duplicate-key gate; no
`ON CONFLICT DO NOTHING` is used.

### 8.6 Transactions, concurrency and idempotency

- Everything runs inside one `transaction.atomic()` block on one database
  connection.
- A PostgreSQL advisory transaction lock serialises concurrent executions, and
  `LOCK TABLE ... IN SHARE ROW EXCLUSIVE MODE` prevents another writer from
  changing the target table while the state is being checked and inserted.
- The destination is classified as **empty**, **complete**, or **conflict** by
  comparing both interaction keys and `sum_click` values, not by row counts
  alone:
  - **empty** — insert the expected rows;
  - **complete** — the same keys and click values already exist; write nothing;
  - **conflict** — partial, missing, extra or value-mismatched rows exist; abort
    with details and write nothing.
- No truncation, deletion, update of existing rows, or `ON CONFLICT DO NOTHING`
  is performed. Unrelated modules, synthetic students and other VLE rows are
  preserved.
- Immediately after inserting, the new primary-key range is re-read to check that
  the row count and click total match the validated source. `ANALYZE` refreshes
  table statistics after a successful write.

### 8.7 Verified results

Dry run and real import were executed against the development PostgreSQL
database on 2026-12-12.

| Check | Dry run | Real import |
|---|---:|---:|
| Raw rows | 10,655,280 | 10,655,280 |
| Distinct interaction keys | 8,459,320 | 8,459,320 |
| Excess grain rows | 2,195,960 | 2,195,960 |
| Exact duplicate rows | 787,170 | 787,170 |
| Raw total clicks | 39,605,099 | 39,605,099 |
| Aggregated rows | 8,459,320 | 8,459,320 |
| Aggregated total clicks | 39,605,099 | 39,605,099 |
| Rows written | 0 (rolled back) | 8,459,320 |
| Command-reported duration | 151.52 s | 452.86 s |
| Wall-clock duration | 2 min 33 s | 7 min 34 s |
| Peak process memory | 135,256 KB | 141,104 KB |

Post-import verification:

| Check | Result |
|---|---:|
| `VLEInteraction` rows | 8,459,320 |
| Database `SUM(sum_click)` | 39,605,099 |
| Minimum / maximum interaction day | −25 / 269 |
| Negative-day interaction rows | 600,241 (aggregated) |
| Minimum / maximum `sum_click` | 1 / 6,977 |
| Duplicate interaction keys | 0 |
| Orphan enrollment/material references | 0 |
| Cross-course interactions | 0 |
| First four weeks (`0 <= day < 28`) clicks | **7,781,403** |
| First four weeks rows | 1,669,690 aggregated (2,112,323 raw) |
| Raw SHA-256 unchanged | yes |

Per-module source click totals matched the database exactly:

| Module | Source clicks | Database clicks |
|---|---:|---:|
| AAA | 1,246,652 | 1,246,652 |
| BBB | 5,234,176 | 5,234,176 |
| CCC | 4,682,149 | 4,682,149 |
| DDD | 5,530,089 | 5,530,089 |
| EEE | 3,984,227 | 3,984,227 |
| FFF | 17,593,922 | 17,593,922 |
| GGG | 1,333,884 | 1,333,884 |

A spot check also matched the raw file: student `28400`, site `546652`, day
`−10` has 14 clicks in both source and database.

Storage after import:

| Measure | Before | After |
|---|---:|---:|
| Database size | 45 MB | 1,517 MB |
| `VLEInteraction` heap | 48 kB | 486 MB |
| `VLEInteraction` indexes | — | 986 MB |
| `VLEInteraction` total | 48 kB | 1,472 MB |

The second identical run reported destination state `complete`, wrote zero rows,
and left the row count (`8,459,320`), click total (`39,605,099`) and maximum id
(`8,459,320`) unchanged. It took 184.74 s with 142,088 KB peak memory.

Reproduction checks:

```sql
SELECT COUNT(*), SUM(sum_click)
FROM academics_vleinteraction;

SELECT COUNT(*), SUM(sum_click)
FROM academics_vleinteraction
WHERE interaction_date_days >= 0 AND interaction_date_days < 28;

SELECT COUNT(*)
FROM (
    SELECT enrollment_id, material_id, interaction_date_days
    FROM academics_vleinteraction
    GROUP BY 1, 2, 3
    HAVING COUNT(*) > 1
) duplicates;

SELECT COUNT(*)
FROM academics_vleinteraction vi
JOIN academics_enrollment e ON e.id = vi.enrollment_id
JOIN academics_vlematerial m ON m.id = vi.material_id
WHERE e.course_offering_id <> m.course_offering_id;
```

## 9. Automated tests

Run the tests against the isolated PostgreSQL test database:

```bash
scripts/setup_test_postgres.sh
DJANGO_SETTINGS_MODULE=student_prediction.test_settings \
    .venv/bin/python manage.py test
```

Phase 1B.2a added 23 core-import tests. Phase 1B.2b adds 24 VLE tests; the full
suite contains **61 tests, all passing**. The VLE tests cover successful import
and FK mapping, aggregation across different rows and exact duplicates, click
preservation, separate dates and offerings, negative days, missing/invalid
columns and values, unknown students/materials/offerings, cross-course
references, checksum/row-count/duplicate-statistics mismatches, aggregated click
capacity, dry-run, repeated import, conflicting click values, partial imports,
transaction rollback and preservation of unrelated records.

## 10. Deliberately excluded in this phase

- Analytic-cohort filtering and `is_in_analytic_sample` marking.
- Feature computation, model training, dashboards, and APIs.
- Demographic attributes from `studentInfo.csv` (not stored in the current
  schema and not used as model inputs).
- Any schema change. The existing `VLEInteraction` grain, constraints and
  indexes were used as-is.

