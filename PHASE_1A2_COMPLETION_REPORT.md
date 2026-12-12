# Phase 1A.2 Database Design and Academic Models - Completion Report

**Date**: 2026-12-11  
**Status**: ✅ COMPLETE (implementation verified; awaiting review)  
**Scope**: Database schema/models for OULAD-aligned academics app + Phase 1A.1 setup hardening

---

## Executive Summary

Phase 1A.2 implemented the academic database schema in the existing Django project without recreating the project or deleting the existing PostgreSQL development database. The existing `accounts.CustomUser` model was preserved. OULAD dataset documentation was consulted to align the schema; no OULAD CSV files were downloaded or imported.

Setup issues from Phase 1A.1 were addressed: dependencies verified, Django upgraded to the latest compatible 5.2.x security patch, local DB password rotated (credentials not recorded in docs), `.env` confirmed ignored, Git initialized, and PostgreSQL connectivity re-verified.

---

## 1. What Was Implemented

### 1.1 Setup / Hardening (Task 1)

- **Runtime/dependency verification**
  - Virtualenv Python: `Python 3.14.4` (`.venv/bin/python`)
  - pip: `pip 26.3`
  - Installed before upgrade: Django 5.2, djangorestframework 3.18.3, psycopg 3.3.9, python-dotenv 1.2.4
  - `python -m pip check`: `No broken requirements found.` (before and after upgrade)

- **Django security patch upgrade**
  - Upgraded to latest compatible 5.2.x: **Django 5.2.20** (`Django>=5.2.20,<5.3`)
  - `requirements.txt` updated to pin `Django==5.2.20`

- **Python version note**
  - Python 3.13 was requested as preferred if compatibility problems existed.
  - `python3.13` is **not installed** on this system; system Python is 3.14.4 and the existing venv uses Python 3.14.4.
  - The venv was **not recreated** because Django 5.2.20 supports Python 3.14 and project checks/tests passed.

- **Database credential rotation**
  - The exposed local PostgreSQL development password was replaced with a randomly generated password.
  - Local `.env` was updated (quoted values for safe parsing). The password was not printed or stored in documentation.
  - `student_prediction/settings.py` no longer contains a hardcoded DB password fallback.

- **Documentation credential cleanup**
  - Removed actual credential values from `README.md` and `PHASE_1A1_COMPLETION_REPORT.md`.
  - `.env.example` contains placeholders only.

- **Git / migration tracking**
  - Git initialized (`git init`).
  - Confirmed `.env` and `.venv` are ignored (`git check-ignore -v .env .venv`).
  - `.gitignore` does not ignore Django migration files; `academics/migrations/0001_initial.py` is present and trackable.

- **PostgreSQL connectivity verification**
  - Connectivity verified after password rotation using psycopg (`SELECT 1` succeeded).
  - PostgreSQL version: `PostgreSQL 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1) ...`

### 1.2 OULAD Schema Verification (Task 2)

- Consulted official/public OULAD documentation:
  - Kuzilek, J., Hlosta, M., Zdrahal, Z. (2017). *Open University Learning Analytics dataset*. Scientific Data. https://doi.org/10.1038/sdata.2017.171
  - UCI ML Repository OULAD page: https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset
- The `https://analyse.kmi.open.ac.uk/open_dataset` URL redirected to a general OU Analyse page during this session; the published Scientific Data descriptor was used as the authoritative schema reference.
- Documented columns/relationships reviewed for: `courses.csv`, `studentInfo.csv`, `studentRegistration.csv`, `assessments.csv`, `studentAssessment.csv`, `vle.csv`, `studentVle.csv`.
- **No OULAD CSV files were downloaded or inspected. No dataset import was performed. No source columns were invented.**

### 1.3 Academic Models (Task 3)

Implemented in `academics/models.py` (preserving `accounts.CustomUser`):

- `Module`
- `CourseOffering`
- `LecturerCourse`
- `Student`
- `Enrollment`
- `Assessment`
- `Submission`
- `VLEMaterial`
- `VLEInteraction`

Key design decisions:
- OULAD/synthetic identity separation via `Student.data_source` + unique (`data_source`, `external_student_id`).
- Relative OULAD day fields use signed integers where source allows negative values.
- `Enrollment.final_result` is stored as an outcome label only and is explicitly documented as **not a prediction input feature**.
- Cross-table same-offering rules are enforced in model `clean()` (Submission, VLEInteraction) for ORM/admin/service-layer validation; DB constraints enforce integrity rules that can be expressed directly.
- VLEInteraction uniqueness matches documented `studentVle` grain (`enrollment`, `material`, `interaction_date_days`).

