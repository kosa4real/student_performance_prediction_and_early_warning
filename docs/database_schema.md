# Database Schema (Phase 1A.2)

## Scope

This document describes the **academic database schema implemented in Django** for the OULAD-based student performance prediction project (Phase 1A.2). It covers the models in `academics` and their relationship to the existing `accounts.CustomUser`.

**Not included (future phases):** feature engineering tables, prediction/alert models, dashboards, and REST API endpoints. Phase 1B.2a now provides a core OULAD data-import command for six source files.

## Source basis (OULAD)

The schema is designed to support the official Open University Learning Analytics Dataset (OULAD) tables described in the dataset documentation:

- Kuzilek, J., Hlosta, M., Zdrahal, Z. (2017). *Open University Learning Analytics dataset*. Scientific Data. https://doi.org/10.1038/sdata.2017.171
- UCI Machine Learning Repository: Open University Learning Analytics dataset. https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset

**Important:** This schema was originally designed from the published documentation. Phase 1B.2a imported the six core files (`courses`, `studentInfo`, `studentRegistration`, `assessments`, `studentAssessment`, `vle`) after validating them against the actual CSVs. Phase 1B.2b imported `studentVle.csv` as 8,459,320 aggregated `VLEInteraction` rows. See `docs/oulad_import.md`.

## Entity relationship diagram

```mermaid
erDiagram
    AUTH_USER ||--o{ LECTURER_COURSE : "lecturer (assigned to)"
    MODULE ||--o{ COURSE_OFFERING : "has presentations"
    COURSE_OFFERING ||--o{ LECTURER_COURSE : "has lecturers"
    COURSE_OFFERING ||--o{ ENROLLMENT : "has enrollments"
    COURSE_OFFERING ||--o{ ASSESSMENT : "has assessments"
    COURSE_OFFERING ||--o{ VLE_MATERIAL : "has VLE materials"
    STUDENT ||--o{ ENROLLMENT : "enrolls in"
    ENROLLMENT ||--o{ SUBMISSION : "has submissions"
    ASSESSMENT ||--o{ SUBMISSION : "receives"
    ENROLLMENT ||--o{ VLE_INTERACTION : "has interactions"
    VLE_MATERIAL ||--o{ VLE_INTERACTION : "is interacted with"

    AUTH_USER {
        bigint id PK
        string username
        string role "lecturer|admin"
    }
    MODULE {
        bigint id PK
        string code UK
        string name "optional"
    }
    COURSE_OFFERING {
        bigint id PK
        bigint module_id FK
        string presentation_code
        int duration_days
        date start_date "optional"
    }
    LECTURER_COURSE {
        bigint id PK
        bigint lecturer_id FK
        bigint course_offering_id FK
    }
    STUDENT {
        bigint id PK
        string external_student_id
        string full_name "optional"
        string data_source "OULAD|SYNTHETIC"
        datetime created_at
        datetime updated_at
    }
    ENROLLMENT {
        bigint id PK
        bigint student_id FK
        bigint course_offering_id FK
        int registration_date_days "nullable, can be negative"
        int unregistration_date_days "nullable, can be negative"
        string final_result "nullable; outcome label only"
        int studied_credits "nullable"
        int num_of_prev_attempts "nullable"
        bool is_in_analytic_sample
        datetime created_at
    }
    ASSESSMENT {
        bigint id PK
        string external_assessment_id
        bigint course_offering_id FK
        string assessment_type "TMA|CMA|Exam"
        int due_date_days "nullable, can be negative"
        decimal weight "0-100"
    }
    SUBMISSION {
        bigint id PK
        bigint enrollment_id FK
        bigint assessment_id FK
        int submission_date_days "nullable, can be negative"
        bool is_banked
        decimal score "nullable, 0-100"
    }
    VLE_MATERIAL {
        bigint id PK
        string external_site_id
        bigint course_offering_id FK
        string activity_type
        int week_from "nullable"
        int week_to "nullable"
    }
    VLE_INTERACTION {
        bigint id PK
        bigint enrollment_id FK
        bigint material_id FK
        int interaction_date_days "can be negative"
        int sum_click ">= 0"
    }
```

