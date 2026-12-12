# Phase 1B.2b Completion Report: OULAD VLE Interaction Import

**Date:** 2026-12-12  
**Status:** Complete and verified  
**Scope:** Import `studentVle.csv` into `VLEInteraction` using the approved
enrollment/material/day grain, then verify and stop for review.

---

## 1. Summary

Phase 1B.2b imported the OULAD VLE click log into PostgreSQL. The raw file
contains 10,655,280 rows, but the approved `VLEInteraction` grain is one row per
enrollment, VLE material and relative day. The importer streamed the CSV into a
session-local staging table with client-side `COPY FROM STDIN`, validated it with
set-based SQL, aggregated it with `GROUP BY` / `SUM(sum_click)`, resolved
`Enrollment` and `VLEMaterial` foreign keys, and inserted **8,459,320** rows in
one transaction.

All 39,605,099 source clicks were preserved, including clicks from exact
duplicate raw rows. A dry run wrote nothing; the real import completed in
452.86 s; a second identical import detected the complete dataset and wrote zero
rows. All 61 PostgreSQL tests pass, including 24 new VLE-import tests.

No schema change, cohort filtering, feature computation, model work, dashboard,
API, or infrastructure change was made.

---

## 2. Files

### Created

- `academics/services/oulad_vle_import.py` — reusable staging, validation,
  aggregation, FK-resolution and insertion service.
- `academics/management/commands/import_oulad_vle.py` — `manage.py` command with
  `--data-dir`, `--profile` and `--dry-run`.
- `academics/test_oulad_vle_import.py` — 24 VLE-import tests.
- `PHASE_1B2B_COMPLETION_REPORT.md` — this report.

### Updated

- `docs/oulad_import.md` — VLE import design, validation, SQL, idempotency,
  results, performance and reproduction commands.
- `docs/database_schema.md` — VLE grain resolution, implemented COPY strategy
  and cross-course validation notes.
- `IMPLEMENTATION_CHECKLIST.md` — Phase 1B.2b status and completion criteria.
- `PROJECT_PLAN.md` — verified VLE import status and loaded-dataset note.

The raw CSV files were opened read-only and were not modified or deleted.

---

## 3. Prerequisite verification

| Prerequisite | Result |
|---|---|
| PostgreSQL connectivity | PostgreSQL 16.15 at `localhost:5432`, database `student_prediction_db` |
| Django / driver | Django 5.2.20, Psycopg 3.3.9 |
| Core six-file import complete | Yes |
| `Module` count | 7 |
| `CourseOffering` count | 22 |
| OULAD `Student` count | 28,785 |
| `Enrollment` count | 32,593 |
| `Assessment` count | 206 |
| `Submission` count | 173,912 |
| `VLEMaterial` count | 6,364 |
| `VLEInteraction` before import | 0 |
| `studentVle.csv` present | Yes, 453,836,331 bytes (432.8 MB) |
| `studentVle.csv` SHA-256 | `52668253d876c5becbcb72185977152700cecab2942aca807fecc3dd54b937f0` |
| SHA-256 matches exploration profile | Yes |
| Raw row count matches profile | Yes, 10,655,280 |
| Disk space | 225 GB available before import |
| Memory | 30 GiB total, sufficient free memory plus reclaimable cache |
| Intended target database | Development database, not a test database |
| `VLEInteraction` constraints | `uniq_vle_interaction_enroll_material_day` and `chk_vle_interaction_sum_click_non_negative` present |
| Restricted role | Import used client-side COPY; no superuser or server-file access required |

All prerequisites passed before the import proceeded.

---

## 4. Dry-run results

Command:

```bash
.venv/bin/python manage.py import_oulad_vle --dry-run
```