### 1.4 Admin, Migrations, Tests, Docs (Tasks 5-7)

- Registered academic models in Django admin with `list_display`, `search_fields`, `list_filter`, pagination defaults, and safe relation handling.
- Used `raw_id_fields` for `VLEInteraction` admin relations to avoid loading large tables into dropdowns.
- Added `CustomUser` admin registration to support `LecturerCourse` autocomplete.
- Created and applied `academics/migrations/0001_initial.py`.
- Added automated tests in `academics/tests.py`.
- Created `docs/database_schema.md` with ERD, constraints/indexes, OULAD mapping, and bulk-import validation notes.
- Updated `IMPLEMENTATION_CHECKLIST.md` to reflect completed Phase 1A.2 items.

---

## 2. Models and Fields

### Existing (preserved)
- **accounts.CustomUser** (AbstractUser)
  - `role` (`lecturer`/`admin`, default `lecturer`)
  - `created_at`, `updated_at`

### academics.Module
- `id` (PK, auto)
- `code` (CharField, max 20, unique)
- `name` (CharField, max 255, blank=True, optional)

### academics.CourseOffering
- `id` (PK, auto)
- `module` (FK -> Module, PROTECT, related_name=`offerings`)
- `presentation_code` (CharField, max 20)
- `duration_days` (PositiveIntegerField)
- `start_date` (DateField, null=True, blank=True)

### academics.LecturerCourse
- `id` (PK, auto)
- `lecturer` (FK -> AUTH_USER_MODEL, CASCADE, related_name=`lecturer_courses`)
- `course_offering` (FK -> CourseOffering, CASCADE, related_name=`lecturer_assignments`)

### academics.Student
- `id` (PK, auto)
- `external_student_id` (CharField, max 64)
- `full_name` (CharField, max 255, blank=True)
- `data_source` (CharField choices: `OULAD`, `SYNTHETIC`)
- `created_at` (DateTimeField, auto_now_add)
- `updated_at` (DateTimeField, auto_now)

### academics.Enrollment
- `id` (PK, auto)
- `student` (FK -> Student, PROTECT, related_name=`enrollments`)
- `course_offering` (FK -> CourseOffering, PROTECT, related_name=`enrollments`)
- `registration_date_days` (IntegerField, null/blank)
- `unregistration_date_days` (IntegerField, null/blank)
- `final_result` (CharField choices: Pass/Distinction/Fail/Withdrawn, null/blank)
- `studied_credits` (PositiveIntegerField, null/blank)
- `num_of_prev_attempts` (PositiveIntegerField, null/blank)
- `is_in_analytic_sample` (BooleanField, default=False)
- `created_at` (DateTimeField, auto_now_add)

### academics.Assessment
- `id` (PK, auto)
- `external_assessment_id` (CharField, max 64)
- `course_offering` (FK -> CourseOffering, CASCADE, related_name=`assessments`)
- `assessment_type` (CharField choices: `TMA`, `CMA`, `Exam`)
- `due_date_days` (IntegerField, null/blank)
- `weight` (DecimalField(5,2), validators 0-100)

### academics.Submission
- `id` (PK, auto)
- `enrollment` (FK -> Enrollment, CASCADE, related_name=`submissions`)
- `assessment` (FK -> Assessment, CASCADE, related_name=`submissions`)
- `submission_date_days` (IntegerField, null/blank)
- `is_banked` (BooleanField, default=False)
- `score` (DecimalField(5,2), null/blank, validators 0-100)

### academics.VLEMaterial
- `id` (PK, auto)
- `external_site_id` (CharField, max 64)
- `course_offering` (FK -> CourseOffering, CASCADE, related_name=`vle_materials`)
- `activity_type` (CharField, max 64)
- `week_from` (IntegerField, null/blank)
- `week_to` (IntegerField, null/blank)

### academics.VLEInteraction
- `id` (PK, auto)
- `enrollment` (FK -> Enrollment, CASCADE, related_name=`vle_interactions`)
- `material` (FK -> VLEMaterial, CASCADE, related_name=`interactions`)
- `interaction_date_days` (IntegerField)
- `sum_click` (PositiveIntegerField)