## Models, fields, and constraints

All models use Django's default auto-incrementing primary key (`id`, bigint). Foreign keys use database-level referential integrity.

### `accounts.CustomUser` (existing, preserved)
- `role`: `lecturer` or `admin` (default `lecturer`).
- Uses Django default password hashing (PBKDF2+SHA256). No schema changes in this phase.

### `academics.Module`
| Field | Type | Null/blank | Notes |
|---|---|---:|---|
| `code` | CharField(20) | no | **Unique**. OULAD module code (e.g. `AAA`). |
| `name` | CharField(255) | blank allowed | Optional; OULAD does not provide descriptive names. |

**Constraints:** unique `code`.

### `academics.CourseOffering`
| Field | Type | Null/blank | Notes |
|---|---|---:|---|
| `module` | FK -> Module | no | `PROTECT`. |
| `presentation_code` | CharField(20) | no | OULAD presentation (e.g. `2013J`, `2014B`). |
| `duration_days` | PositiveIntegerField | no | Source: `module_presentation_length`. No arbitrary max (values vary by module). |
| `start_date` | DateField | null/blank | Optional for demo/institutional records (not in OULAD). |

**Constraints:** `UniqueConstraint(module, presentation_code)` = `uniq_course_offering_module_presentation`.

### `academics.LecturerCourse`
| Field | Type | Null/blank | Notes |
|---|---|---:|---|
| `lecturer` | FK -> AUTH_USER_MODEL | no | `CASCADE`. |
| `course_offering` | FK -> CourseOffering | no | `CASCADE`. |

**Constraints:** `UniqueConstraint(lecturer, course_offering)` = `uniq_lecturer_course_offering`.
**Validation:** model `clean()` requires the selected user to have role `lecturer` (application-level; enforced in admin/forms/service layer that call `full_clean()`).

### `academics.Student`
| Field | Type | Null/blank | Notes |
|---|---|---:|---|
| `external_student_id` | CharField(64) | no | Source identifier (OULAD `id_student`). |
| `full_name` | CharField(255) | blank allowed | Optional; **must remain blank for anonymized OULAD students**. |
| `data_source` | CharField(16) choices | no | `OULAD` or `SYNTHETIC`. |
| `created_at` | DateTimeField | auto | |
| `updated_at` | DateTimeField | auto | |

**Constraints:** `UniqueConstraint(data_source, external_student_id)` = `uniq_student_source_external_id`. This keeps OULAD and synthetic identities separate and prevents duplicate source IDs within a source.

### `academics.Enrollment`
| Field | Type | Null/blank | Notes |
|---|---|---:|---|
| `student` | FK -> Student | no | `PROTECT`. |
| `course_offering` | FK -> CourseOffering | no | `PROTECT`. |
| `registration_date_days` | IntegerField | null/blank | Relative day; **negative values allowed** (OULAD). |
| `unregistration_date_days` | IntegerField | null/blank | Relative day; **negative values allowed**. |
| `final_result` | CharField(16) choices | null/blank | `Pass/Distinction/Fail/Withdrawn`. **Outcome label only; never a prediction input feature.** |
| `studied_credits` | PositiveIntegerField | null/blank | |
| `num_of_prev_attempts` | PositiveIntegerField | null/blank | |
| `is_in_analytic_sample` | BooleanField | no | Default `False` (set by future filtering). |
| `created_at` | DateTimeField | auto | |

**Constraints:**
- `UniqueConstraint(student, course_offering)` = `uniq_enrollment_student_course_offering` (prevents duplicate enrollment).
- `CheckConstraint(num_of_prev_attempts >= 0 or null)` = `chk_enrollment_prev_attempts_non_negative`.

**Validation:** `clean()` rejects `unregistration_date_days < registration_date_days` when both present.

