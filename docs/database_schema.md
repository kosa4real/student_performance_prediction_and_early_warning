# Database Schema (Phase 1A.2)

## Scope

This document describes the **academic database schema implemented in Django** for the OULAD-based student performance prediction project (Phase 1A.2). It covers the models in `academics` and their relationship to the existing `accounts.CustomUser`.

**Not included (future phases):** dataset import pipeline, feature engineering tables, prediction/alert models, dashboards, and REST API endpoints.

## Source basis (OULAD)

The schema is designed to support the official Open University Learning Analytics Dataset (OULAD) tables described in the dataset documentation:

- Kuzilek, J., Hlosta, M., Zdrahal, Z. (2017). *Open University Learning Analytics dataset*. Scientific Data. https://doi.org/10.1038/sdata.2017.171
- UCI Machine Learning Repository: Open University Learning Analytics dataset. https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset

**Important:** OULAD CSV files were **not downloaded or imported** in this phase. The mapping below is based on the published schema/documentation, not on inspection of local CSV files.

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
- `UniqueConstraint(enrollment, material, interaction_date_days)` = `uniq_vle_interaction_enroll_material_day`. This matches the documented OULAD `studentVle` grain (student + site + date with `sum_click`).
- `CheckConstraint(sum_click >= 0)` = `chk_vle_interaction_sum_click_non_negative`.

**Cross-table rule:** `clean()` enforces that `enrollment.course_offering_id == material.course_offering_id`.

## Indexes and rationale

Only non-redundant indexes are added (Django/PostgreSQL already index PKs and FKs as needed for constraints; explicit composite indexes are added for expected query patterns):

| Index | Table | Purpose |
|---|---|---|
| `idx_enroll_offering_sample` (`course_offering`, `is_in_analytic_sample`) | Enrollment | Filter analytic cohort per offering (day-28 filtering / reporting). |
| `idx_vle_enroll_day` (`enrollment`, `interaction_date_days`) | VLEInteraction | Time-window feature aggregation per enrollment (day-28 window). |
| `idx_vle_material_day` (`material`, `interaction_date_days`) | VLEInteraction | Material-level/activity aggregation over time windows. |

For the expected ~10M-row `studentVle` scale, bulk imports should use batched `COPY`/`bulk_create` and avoid per-row ORM validation; uniqueness can be enforced by the DB constraint during load.

## OULAD CSV-to-model mapping

| OULAD file (documented) | Key columns (documented) | Target model(s) | Notes |
|---|---|---|---|
| `courses.csv` | `code_module`, `code_presentation`, `module_presentation_length` | `Module`, `CourseOffering` | `Module.code` = `code_module`; `CourseOffering.presentation_code` = `code_presentation`; `duration_days` = `module_presentation_length`. |
| `studentInfo.csv` | `code_module`, `code_presentation`, `id_student`, `num_of_prev_attempts`, `studied_credits`, `final_result` | `Student`, `Enrollment` | Create `Student` with `external_student_id=id_student`, `data_source=OULAD`, `full_name` blank. Create `Enrollment` linking student + offering; store `final_result` as outcome label only. Demographic columns are not modeled for prediction use (privacy/fairness). |
| `studentRegistration.csv` | `code_module`, `code_presentation`, `id_student`, `date_registration`, `date_unregistration` | `Enrollment` | Updates/creates enrollment timing fields (`*_date_days`). Negative values are valid. |
| `assessments.csv` | `code_module`, `code_presentation`, `id_assessment`, `assessment_type`, `date`, `weight` | `Assessment` | `external_assessment_id=id_assessment`; `due_date_days=date`; `weight` as provided. |
| `studentAssessment.csv` | `id_assessment`, `id_student`, `date_submitted`, `is_banked`, `score` | `Submission` (+ lookup to `Enrollment`/`Assessment`) | Requires resolving student+module-presentation to an `Enrollment` and `id_assessment` to an `Assessment` in the same offering. |
| `vle.csv` | `id_site`, `code_module`, `code_presentation`, `activity_type`, `week_from`, `week_to` | `VLEMaterial` | `external_site_id=id_site`; activity type/week range preserved. |
| `studentVle.csv` | `code_module`, `code_presentation`, `id_student`, `id_site`, `date`, `sum_click` | `VLEInteraction` (+ lookups) | Resolve to `Enrollment` and `VLEMaterial` within same offering; store day/click sum. |

## Cross-table validation & bulk-import strategy

Database constraints enforce identity/uniqueness/range rules. Cross-table rules (submission/interaction must belong to the same course offering) are enforced in model `clean()` for interactive/admin/service-layer creates.

For future **bulk OULAD imports** (not implemented now):
- Validate referential consistency using set-based SQL joins/staging tables before insert (enrollment offering == assessment/material offering).
- Import in dependency order: Module/CourseOffering -> Student/Enrollment -> Assessment/VLEMaterial -> Submission/VLEInteraction.
- Use batched transactions and `COPY`/`bulk_create` (with `ignore_conflicts` only where safe) for VLE interactions.
- Rely on DB unique/check constraints as the final integrity gate; log rejected rows.
- Re-verify the `studentAssessment` and `studentVle` row grain against the actual CSVs before loading full data (no assumptions beyond documented schema).

## Migration / data-safety notes

- Initial academics migration: `academics/migrations/0001_initial.py` (created and applied in this phase).
- No destructive migrations were run; the existing development database was preserved.
- SQLite was used only for an isolated automated test run because the configured PostgreSQL dev user does not have `CREATEDB` permission for Django's default test-database creation. This does not modify the PostgreSQL dev database.