---

## 3. Entity Relationship Diagram

```mermaid
erDiagram
    AUTH_USER ||--o{ LECTURER_COURSE : assigns
    MODULE ||--o{ COURSE_OFFERING : has
    COURSE_OFFERING ||--o{ LECTURER_COURSE : staffed_by
    COURSE_OFFERING ||--o{ ENROLLMENT : contains
    COURSE_OFFERING ||--o{ ASSESSMENT : contains
    COURSE_OFFERING ||--o{ VLE_MATERIAL : contains
    STUDENT ||--o{ ENROLLMENT : has
    ENROLLMENT ||--o{ SUBMISSION : makes
    ASSESSMENT ||--o{ SUBMISSION : receives
    ENROLLMENT ||--o{ VLE_INTERACTION : generates
    VLE_MATERIAL ||--o{ VLE_INTERACTION : receives

    MODULE {
        bigint id PK
        string code UK
        string name
    }
    COURSE_OFFERING {
        bigint id PK
        bigint module_id FK
        string presentation_code
        int duration_days
        date start_date
    }
    STUDENT {
        bigint id PK
        string external_student_id
        string data_source
        string full_name
    }
    ENROLLMENT {
        bigint id PK
        bigint student_id FK
        bigint course_offering_id FK
        int registration_date_days
        int unregistration_date_days
        string final_result
        bool is_in_analytic_sample
    }
    ASSESSMENT {
        bigint id PK
        bigint course_offering_id FK
        string external_assessment_id
        string assessment_type
        int due_date_days
        decimal weight
    }
    SUBMISSION {
        bigint id PK
        bigint enrollment_id FK
        bigint assessment_id FK
        int submission_date_days
        decimal score
        bool is_banked
    }
    VLE_MATERIAL {
        bigint id PK
        bigint course_offering_id FK
        string external_site_id
        string activity_type
        int week_from
        int week_to
    }
    VLE_INTERACTION {
        bigint id PK
        bigint enrollment_id FK
        bigint material_id FK
        int interaction_date_days
        int sum_click
    }
```

---

## 4. Files Created or Modified

### Created
- `academics/migrations/0001_initial.py`
- `docs/database_schema.md`
- `PHASE_1A2_COMPLETION_REPORT.md` (this report)

### Modified
- `.env` (local only, ignored by Git; rotated DB password / quoted values)
- `requirements.txt` (Django pinned to 5.2.20)
- `student_prediction/settings.py` (removed hardcoded DB password fallback)
- `accounts/admin.py` (CustomUser admin registration)
- `academics/models.py` (academic models, constraints, validation)
- `academics/admin.py` (admin registrations)
- `academics/tests.py` (automated model tests)
- `README.md` (credential redaction + setup/version clarifications)
- `PHASE_1A1_COMPLETION_REPORT.md` (credential redaction + note)
- `IMPLEMENTATION_CHECKLIST.md` (Phase 1A.2 progress marked)

### Preserved / Not Changed
- `accounts/models.py` (`CustomUser`) preserved
- Existing PostgreSQL development DB/data preserved (no destructive operations)
- No prediction/alert/feature-engineering models added
- No OULAD data imported

---

## 5. Migration Results

Actual commands and outcomes:

```text
$ .venv/bin/python manage.py check
System check identified no issues (0 silenced).

$ .venv/bin/python manage.py makemigrations academics
Migrations for 'academics':
  academics/migrations/0001_initial.py
    + Create model CourseOffering
    + Create model Module
    + Create model Assessment
    + Create model LecturerCourse
    + Add field module to courseoffering
    + Create model Student
    + Create model Enrollment
    + Create model Submission
    + Create model VLEMaterial
    + Create model VLEInteraction
    + Create constraint uniq_assessment_offering_external_id on model assessment
    + Create constraint chk_assessment_weight_0_100 on model assessment
    + Create constraint uniq_lecturer_course_offering on model lecturercourse
    + Create constraint uniq_course_offering_module_presentation on model courseoffering
    + Create index idx_enroll_offering_sample on field(s) course_offering, is_in_analytic_sample of model enrollment
    + Create constraint uniq_enrollment_student_course_offering on model enrollment
    + Create constraint chk_enrollment_prev_attempts_non_negative on model enrollment
    + Create constraint uniq_submission_enrollment_assessment on model submission
    + Create constraint chk_submission_score_0_100 on model submission
    + Create constraint uniq_vle_material_offering_site on model vlematerial
    + Create constraint chk_vle_material_week_range on model vlematerial
    + Create index idx_vle_enroll_day on field(s) enrollment, interaction_date_days of model vleinteraction
    + Create index idx_vle_material_day on field(s) material, interaction_date_days of model vleinteraction
    + Create constraint uniq_vle_interaction_enroll_material_day on model vleinteraction
    + Create constraint chk_vle_interaction_sum_click_non_negative on model vleinteraction

$ .venv/bin/python manage.py migrate
Operations to perform:
  Apply all migrations: academics, accounts, admin, auth, contenttypes, sessions
Running migrations:
  Applying academics.0001_initial... OK

$ .venv/bin/python manage.py showmigrations
academics
 [X] 0001_initial
accounts
 [X] 0001_initial
...
sessions
 [X] 0001_initial

$ .venv/bin/python manage.py makemigrations --check --dry-run
No changes detected
```