### `academics.Assessment`
| Field | Type | Null/blank | Notes |
|---|---|---:|---|
| `external_assessment_id` | CharField(64) | no | OULAD `id_assessment`. |
| `course_offering` | FK -> CourseOffering | no | `CASCADE`. |
| `assessment_type` | CharField(8) choices | no | `TMA`, `CMA`, `Exam`. |
| `due_date_days` | IntegerField | null/blank | Relative day; **negative allowed**. |
| `weight` | DecimalField(5,2) | no | 0-100; validators + DB check. |

**Constraints:**
- `UniqueConstraint(course_offering, external_assessment_id)` = `uniq_assessment_offering_external_id`.
- `CheckConstraint(weight between 0 and 100)` = `chk_assessment_weight_0_100`.

### `academics.Submission`
| Field | Type | Null/blank | Notes |
|---|---|---:|---|
| `enrollment` | FK -> Enrollment | no | `CASCADE`. |
| `assessment` | FK -> Assessment | no | `CASCADE`. |
| `submission_date_days` | IntegerField | null/blank | Relative day; **negative allowed**. |
| `is_banked` | BooleanField | no | Default `False`. |
| `score` | DecimalField(5,2) | null/blank | 0-100 when present. |

**Constraints:**
- `UniqueConstraint(enrollment, assessment)` = `uniq_submission_enrollment_assessment` (OULAD-documented grain: one result row per student/assessment; will be re-verified against actual CSVs before bulk import).
- `CheckConstraint(score 0-100 or null)` = `chk_submission_score_0_100`.

**Cross-table rule:** `clean()` enforces that `enrollment.course_offering_id == assessment.course_offering_id`.

### `academics.VLEMaterial`
| Field | Type | Null/blank | Notes |
|---|---|---:|---|
| `external_site_id` | CharField(64) | no | OULAD `id_site`. |
| `course_offering` | FK -> CourseOffering | no | `CASCADE`. |
| `activity_type` | CharField(64) | no | Preserved for feature engineering. |
| `week_from` | IntegerField | null/blank | |
| `week_to` | IntegerField | null/blank | |

**Constraints:**
- `UniqueConstraint(course_offering, external_site_id)` = `uniq_vle_material_offering_site`.
- `CheckConstraint(week_to >= week_from or either null)` = `chk_vle_material_week_range`.

### `academics.VLEInteraction`
| Field | Type | Null/blank | Notes |
|---|---|---:|---|
| `enrollment` | FK -> Enrollment | no | `CASCADE`. |
| `material` | FK -> VLEMaterial | no | `CASCADE`. |
| `interaction_date_days` | IntegerField | no | Relative day; **negative allowed**. |
| `sum_click` | PositiveIntegerField | no | >= 0. |

**Constraints:**
- `UniqueConstraint(enrollment, material, interaction_date_days)` = `uniq_vle_interaction_enroll_material_day`. This is the documented OULAD `studentVle` grain (student + site + date with `sum_click`). **Phase 1B.1 finding:** the raw CSV is not unique at this grain (2,195,960 duplicate rows, including 787,170 exact duplicates). **Phase 1B.2b resolution:** the importer aggregates the raw rows by this key and sums `sum_click`, including exact duplicate rows, producing 8,459,320 interaction rows. No source-row identifier was added and the constraint was not changed. See `docs/oulad_import.md` Section 8.
- `CheckConstraint(sum_click >= 0)` = `chk_vle_interaction_sum_click_non_negative`.

**Cross-table rule:** `clean()` enforces that `enrollment.course_offering_id == material.course_offering_id`.

## Indexes and rationale

Only non-redundant indexes are added (Django/PostgreSQL already index PKs and FKs as needed for constraints; explicit composite indexes are added for expected query patterns):

| Index | Table | Purpose |
|---|---|---|
| `idx_enroll_offering_sample` (`course_offering`, `is_in_analytic_sample`) | Enrollment | Filter analytic cohort per offering (day-28 filtering / reporting). |
| `idx_vle_enroll_day` (`enrollment`, `interaction_date_days`) | VLEInteraction | Time-window feature aggregation per enrollment (day-28 window). |
| `idx_vle_material_day` (`material`, `interaction_date_days`) | VLEInteraction | Material-level/activity aggregation over time windows. |