| Measure | Result |
|---|---:|
| Raw rows | 10,655,280 |
| Distinct interaction keys | 8,459,320 |
| Excess grain rows | 2,195,960 |
| Exact duplicate raw rows | 787,170 |
| Raw total clicks | 39,605,099 |
| Aggregated rows | 8,459,320 |
| Aggregated total clicks | 39,605,099 |
| Interaction date range | −25 to 269 |
| Negative-day aggregated rows | 600,241 |
| Largest aggregated click value | 6,977 |
| Unresolved module/presentation | 0 |
| Unresolved enrollments | 0 |
| Unresolved materials | 0 |
| Ambiguous site ids | 0 |
| Cross-course interactions | 0 |
| Destination state | `empty` |
| Existing VLE rows / clicks | 0 / 0 |
| Rows that would be inserted | 8,459,320 |
| Rows actually written | 0 |
| Command-reported duration | 151.52 s |
| Wall-clock duration | 2:32.79 |
| Peak process memory | 135,256 KB (about 132 MiB) |

The dry run performed the full checksum/header validation, staging COPY,
row/duplicate validation, referential validation, aggregation, FK resolution and
destination-state check inside a transaction, then rolled back.

---

## 5. Real import results

Command:

```bash
.venv/bin/python manage.py import_oulad_vle
```

| Measure | Result |
|---|---:|
| Raw rows | 10,655,280 |
| Aggregated rows inserted | 8,459,320 |
| Raw total clicks | 39,605,099 |
| Aggregated total clicks | 39,605,099 |
| Database `SUM(sum_click)` after commit | 39,605,099 |
| Interaction date range | −25 to 269 |
| Negative-day aggregated rows | 600,241 |
| Minimum / maximum `sum_click` | 1 / 6,977 |
| Unresolved foreign keys | 0 |
| Cross-course interactions | 0 |
| Command-reported duration | 452.86 s |
| Wall-clock duration | 7:34.08 |
| Peak process memory | 141,104 KB (about 138 MiB) |
| Table statistics refreshed | Yes (`ANALYZE`) |

The import performed a post-insert verification over the newly inserted
primary-key range and confirmed 8,459,320 rows and 39,605,099 clicks. Because
the source was aggregated and exact duplicates were summed, the database total
is expected to equal the raw source total.

### 5.1 Final academic table counts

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

The core six-file import was unchanged by Phase 1B.2b.

---

## 6. Post-import verification

### 6.1 Source versus database clicks

The raw CSV was re-read independently and compared with the database:

| Module | Raw source clicks | Database clicks |
|---|---:|---:|
| AAA | 1,246,652 | 1,246,652 |
| BBB | 5,234,176 | 5,234,176 |
| CCC | 4,682,149 | 4,682,149 |
| DDD | 5,530,089 | 5,530,089 |
| EEE | 3,984,227 | 3,984,227 |
| FFF | 17,593,922 | 17,593,922 |
| GGG | 1,333,884 | 1,333,884 |
| **Total** | **39,605,099** | **39,605,099** |

A spot check also matched: student `28400`, site `546652`, day `−10` has 14
clicks in both the raw file and the database.

### 6.2 First four weeks

The approved observation window is half-open: `0 <= interaction_date_days < 28`
(days 0–27 inclusive).

| Measure | Result |
|---|---:|
| Raw rows in window | 2,112,323 |
| Raw clicks in window | **7,781,403** |
| Aggregated database rows in window | 1,669,690 |
| Database clicks in window | **7,781,403** |

The click total exactly matches the exploratory expected value. The database row
count is lower than the raw row count because multiple raw rows at the same
enrollment/material/day are now one aggregated row.

### 6.3 Integrity checks

| Check | Result |
|---|---:|
| Duplicate interaction keys | 0 |
| Orphan enrollment references | 0 |
| Orphan material references | 0 |
| Cross-course interactions | 0 |
| Negative interaction days preserved | Yes; 600,241 aggregated rows, minimum −25 |
| `studentVle.csv` SHA-256 unchanged | Yes |
| Unrelated records deleted or changed | No |

### 6.4 Storage

| Measure | Before | After |
|---|---:|---:|
| Database size | 45 MB | 1,517 MB |
| `VLEInteraction` heap | 48 kB | 486 MB |
| `VLEInteraction` indexes | — | 986 MB |
| `VLEInteraction` total relation size | 48 kB | 1,472 MB |

Free disk space after import remained about 222 GB.

---

## 7. PostgreSQL test results

Command:

```bash
DJANGO_SETTINGS_MODULE=student_prediction.test_settings \
    .venv/bin/python manage.py test
```

| Result | Count |
|---|---:|
| New Phase 1B.2b VLE tests | 24 |
| Total project tests | 61 |
| Failures / errors | 0 |

The VLE tests use small fictional CSVs against the isolated PostgreSQL test
database. They cover:

- successful import and FK mapping;
- aggregation of different clicks at one key;
- exact duplicate rows being summed, not discarded;
- total-click preservation and negative interaction days;
- separate dates and separate course offerings;
- missing required columns and non-numeric values;
- negative click counts;
- unknown students, materials and offerings;
- cross-course material references;
- checksum, row-count and duplicate-statistics mismatches;
- aggregated click capacity against the integer field limit;
- dry-run behaviour and repeated import;
- conflicting click values and partial imports;
- transaction rollback after a simulated write failure;
- preservation of unrelated and synthetic records.

Tests are PostgreSQL-only; the development database is never used by the test
settings.

---

## 8. Repeated-import verification

A second real import was run after the first:

```bash
.venv/bin/python manage.py import_oulad_vle
```

| Measure | Before | After |
|---|---:|---:|
| `VLEInteraction` rows | 8,459,320 | 8,459,320 |
| `SUM(sum_click)` | 39,605,099 | 39,605,099 |
| Maximum primary key | 8,459,320 | 8,459,320 |
| Rows written by second run | — | 0 |

The command reported destination state `complete`, confirmed that existing keys
and click values match the source, and wrote nothing. The second run took
184.74 s (3:06.05 wall clock) with 142,088 KB peak memory. A final re-run with
the cleaned-up code also reported `complete`, wrote zero rows, and took 166.19 s
with 141,780 KB peak memory. No click values changed.

---

## 9. Remaining issues and assumptions

1. **Exact duplicates are treated as activity.** The source has 787,170 exact
   duplicate raw rows and 2,195,960 excess rows at the interaction grain. The
   approved policy sums all of them because the dataset cannot distinguish a
   repeated click event from a repeated recording. This assumption should be
   revisited with a sensitivity analysis if exact duplicates are later suspected
   to be data artefacts.
2. **Aggregated row count differs from raw row count.** The database stores
   8,459,320 rows, not 10,655,280. The first-four-week window contains 1,669,690
   aggregated rows versus 2,112,323 raw rows. Click totals are preserved, so
   click-based features are unaffected by this grain reduction.
3. **Server-side temporary storage was not separately instrumented.** The
   client process peak was about 138 MiB. PostgreSQL used temporary staging and
   aggregation tables during the transaction; their peak disk usage was not
   measured independently, though 225 GB was available and the database grew to
   1,517 MB.
4. **No schema change was made.** The existing `VLEInteraction` grain,
   unique/check constraints and indexes were used as-is. No source-row identifier
   was added.
5. **No later-phase work was performed.** Cohort filtering,
   `is_in_analytic_sample`, feature computation, model training, dashboards,
   authentication/API changes and new infrastructure remain out of scope.
6. **The working tree is uncommitted.** Changes are left for review; no commit
   was created.

---

## 10. Reproduction commands

```bash
# Prerequisites
scripts/setup_test_postgres.sh

# Automated tests (isolated PostgreSQL)
DJANGO_SETTINGS_MODULE=student_prediction.test_settings \
    .venv/bin/python manage.py test

# Validate and aggregate without writing
.venv/bin/python manage.py import_oulad_vle --dry-run

# Real import
.venv/bin/python manage.py import_oulad_vle

# Idempotency check
.venv/bin/python manage.py import_oulad_vle

# Key verification
.venv/bin/python manage.py shell -c "
from django.db import connection
with connection.cursor() as c:
    c.execute('SELECT COUNT(*), SUM(sum_click) FROM academics_vleinteraction')
    print(c.fetchone())
    c.execute('''SELECT COUNT(*), SUM(sum_click) FROM academics_vleinteraction
                 WHERE interaction_date_days >= 0 AND interaction_date_days < 28''')
    print(c.fetchone())
"
```

**Phase 1B.2b is complete and stopped for review.**