---

## 6. Automated Test Results

### Test coverage (academics/tests.py, 14 tests)
- Module/course offering creation
- Course offering uniqueness (module + presentation)
- Lecturer-course assignment and duplicate prevention
- Lecturer-course role validation
- Student identity uniqueness per source; same external ID allowed across OULAD/SYNTHETIC
- Enrollment creation and duplicate prevention
- Enrollment nullable fields and valid negative relative dates
- Enrollment unregistration-before-registration rejection
- Assessment negative due date acceptance and weight validation
- Submission invalid score rejection and duplicate prevention
- Submission same-course-offering validation
- VLE interaction same-course-offering validation
- VLE interaction uniqueness per enrollment/material/day
- VLE interaction negative day acceptance

### PostgreSQL default test run (actual)
```text
$ .venv/bin/python manage.py test academics
Creating test database for alias 'default'...
Got an error creating the test database: permission denied to create database
Found 14 test(s).
```
No tests were executed against PostgreSQL because the configured DB user lacks `CREATEDB`. The existing development database was not modified.

### Separate isolated test DB run (actual, passing)
Command used (isolated SQLite test DB under `/tmp/opencode`, no PostgreSQL dev DB changes):
```text
PYTHONPATH=.:/tmp DJANGO_SETTINGS_MODULE=test_settings .venv/bin/python - <<'PY' ... run_tests(['academics']) ...
```
Result:
```text
Found 14 test(s).
Creating test database for alias 'default'...
...
Ran 14 tests in 0.021s

OK
Destroying test database for alias 'default'...
System check identified no issues (0 silenced).
```

---

## 7. Database Verification Results

- `python manage.py check`: passed.
- PostgreSQL connectivity (after password rotation): passed (`SELECT 1` returned successfully).
- Existing tables remain present (includes `accounts_customuser`, auth/admin/session tables).
- New academics tables created via migration (e.g., `academics_module`, `academics_courseoffering`, `academics_lecturercourse`, `academics_student`, `academics_enrollment`, `academics_assessment`, `academics_submission`, `academics_vlematerial`, `academics_vleinteraction`).
- `python -m pip check`: no broken requirements.
- No destructive migrations run; no existing DB records deleted.

---

## 8. Outstanding Issues and Assumptions

- **Python 3.13 unavailable locally:** current verified environment is Python 3.14.4 + Django 5.2.20. Python 3.13 remains preferred for new setups if compatibility issues arise.
- **PostgreSQL test DB creation permission:** DB user cannot create test databases; default `manage.py test` cannot run on PostgreSQL with this user. Tests were verified on a separate isolated SQLite test DB. For PostgreSQL-native test execution, grant `CREATEDB` to a dedicated test role or configure a pre-created test DB.
- **OULAD mapping basis:** schema mapping is based on official published documentation, not local CSV inspection. `studentAssessment` and `studentVle` grain assumptions should be re-verified against actual CSVs before full bulk import.
- **Bulk-import cross-table validation:** model `clean()` enforces same-course-offering rules in ORM/admin flows; bulk imports must use staging/set-based SQL validation and DB constraints as final gate (see `docs/database_schema.md`).
- **Git state:** repository initialized; changes are not committed in this phase.
- **Scope deferred intentionally:** no OULAD import, no feature engineering, no ML models, no prediction/alert models, no auth pages, no dashboards, no REST API endpoints, no destructive rollback test on dev DB.