For the 8.46-million-row `VLEInteraction` table, Phase 1B.2b streams the raw CSV into a session-local staging table with client-side `COPY FROM STDIN`, validates and aggregates with set-based SQL, and inserts with one `INSERT ... SELECT`. It does not create Django model objects per row. The unique constraint is the final duplicate-key gate, and a single transaction plus a table lock protects the import. See `docs/oulad_import.md` Section 8.

## OULAD CSV-to-model mapping

| OULAD file (documented) | Key columns (documented) | Target model(s) | Notes |
|---|---|---|---|
| `courses.csv` | `code_module`, `code_presentation`, `module_presentation_length` | `Module`, `CourseOffering` | `Module.code` = `code_module`; `CourseOffering.presentation_code` = `code_presentation`; `duration_days` = `module_presentation_length`. |
| `studentInfo.csv` | `code_module`, `code_presentation`, `id_student`, `num_of_prev_attempts`, `studied_credits`, `final_result` | `Student`, `Enrollment` | Create `Student` with `external_student_id=id_student`, `data_source=OULAD`, `full_name` blank. Create `Enrollment` linking student + offering; store `final_result` as outcome label only. Demographic columns are not modeled for prediction use (privacy/fairness). |
| `studentRegistration.csv` | `code_module`, `code_presentation`, `id_student`, `date_registration`, `date_unregistration` | `Enrollment` | Updates/creates enrollment timing fields (`*_date_days`). Negative values are valid. |
| `assessments.csv` | `code_module`, `code_presentation`, `id_assessment`, `assessment_type`, `date`, `weight` | `Assessment` | `external_assessment_id=id_assessment`; `due_date_days=date`; `weight` as provided. |
| `studentAssessment.csv` | `id_assessment`, `id_student`, `date_submitted`, `is_banked`, `score` | `Submission` (+ lookup to `Enrollment`/`Assessment`) | Requires resolving student+module-presentation to an `Enrollment` and `id_assessment` to an `Assessment` in the same offering. |
| `vle.csv` | `id_site`, `code_module`, `code_presentation`, `activity_type`, `week_from`, `week_to` | `VLEMaterial` | `external_site_id=id_site`; activity type/week range preserved. |
| `studentVle.csv` | `code_module`, `code_presentation`, `id_student`, `id_site`, `date`, `sum_click` | `VLEInteraction` (+ lookups) | Imported in Phase 1B.2b. Resolved to `Enrollment` and `VLEMaterial` in the same offering, aggregated by enrollment/material/day, and `sum_click` summed. |

## Cross-table validation & bulk-import strategy

Database constraints enforce identity/uniqueness/range rules. Cross-table rules (submission/interaction must belong to the same course offering) are enforced in model `clean()` for interactive/admin/service-layer creates.

The implemented OULAD importers use these rules:

- The core importer validates referential consistency before inserting the six core files.
- The VLE importer stages `studentVle.csv` in PostgreSQL with client-side `COPY`, validates every module/presentation, enrollment and material reference with set-based SQL, and explicitly checks `enrollment.course_offering_id == material.course_offering_id` because raw SQL bypasses `Model.clean()`.
- Import order is Module/CourseOffering -> Student/Enrollment -> Assessment/VLEMaterial -> Submission/VLEInteraction.
- The VLE insert uses one transaction, an advisory transaction lock and a `SHARE ROW EXCLUSIVE` table lock. Existing keys/values are compared before writing; partial or conflicting state aborts without writing.
- DB unique/check constraints remain the final integrity gate. The VLE import does not use `ON CONFLICT DO NOTHING`, truncation or deletion.
- Raw row counts, duplicate statistics and total clicks are verified against the exploration profile and re-verified after aggregation and insertion.

## Migration / data-safety notes

- Initial academics migration: `academics/migrations/0001_initial.py` (created and applied in this phase).
- No destructive migrations were run; the existing development database was preserved.
- Automated tests run against a dedicated, isolated PostgreSQL cluster/role (see `scripts/setup_test_postgres.sh` and `student_prediction/test_settings.py`); they never touch the development database. SQLite is no longer used for the import tests.
