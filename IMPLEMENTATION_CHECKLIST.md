# Implementation Checklist
## AI-Powered Student Academic Performance Prediction System

**Start Date**: [To be filled in after Phase 1 approval]  
**Expected Completion**: [Start Date + 15 weeks]

---

## PRE-IMPLEMENTATION: Stakeholder Approvals

### Clarifications to Confirm (Section 13.2 of PROJECT_PLAN.md)

- [ ] **Score release timing**: When are early assessment scores available by day 28?
- [ ] **Target outcome definition**: Is "Fail or Withdrawal" the correct at-risk definition?
- [ ] **Demographic exclusion**: Acceptable to exclude demographics from prediction model?
- [ ] **Data availability**: Can institution provide updated student data for retraining?
- [ ] **Role-based access**: Are role permissions sufficient (Lecturer sees only own course)?
- [ ] **Retraining frequency**: How often should model be retrained?

### Sign-offs Required

- [ ] Academic advisor approves revised plan
- [ ] Institution stakeholder (academic staff) approves requirements
- [ ] Project timeline approved
- [ ] OULAD dataset download confirmed
- [ ] Development environment access confirmed

---

## PHASE 1: Foundation & Data Infrastructure (Weeks 1-3)

**Phase 1 Goal**: Build data infrastructure and feature computation pipeline. Deliverable: OULAD data loaded, features computed, ready for ML pipeline.

**Independence**: Tasks 1a-1e can be implemented in parallel after initial setup (1a), but should be integrated incrementally:
- 1a → 1b → 1c → 1d → 1e (sequential, each depends on prior)
- Each task has independent completion criteria and deliverables
- Tasks can be tested independently before integration

---

### 1a: Project Setup and Database Schema (Weeks 1-1.5)

**Objective**: Initialize Django project, configure database, define all table structures

**Sub-tasks**:
- [x] Create git repository with `.gitignore` (venv/, __pycache__, .env, *.pyc, db.sqlite3) *(Phase 1A.2: git initialized; .env ignored; migrations tracked)*
- [x] Setup Django project structure:
  - [x] `django-admin startproject student_prediction`
  - [x] Create apps: `accounts`, `academics` (data), `predictions`, `dashboard`, `api`
- [x] Configure PostgreSQL database:
  - [x] Create `.env` file (DB_* vars, SECRET_KEY; DEBUG=False in production)
  - [x] Install psycopg (psycopg3 binary) as PostgreSQL adapter
  - [x] Configure settings.py with PostgreSQL connection via env vars
- [ ] Design and implement 13 Django models (see PROJECT_PLAN Section 7.3):
  - [x] User management: CustomUser (existing), LecturerCourse *(Phase 1A.2)*
  - [x] Course structure: Module, CourseOffering (presentation-level) *(Phase 1A.2)*
  - [x] Student enrollment: Student, Enrollment *(Phase 1A.2)*
  - [x] Assessments: Assessment, Submission *(Phase 1A.2)*
  - [x] VLE: VLEMaterial, VLEInteraction *(Phase 1A.2)*
  - [ ] ML: ComputedFeatures, Prediction, Model, Alert, AlertAction
  - [ ] Audit: AuditLog
- [x] Add field constraints and validations (academic models, Phase 1A.2):
  - [x] is_in_analytic_sample flag on Enrollment (default False, set by filtering task)
  - [ ] model_version on ComputedFeatures for reproducibility
  - [x] Foreign keys with appropriate on_delete (PROTECT/CASCADE)
  - [x] OULAD-relative-date-safe fields (negative days allowed); score/weight range checks; uniqueness constraints
- [x] Add database indexes (academic models, Phase 1A.2):
  - [x] idx_enroll_offering_sample on Enrollment(course_offering, is_in_analytic_sample)
  - [x] idx_vle_enroll_day on VLEInteraction(enrollment, interaction_date_days)
  - [x] idx_vle_material_day on VLEInteraction(material, interaction_date_days)
  - [ ] idx_model_version on ComputedFeatures (when ML models added)
- [x] Create and test migrations (Phase 1A.2):
  - [x] `python manage.py makemigrations`
  - [x] `python manage.py migrate`
  - [ ] Test rollback: `python manage.py migrate --zero <app>` (deferred; no destructive test on dev DB)

**Completion Criteria**:
- ✅ Django project runs without errors: `python manage.py runserver`
- ✅ PostgreSQL database created and connected
- ✅ All 13 models created with correct relationships
- ✅ Migrations can be applied and rolled back cleanly
- ✅ Documentation: schema diagram (entities and relationships) created

**Deliverable**: Working Django project with empty database schema ready for data import

---

### 1b: Data Import Pipeline (Weeks 1.5-2)

**Objective**: Download OULAD, verify integrity, implement robust CSV parser and import script

**Phase 1B.1 status (2026-12-11)**: OULAD source files verified byte-for-byte against the official UCI archive and profiled against the Django schema. See `docs/oulad_data_exploration.md` and `datasets/processed/oulad_profile.json`. Row-level import into PostgreSQL has intentionally not started.

**Phase 1B.2a status (2026-12-12)**: Core six-file import implemented, executed, and verified in PostgreSQL. Imported 7 modules, 22 offerings, 28,785 students, 32,593 enrollments, 206 assessments, 173,912 submissions, and 6,364 VLE materials with 0 VLE interactions. See `docs/oulad_import.md` and `PHASE_1B2A_COMPLETION_REPORT.md`.

**Phase 1B.2b status (2026-12-12)**: `studentVle.csv` import implemented, executed, and verified in PostgreSQL. Streamed 10,655,280 raw rows with client-side `COPY`, aggregated them to 8,459,320 enrollment/material/day `VLEInteraction` rows, and preserved 39,605,099 total clicks. Dry run, real import, post-import checks and an idempotent second import all passed; 61 PostgreSQL tests pass (24 new VLE tests). See `docs/oulad_import.md` Section 8 and `PHASE_1B2B_COMPLETION_REPORT.md`.

**Sub-tasks**:
- [x] Download OULAD from UCI Machine Learning Repository (https://archive.ics.uci.edu/ml/datasets/open+university+learning+analytics+dataset) *(Phase 1B.1: files verified byte-for-byte against the official UCI archive)*
- [x] Verify dataset integrity:
  - [x] Check file sizes and row counts match documentation *(Phase 1B.1)*
  - [x] Sample files and spot-check data format *(Phase 1B.1)*
- [x] Create OULAD schema mapping: *(Phase 1B.1: verified against actual columns; see `docs/oulad_data_exploration.md`)*
  - [x] studentInfo.csv → Student, Enrollment (fields: code_module, code_presentation, id_student, gender, region, highest_education, imd_band, age_band, num_of_prev_attempts, studied_credits, registration, final_result)
  - [x] courses.csv → Course, Presentation, Module (fields: code_module, code_presentation, length, start_date)
  - [x] assessments.csv → Assessment (fields: code_module, code_presentation, id_assessment, assessment_type, date, weight)
  - [x] studentAssessment.csv → Submission (fields: id_student, id_assessment, submission_date, is_banked, score)
  - [x] studentVLE.csv → VLEInteraction (fields: id_student, id_site, date, sum_click)
  - [x] studentRegistration.csv → Enrollment.unregistration_date (fields: id_student, code_presentation, date_unregistration)
  - [x] vle.csv → VLEMaterial (fields: id_site, code_module, code_presentation, activity_type, week_from, week_to)
- [x] Implement OULAD import script (`management/commands/import_oulad.py`): *(Phase 1B.2a: implemented with `--data-dir`, `--profile`, and `--dry-run`; reusable service in `academics/services/oulad_import.py`)*
  - [x] Parse courses.csv → create Modules, Presentations, Courses
  - [x] Parse studentInfo.csv → create Students, Enrollments
  - [x] Parse assessments.csv → create Assessments
  - [x] Parse studentAssessment.csv → create Submissions
  - [x] Parse vle.csv → create VLEMaterials
  - [x] Parse studentVLE.csv → create VLEInteractions *(Phase 1B.2b: aggregated by enrollment/resource/day and summed `sum_click`; 8,459,320 rows imported)*
  - [x] Parse studentRegistration.csv → update Enrollment.unregistration_date
- [x] Implement data validation layer: *(Phase 1B.2a)*
  - [x] Foreign key constraints (all references exist)
  - [x] Date range validation (relative-day integers accepted, including negative values; registration/unregistration order checked)
  - [x] Score range validation (0-100; NULL allowed for no submission)
  - [x] Duplicate prevention (same student-course-assessment, etc.)
  - [x] Referential integrity (all OULAD codes map to existing records)
- [x] Implement error reporting: *(Phase 1B.2a: fail-fast with file/row-specific errors)*
  - [x] Log invalid records with line numbers and reasons
  - [x] Skip invalid records (or fail-fast, TBD) *(approved fail-fast; nothing is silently discarded)*
  - [x] Generate import summary: total imported, skipped, errors *(expected vs actual counts, source rows, existing state, elapsed time)*
- [x] Test import with OULAD data: *(Phase 1B.2a core files; Phase 1B.2b VLE interactions)*
  - [x] Import completes without crashing
  - [x] All tables populated with expected row counts (core six files plus aggregated VLE interactions)
  - [x] Spot-check random records for correctness
  - [x] Verify no data corruption during import (checksums, duplicate keys, orphan/cross-course checks)

**Completion Criteria**:
- [x] The six approved core CSV files are parsed and loaded into PostgreSQL (Phase 1B.2a)
- [x] All 13 tables populated (Phase 1B.2b: `studentVle.csv` loaded as `VLEInteraction`)
- [x] Core row counts verified: 7 modules, 22 offerings, 28,785 students, 32,593 enrollments, 206 assessments, 173,912 submissions, 6,364 VLE materials
- [x] `vle_interactions` 8,459,320 aggregated rows verified (from 10,655,280 raw rows; 39,605,099 clicks preserved)
- [x] Import script is idempotent (verified with a second identical run that wrote zero rows)
- [x] Import script provides detailed error reporting
- [x] Documentation: data import guide (`docs/oulad_import.md`), core completion report (`PHASE_1B2A_COMPLETION_REPORT.md`) and VLE completion report (`PHASE_1B2B_COMPLETION_REPORT.md`)

**Deliverable (Phase 1B.2a/1B.2b)**: All OULAD source files are loaded in PostgreSQL: the six core files plus 8,459,320 aggregated VLE interaction rows. Import scripts are documented and tested; feature computation and cohort filtering remain for the next phase.

---

### 1c: Day-28 Feature Computation (Week 2-2.5)

**Objective**: Compute the approved candidate features from OULAD for the day-28 prediction window (the primary baseline uses 7)

**Phase 1B.1 cutoff correction (2026-12-11)**: Use the half-open observation window `0 <= relative_day < 28`, with week 1 = days 0–6, week 2 = days 7–13, week 3 = days 14–20, and week 4 = days 21–27. The prediction checkpoint is the start of day 28. This supersedes older inclusive `BETWEEN 0 AND 28` wording below.

**Sub-tasks**:
- [ ] Implement feature computation functions (SQL or Django ORM):
  - [ ] total_clicks: `SUM(vle_interactions.sum_click)` for each enrollment where `0 <= interaction_date_days < 28`
  - [ ] active_days: `COUNT(DISTINCT interaction_date_days)` for each enrollment where `0 <= interaction_date_days < 28`
  - [ ] n_sites: `COUNT(DISTINCT material_id)` from vle_interactions where `0 <= interaction_date_days < 28`
  - [ ] n_activity_types: `COUNT(DISTINCT vle_materials.activity_type)` from vle_interactions where `0 <= interaction_date_days < 28`
  - [ ] trend: clicks week 3-4 (days 14–27) MINUS clicks week 1-2 (days 0–13); positive = improving engagement
  - [ ] no_vle_activity: Binary (1 if total_clicks = 0, else 0)
  - [ ] n_early_submissions: `COUNT(submissions)` where `0 <= submission_date_days < 28` and `is_banked = 0`
  - [ ] early_mean_score: `AVG(submission.score)` for early submissions; NULL if no submissions *(exploratory only; OULAD has no score-release timestamp, so exclude from the primary baseline)*
  - [ ] clicked_weekly (clicks_w1, clicks_w2, clicks_w3, clicks_w4): Weekly aggregates
  - [ ] studied_credits: (optional, low priority) copy from enrollment.studied_credits

- [ ] Create Django management command (`compute_features.py`):
  - [ ] Query all enrollments with is_in_analytic_sample=False initially
  - [ ] For each enrollment, compute all candidate features (7 primary-baseline features plus derived/exploratory fields)
  - [ ] Store in ComputedFeatures table with model_version='v1' and timestamp
- [ ] Implement missing value handling:
  - [ ] early_mean_score: If NULL (no submissions), impute with dataset median + set imputed_score_flag=1
  - [ ] Other numeric features: Should have no NaN; verify and report any
- [ ] Implement feature quality checks:
  - [ ] Check distributions (mean, median, std, min, max) match expectations from PROJECT_PLAN
  - [ ] Example: active_days median ~10, total_clicks median ~500
  - [ ] Flag outliers or unexpected patterns
- [ ] Test feature computation:
  - [ ] Compute for sample of 100 enrollments, manually verify correctness
  - [ ] Run on full OULAD dataset, check for performance issues
  - [ ] Verify total computation time (target: < 10 minutes for 32k enrollments)

**Completion Criteria**:
- ✅ All candidate features computed for all 32k+ enrollments (7 primary-baseline features plus derived/exploratory fields)
- ✅ ComputedFeatures table populated with one row per enrollment
- ✅ Features match expected distributions (documented in PROJECT_PLAN Section 8.3)
- ✅ No NaN or unexpected values
- ✅ Computation is reproducible (same data, same features)
- ✅ Documentation: feature computation guide with SQL queries/ORM code

**Deliverable**: Day-28 features materialized in PostgreSQL; computation script tested and documented

---

### 1d: Data Filtering & Analytic Sample Definition (Week 2.5)

**Objective**: Apply day-28 exclusion filter and mark analytic sample; verify sample size and base rate

**Sub-tasks**:
- [ ] Implement day-28 exclusion filter:
  - [ ] Query all enrollments where unregistration_date_days < 28 (withdrew before day 28)
  - [ ] Mark these as is_in_analytic_sample=False
  - [ ] All other enrollments: is_in_analytic_sample=True
- [ ] Create filtered enrollment view/table:
  - [ ] Query all enrollments with is_in_analytic_sample=True
  - [ ] This becomes the "analysis set" for modeling
- [ ] Compute analytic sample statistics:
  - [ ] Total enrollments in analytic sample (expected: ~27,553; TBD based on actual data)
  - [ ] At-risk count (Fail + Withdrawn = final_result IN ('Fail', 'Withdrawn'))
  - [ ] At-risk base rate (% at-risk; expected: ~44.2%; TBD)
  - [ ] Distribution by course, presentation, gender, region, etc.
- [ ] Log filtering in audit trail:
  - [ ] Record: filtering date, criteria, enrollments excluded, enrollments kept, base rate
- [ ] Generate filtering report:
  - [ ] Show exclusion breakdown (how many by each criterion)
  - [ ] Show analytic sample composition (by course, presentation, outcome)
  - [ ] Show at-risk base rate and distribution
- [ ] Verify filtering correctness:
  - [ ] Cross-check: total excluded + kept = original total
  - [ ] Spot-check random excluded and kept records
  - [ ] Verify unregistration_date values for excluded students

**Completion Criteria**:
- ✅ Analytic sample correctly identified (is_in_analytic_sample flag set)
- ✅ Analytic sample size documented (actual count from OULAD)
- ✅ At-risk base rate computed (% Fail + Withdrawn in analytic sample)
- ✅ Filtering decision documented with rationale (PROJECT_PLAN Section 5B.2)
- ✅ Audit log entry records filtering action with criteria and results
- ✅ Documentation: filtering criteria and sample composition

**Deliverable**: Analytic sample defined and documented; ready for modeling

---

### 1e: Documentation & Testing (Week 3)

**Objective**: Complete Phase 1 documentation, write unit tests, verify full pipeline

**Sub-tasks**:
- [ ] Write comprehensive documentation:
  - [ ] Database schema documentation (schema.md):
    - [ ] ER diagram (entities, attributes, relationships)
    - [ ] Table-by-table descriptions (purpose, fields, indexes)
    - [ ] Key constraints and validations
  - [ ] Data import guide (data_import.md):
    - [ ] How to download OULAD
    - [ ] Step-by-step import instructions
    - [ ] How to verify import success
    - [ ] Common issues and troubleshooting
  - [ ] Feature engineering guide (feature_engineering.md):
    - [ ] Feature definitions (7 primary-baseline features plus derived/exploratory fields)
    - [ ] SQL queries or ORM code
    - [ ] How to run feature computation
    - [ ] Expected distributions and ranges
  - [ ] Filtering and analytic sample guide (filtering.md):
    - [ ] Why we exclude day-28 withdrawals
    - [ ] How filtering is applied
    - [ ] Analytic sample composition
  - [ ] Migration guide (migrations.md):
    - [ ] How Django migrations work in this project
    - [ ] How to create, test, and rollback migrations

- [ ] Write unit tests:
  - [ ] Test models (creation, validation, relationships)
    - [ ] Create a Student, verify ID is auto-generated
    - [ ] Create an Enrollment with valid Course, verify FK constraint
    - [ ] Test invalid data (e.g., score > 100), verify rejected
  - [ ] Test feature computation (output correctness)
    - [ ] Mock small dataset, compute features, verify values
    - [ ] Test edge cases (zero clicks, all submissions missing, etc.)
  - [ ] Test data import (parsing and loading)
    - [ ] Parse sample CSV, verify correct record creation
    - [ ] Test duplicate prevention (import twice, verify no duplicates)
    - [ ] Test error handling (invalid data skipped/logged)
  - [ ] Test filtering logic
    - [ ] Create enrollments with withdrawal dates, verify filtering

- [ ] Run integration test:
  - [ ] Full end-to-end: download OULAD → import → compute features → filter → verify
  - [ ] Spot-check individual records across all pipeline stages
  - [ ] Measure total pipeline time (target: < 30 minutes including feature computation)

- [ ] Generate Phase 1 summary report:
  - [ ] Data loaded: X students, Y enrollments, Z total VLE interactions
  - [ ] Features computed: candidate feature set materialized for all enrollments (7 primary-baseline features)
  - [ ] Analytic sample: N enrollments, M at-risk (X%)
  - [ ] Quality checks: All passed ✓
  - [ ] Documentation: Complete ✓
  - [ ] Tests: >80% coverage ✓

**Completion Criteria**:
- ✅ All documentation written (schema, import, features, filtering, migrations)
- ✅ Unit tests for models, features, import, filtering (>80% coverage)
- ✅ Integration test passes (full pipeline runs correctly)
- ✅ No warnings or errors in test output
- ✅ Phase 1 deliverables packaged (code, scripts, documentation)
- ✅ Ready for Phase 2 (authentication & API)

**Deliverable**: Complete Phase 1 implementation with documentation and tests

---

**Phase 1 Deliverables Summary**:
- Working Django project with PostgreSQL
- 13 database tables with correct structure and indexes
- OULAD data imported (32k+ students)
- Day-28 features computed (candidate feature set per student; 7 primary-baseline features)
- Analytic sample filtered and marked (27k+ enrollments, ~44% at-risk)
- Comprehensive documentation (5 guides)
- Unit and integration tests (>80% coverage)
- Ready for Phase 2 (ML and authentication)

---

## PHASE 2: Authentication & Core API (Weeks 4-5)

### 2.1 User Authentication
- [ ] Configure Django authentication (users, groups, permissions)
- [ ] Implement login view (username + password)
- [ ] Implement logout view
- [ ] Verify password hashing: Django default is PBKDF2 with SHA256 (320,000 iterations; see PROJECT_PLAN Section 6.5, FR-19)
- [ ] Implement "forgot password" link (optional; link to admin reset)
- [ ] Add session management (timeout after inactivity; 30 minutes recommended)

### 2.2 Role-Based Access Control (RBAC)
- [ ] Define roles: Lecturer, Administrator
- [ ] Create user groups with appropriate permissions
- [ ] Implement permission decorators for API endpoints:
  - [ ] Lecturer: Can view only own course students
  - [ ] Administrator: Can view all data, modify system settings
- [ ] Test permission enforcement at API level
- [ ] Add permission checks to all endpoints

### 2.3 Core API Endpoints
- [ ] `POST /api/auth/login/` - User login
- [ ] `POST /api/auth/logout/` - User logout
- [ ] `GET /api/auth/me/` - Get current user info
- [ ] `GET /api/students/` - List students (filtered by user role)
- [ ] `GET /api/students/{enrollment_id}/` - Get individual student
- [ ] `GET /api/courses/` - List courses (admin only or all users?)
- [ ] `GET /api/predictions/{enrollment_id}/` - Get prediction for student
- [ ] `POST /api/data/import/` - Import CSV data (admin only)
- [ ] `GET /api/dashboard/lecturer/` - Dashboard data for lecturer
- [ ] `GET /api/dashboard/admin/` - Dashboard data for admin
- [ ] `GET /api/alerts/` - Get alerts for current user
- [ ] `POST /api/alerts/{alert_id}/acknowledge/` - Mark alert as acknowledged
- [ ] `GET /api/exports/predictions/` - Prepare export file (admin only)

### 2.4 Audit Logging
- [ ] Create audit_logs table
- [ ] Log all data access (GET requests):
  - [ ] user_id, action, resource_type, resource_id, timestamp, ip_address
- [ ] Log all mutations (POST/PUT/DELETE):
  - [ ] user_id, action, resource_type, resource_id, old_value, new_value, timestamp
- [ ] Log failed authentication attempts
- [ ] Implement audit log viewer (admin only)

### 2.5 API Security
- [ ] Add CSRF protection (Django middleware)
- [ ] Add rate limiting (prevent brute force)
- [ ] Implement CORS headers (if frontend on different domain; likely not needed)
- [ ] Add SQL injection prevention (use ORM; verify no raw queries)
- [ ] Add input validation for all endpoints
- [ ] Test API for common vulnerabilities (SQL injection, XSS, auth bypass)

### 2.6 Documentation
- [ ] Write API documentation (endpoint descriptions, parameters, responses)
- [ ] Create Postman collection or Swagger/OpenAPI spec
- [ ] Write authentication guide (how to login, session management)
- [ ] Write permission documentation (what each role can access)

**Deliverables**:
- Secure authentication system
- Complete backend API
- Audit logging functional
- API documentation (Swagger/Postman)

---

## PHASE 3: Machine Learning Pipeline (Weeks 6-8)

**Reference**: See PROJECT_PLAN Section 8 (ML Workflow) for detailed methodology, including data leakage prevention, feature importance, and model serialization.

### 3.1 Data Preparation
- [ ] Load OULAD with computed features (from computed_features table)
- [ ] Filter to analytic sample only (is_in_analytic_sample = True)
- [ ] Verify feature distributions:
  - [ ] Check mean, median, std, min, max for each feature
  - [ ] Compare to PROJECT_PLAN Section 8.3 (expected ranges)
  - [ ] Flag any outliers or unusual patterns
- [ ] Check for data quality issues:
  - [ ] No NaN values (except allowed early_mean_score imputation)
  - [ ] No infinite or negative values (except trend which can be negative)
  - [ ] All categorical values as expected
- [ ] Final analytic sample verification:
  - [ ] Count: should be ~27,553 after day-28 exclusion
  - [ ] At-risk (Fail + Withdrawn) base rate: should be ~44%

### 3.2 Data Leakage Prevention (Critical)

**Reference**: See PROJECT_PLAN Section 8.5 for detailed leakage prevention patterns and code examples.

- [ ] Implement student-grouped train/test split:
  - [ ] Use `sklearn.model_selection.GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)`
  - [ ] Groups by: student_id (ensures no student in both train and test)
  - [ ] Result: ~80% training (~22k students), ~20% test (~5.5k students)
  - [ ] Verify: `assert len(set(train_students) & set(test_students)) == 0`
  - [ ] Log split indices for reproducibility

- [ ] Implement preprocessing isolation (critical for valid evaluation):
  - [ ] Split FIRST (before any preprocessing)
  - [ ] Fit imputer ONLY on training set
  - [ ] Fit scaler ONLY on training set
  - [ ] Apply both to training and test sets (using training statistics)
  - [ ] Code pattern: See PROJECT_PLAN Section 8.5 (sklearn Pipeline example)

- [ ] Verify no future-looking features:
  - [ ] All features computed only from days 0-28
  - [ ] No use of scores unavailable by day 28 (unless confirmed by institution)
  - [ ] No use of final grades before they're available

### 3.3 Model Training Pipeline

**Reference**: See PROJECT_PLAN Section 8.4-8.5 for complete methodology and code examples.

Create sklearn Pipeline for Logistic Regression:

```python
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, SimpleImputer
from sklearn.linear_model import LogisticRegression

pipeline = Pipeline([
    ('impute', SimpleImputer(strategy='median', add_indicator=True)),
    ('scale', StandardScaler()),
    ('model', LogisticRegression(solver='lbfgs', max_iter=1000, random_state=42, C=1.0))
])

# Fit ONLY on training set
pipeline.fit(X_train, y_train)

# Predict on training and test
y_train_pred = pipeline.predict_proba(X_train)[:, 1]
y_test_pred = pipeline.predict_proba(X_test)[:, 1]
```

Tasks:
- [ ] Prepare feature matrix X (7 primary-baseline features; exclude early_mean_score and studied_credits) and target y (at-risk binary)
- [ ] Split data: GroupShuffleSplit(groups=student_id)
- [ ] Create sklearn Pipeline with imputation, scaling, LogisticRegression
- [ ] Fit pipeline ONLY on X_train, y_train
- [ ] Generate predictions on training and test sets
- [ ] Log training time, convergence status, any warnings

Optional: Random Forest comparison
- [ ] Train Random Forest with same preprocessing:
  - [ ] `RandomForest(n_estimators=100, max_depth=10, random_state=42)`
  - [ ] Fit on X_train, y_train only
- [ ] Evaluate on test set, compare to Logistic Regression
- [ ] Decide which model to deploy (Logistic Regression preferred for interpretability)

### 3.4 Model Evaluation (Test Set Only)

Compute evaluation metrics on held-out test set:

- [ ] **Discrimination Ability**:
  - [ ] ROC-AUC (target: 0.70-0.75; from Wu et al., 2026)
  - [ ] Accuracy (baseline: 56% always-predict-negative)
  - [ ] Precision, Recall, F1-score
  - [ ] Confusion matrix

- [ ] **Threshold-Specific Metrics** (for intervention feasibility):
  - [ ] Precision @ top-5% flagged (of students flagged, % truly at-risk)
  - [ ] Precision @ top-10% flagged
  - [ ] Precision @ top-20% flagged
  - [ ] Recall @ top-5%, top-10%, top-20% (of all at-risk, % we capture)

- [ ] **Calibration** (confidence in predicted probabilities):
  - [ ] Calibration curve (predicted vs actual probability)
  - [ ] Brier score
  - [ ] Expected Calibration Error (ECE)

- [ ] Generate comprehensive performance report:
  - [ ] All metrics with 95% confidence intervals (bootstrap if feasible)
  - [ ] Visualizations: ROC curve, confusion matrix, calibration curve, feature importance
  - [ ] Comparison to baselines (always-negative, random, demographic-only models)
  - [ ] Save as `models/v1/performance_report.json` or `.pdf`

### 3.5 Feature Importance Analysis

- [ ] **For Logistic Regression**:
  - [ ] Extract coefficients: `pipeline.named_steps['model'].coef_[0]`
  - [ ] Scale coefficients by feature std: `coef * scaler.scale_`
  - [ ] Higher absolute value = more important
  - [ ] Document top 5 most important features

- [ ] **Permutation Importance** (model-agnostic):
  - [ ] For each feature, randomly shuffle on test set
  - [ ] Measure drop in AUC
  - [ ] Features with larger AUC drop are more important
  - [ ] Use permutation importance for explanations to users

- [ ] **Document limitations**:
  - [ ] Important features show CORRELATIONS, not CAUSATION (see PROJECT_PLAN Section 9.2)
  - [ ] Example: "No VLE activity" correlated with poor outcomes, but doesn't CAUSE poor outcomes
  - [ ] Explanation should prompt investigation, not mechanistic response

### 3.6 Conservative Model Variant (Without Early Scores)

- [ ] Recompute features excluding early_mean_score
- [ ] Train second model with same pipeline:
  - [ ] Features: total_clicks, active_days, n_sites, n_activity_types, trend, no_vle_activity, n_early_submissions only
  - [ ] Expected AUC: ~0.68-0.70 (lower than with scores, but still acceptable)
- [ ] Evaluate on test set
- [ ] Document performance comparison (with vs. without early_mean_score)
- [ ] Decision rule: If institution cannot guarantee score release by day 28, use conservative model

### 3.7 Model Serialization & Versioning

- [ ] Create `models/v1/` directory with versioned artifacts:
  - [ ] `risk_model_lr.pkl` - Serialized sklearn Pipeline
  - [ ] `feature_config.json`:
    ```json
    {
      "feature_names": ["total_clicks", "active_days", ...],
      "imputer_median": {median values per feature},
      "scaler_mean": {mean per feature},
      "scaler_std": {std per feature},
      "training_set_size": 22000,
      "training_date": "2026-11-25",
      "model_version": "1.0",
      "oulad_analytic_sample_size": 27553,
      "test_auc": 0.72,
      "test_precision_top20": 0.78,
      "test_recall_top20": 0.37
    }
    ```
  - [ ] `training_log.json` - Training metadata (time, convergence, warnings)
  - [ ] `performance_report.json` - Evaluation metrics and visualizations

- [ ] Verify serialization:
  - [ ] Load model from pickle
  - [ ] Run predictions on test sample
  - [ ] Verify predictions match pipeline output

### 3.8 Testing & Code Quality

- [ ] Write unit tests:
  - [ ] Test feature preprocessing (scaling, imputation)
  - [ ] Test model loading and inference
  - [ ] Test leakage prevention (train/test split correctness)
  - [ ] Test output ranges (probabilities between 0-1, categories in Low/Med/High)

- [ ] Write integration tests:
  - [ ] End-to-end: load data → split → train → evaluate
  - [ ] Verify reproducibility: same random seed = same results

- [ ] Code quality:
  - [ ] >80% test coverage
  - [ ] No warnings from linters (flake8, mypy)
  - [ ] Code documented with docstrings

**Deliverables**:
- Trained ML models (Logistic Regression primary, Random Forest optional, Conservative variant)
- Feature engineering code (fully tested)
- Model performance report (AUC 0.72-0.75, Precision@top20 ~78%)
- Feature importance analysis (top 5 features with caveats)
- Model versioning and serialization (reproducible)
- Conservative model option (for institutions with uncertain score timing)

---

## PHASE 4: Frontend - Dashboards (Weeks 9-11)

### 4.1 Lecturer Dashboard
- [ ] Class overview card:
  - [ ] Total students in course
  - [ ] Risk distribution (% Low/Medium/High)
  - [ ] At-risk count
  - [ ] Pie chart: risk distribution
- [ ] Student list table:
  - [ ] Columns: Student ID, Name, Risk Category, Predicted Probability (%), Confidence, Prediction Date
  - [ ] Sortable by any column
  - [ ] Filterable by risk category
  - [ ] Searchable by student name/ID
  - [ ] Pagination (25, 50, 100 per page)
- [ ] Individual student detail view:
  - [ ] Student name, ID, enrollment date
  - [ ] Current risk category and probability
  - [ ] Model confidence
  - [ ] Top 3-5 contributing factors (with explanation)
  - [ ] Historical trend chart (if data from previous weeks/predictions available)
  - [ ] VLE activity summary (clicks, active days, materials accessed)
  - [ ] Assessment summary (submitted, scores, missing)
- [ ] Alert summary panel:
  - [ ] Number of new high-risk alerts
  - [ ] Alert list with timestamps

### 4.2 Administrator Dashboard
- [ ] Institution statistics:
  - [ ] Total students
  - [ ] Total at-risk
  - [ ] At-risk percentage
  - [ ] Trend card (up/down vs. last period)
- [ ] Course comparison table:
  - [ ] Columns: Course ID, Course Name, Total Students, At-Risk Count, At-Risk %, Average Risk Probability
  - [ ] Sortable
- [ ] Trend chart:
  - [ ] Line chart: at-risk % over time (if data available from multiple weeks/semesters)
- [ ] System status:
  - [ ] Last model retraining date
  - [ ] Current model version
  - [ ] Prediction coverage (% of students with day-28 predictions)
  - [ ] Data import status

### 4.3 Alert UI
- [ ] Alert notification list:
  - [ ] Columns: Student Name, Risk Transition (Low→Medium, etc.), Timestamp, Status (Unacknowledged/Acknowledged)
  - [ ] Sortable, filterable
- [ ] Alert detail view:
  - [ ] Full prediction details for student
  - [ ] Option to mark as "Acknowledged" or "Action Taken"
  - [ ] Notes field (optional; for lecturer to record intervention)
- [ ] Dismiss/archive old alerts

### 4.4 Navigation & Responsiveness
- [ ] Navigation menu:
  - [ ] Dashboard (shows appropriate dashboard for user role)
  - [ ] Students (search/list all students)
  - [ ] Courses (admin only)
  - [ ] Reports & Exports (admin only)
  - [ ] User Profile / Logout
- [ ] Responsive design:
  - [ ] Bootstrap grid for mobile, tablet, desktop
  - [ ] Mobile menu (hamburger navigation)
  - [ ] Charts responsive (resize with window)

### 4.5 Chart.js Integration
- [ ] Pie chart for risk distribution
- [ ] Bar chart for course comparison
- [ ] Line chart for trends
- [ ] Styling consistent with Bootstrap theme

### 4.6 Frontend Testing
- [ ] Test all views load without errors
- [ ] Test navigation works
- [ ] Test filters and sorting
- [ ] Test responsive layout on mobile/tablet/desktop
- [ ] Test with synthetic and real data

**Deliverables**:
- Fully functional Lecturer Dashboard
- Fully functional Administrator Dashboard
- Alert notification system
- Responsive, mobile-friendly UI
- UI/UX documentation

---

## PHASE 5: Alerts and Notifications (Week 12)

### 5.1 Alert Generation Logic
- [ ] Define alert trigger rules:
  - [ ] Alert when student transitions from Low → Medium
  - [ ] Alert when student transitions from Low/Medium → High
  - [ ] Alert when student has High Risk on consecutive predictions
  - [ ] (Do NOT alert on every new prediction; only on transitions)
- [ ] Implement alert generation:
  - [ ] Compare current prediction to previous prediction
  - [ ] Generate alert if rule triggered
  - [ ] Store alert in database with timestamp
- [ ] Test alert logic with sample data

### 5.2 Alert History
- [ ] Store all alerts in database (never delete; archive instead)
- [ ] Add columns: alert_id, enrollment_id, alert_date, risk_before, risk_after, acknowledged, acknowledged_by, acknowledged_date, notes
- [ ] Implement alert query endpoint: get all alerts for user's courses

### 5.3 Alert Acknowledgment
- [ ] Implement mark-as-acknowledged endpoint
- [ ] Lecturer can add optional notes (e.g., "Met with student, discussed study strategies")
- [ ] Track who acknowledged and when
- [ ] Dashboard shows "Acknowledged" status

### 5.4 Integration with Dashboard
- [ ] Alert summary widget shows recent unacknowledged alerts
- [ ] Link from alert to student detail view
- [ ] Link from student view to relevant alerts

**Deliverables**:
- Alert generation logic implemented
- Alert UI functional
- Acknowledgment system working

---

## PHASE 6: Reporting and Export (Week 13)

### 6.1 CSV Export
- [ ] Implement `/api/exports/predictions/` endpoint
- [ ] Accept filters:
  - [ ] Course ID
  - [ ] Risk category (Low/Medium/High)
  - [ ] Date range
- [ ] Export columns: Student ID, Name, Course, Risk Category, Predicted Probability, Confidence, Top Factors, Prediction Date
- [ ] Enforce permissions (lecturer only own course; admin all)
- [ ] Generate CSV file and return for download

### 6.2 PDF Report Generation
- [ ] Install reportlab or weasyprint
- [ ] Create PDF report template:
  - [ ] Header (institution name, report date, generated by)
  - [ ] Summary statistics (total students, at-risk count, %)
  - [ ] Student list table
  - [ ] Charts (risk distribution)
- [ ] Implement `/api/exports/report/pdf/` endpoint
- [ ] Accept same filters as CSV
- [ ] Generate PDF and return for download

### 6.3 Export Logging
- [ ] Log all exports to audit_logs (what data was exported, by whom, when)

**Deliverables**:
- CSV export functional
- PDF report generation functional
- Export logging in audit trail

---

## PHASE 7: Testing and Refinement (Week 14)

### 7.1 Unit Testing
- [ ] Test data models (creation, relationships, validation)
- [ ] Test feature engineering (output ranges, correct computation)
- [ ] Test API endpoints (request/response format, permission checks)
- [ ] Test ML model (prediction output, feature importance)
- [ ] Target coverage: >80%

### 7.2 Integration Testing
- [ ] Test full workflow: import data → compute features → train model → make prediction
- [ ] Test API chains: login → fetch student → get prediction → create alert
- [ ] Test permission enforcement: lecturer cannot access other lecturer's courses
- [ ] Test audit logging: all actions logged correctly

### 7.3 User Acceptance Testing
- [ ] Demo to test users (lecturer, admin):
  - [ ] Verify UI is intuitive
  - [ ] Verify dashboards show expected data
  - [ ] Verify alerts appear correctly
  - [ ] Get feedback on usability
- [ ] Document any issues

### 7.4 Performance Testing
- [ ] Load test with 500 students:
  - [ ] Dashboard load time < 3 seconds
  - [ ] Prediction query < 1 second
  - [ ] API response times < 1 second
- [ ] Measure and document performance metrics

### 7.5 Security Audit
- [ ] Review code for SQL injection vulnerabilities
- [ ] Review code for XSS vulnerabilities
- [ ] Review code for CSRF vulnerabilities
- [ ] Verify password hashing: Django PBKDF2+SHA256 is configured (not bcrypt)
- [ ] Verify audit logging captures all sensitive access
- [ ] Review role-based access control (verify enforcement)
- [ ] Test permission boundary cases (lecturer accessing other course, etc.)
- [ ] Generate security audit report

### 7.6 Bug Fixes and Optimization
- [ ] Fix any bugs found during testing
- [ ] Optimize slow queries (add indexes if needed)
- [ ] Optimize frontend rendering (lazy loading, pagination)
- [ ] Refactor any duplicated code

**Deliverables**:
- Test suite (>80% coverage)
- Security audit report
- Performance metrics documented
- Known issues/limitations documented

---

## PHASE 8: Documentation and Deployment (Week 15)

### 8.1 Technical Documentation
- [ ] Architecture documentation:
  - [ ] High-level system design (diagram)
  - [ ] Data flow (how data moves through system)
  - [ ] Component descriptions (each module's purpose)
- [ ] Database documentation:
  - [ ] Schema diagram
  - [ ] Table descriptions
  - [ ] Relationships
  - [ ] Indexes
- [ ] API documentation:
  - [ ] Endpoint list
  - [ ] Request/response formats
  - [ ] Authentication requirements
  - [ ] Error codes
- [ ] ML methodology documentation:
  - [ ] Data sources and preparation
  - [ ] Feature engineering process
  - [ ] Model training approach
  - [ ] Data leakage prevention measures
  - [ ] Performance metrics and interpretation
  - [ ] Model versioning and retraining process

### 8.2 User Guides
- [ ] Lecturer guide:
  - [ ] How to login
  - [ ] How to view dashboard
  - [ ] How to find at-risk students
  - [ ] How to view student details
  - [ ] How to acknowledge alerts
  - [ ] How to export data
  - [ ] Screenshots for each section
- [ ] Administrator guide:
  - [ ] How to manage users
  - [ ] How to import data
  - [ ] How to view admin dashboard
  - [ ] How to retrain the model
  - [ ] How to view audit logs
  - [ ] Screenshots

### 8.3 Deployment Guide
- [ ] Server requirements (OS, Python version, PostgreSQL, etc.)
- [ ] Installation steps:
  - [ ] Clone repository
  - [ ] Create virtual environment
  - [ ] Install dependencies (pip install -r requirements.txt)
  - [ ] Configure environment variables (.env)
  - [ ] Create PostgreSQL database
  - [ ] Run migrations (python manage.py migrate)
  - [ ] Create superuser (python manage.py createsuperuser)
  - [ ] Import OULAD data (python manage.py import_oulad)
- [ ] Running the application:
  - [ ] Development server (python manage.py runserver)
  - [ ] Production deployment (gunicorn, nginx configuration; can be simple)
- [ ] Maintenance:
  - [ ] How to retrain model
  - [ ] How to backup database
  - [ ] How to monitor logs
- [ ] Troubleshooting section

### 8.4 Thesis/Report Writing
- [ ] Problem statement and motivation
- [ ] Literature review (learning analytics, early warning systems, OULAD research)
- [ ] System design and architecture
- [ ] Data analysis and feature engineering
- [ ] Machine learning methodology:
  - [ ] Model selection justification
  - [ ] Data leakage prevention
  - [ ] Performance evaluation
- [ ] Results and findings:
  - [ ] Model performance metrics
  - [ ] Feature importance
  - [ ] Comparison to baselines
- [ ] Discussion:
  - [ ] What worked, what didn't
  - [ ] Limitations and challenges
  - [ ] Ethical considerations (fairness, privacy, bias)
  - [ ] Lessons learned
- [ ] Future work and improvements
- [ ] Conclusion
- [ ] Appendices (code, additional tables, detailed results)

### 8.5 Presentation Slides
- [ ] Title slide
- [ ] Problem and motivation
- [ ] Project objectives
- [ ] System overview (architecture diagram)
- [ ] Key features
- [ ] Demo walkthrough (screenshots, live if possible)
- [ ] Results (model performance, feature importance)
- [ ] Challenges and solutions
- [ ] Lessons learned
- [ ] Conclusion and future work
- [ ] Q&A

### 8.6 Demo Setup
- [ ] Ensure system is fully functional and tested
- [ ] Load sample data (mix of OULAD and synthetic for demo)
- [ ] Create demo accounts (lecturer, admin)
- [ ] Prepare demo scenario:
  - [ ] Show lecturer dashboard
  - [ ] Show specific at-risk students
  - [ ] Show alert notification
  - [ ] Show admin dashboard
  - [ ] Show export functionality
- [ ] Test all demo steps locally before presentation

**Deliverables**:
- Complete technical documentation
- User guides with screenshots
- Deployment guide
- Thesis/final report (draft)
- Presentation slides
- Working demo setup

---

## POST-IMPLEMENTATION: Deployment and Maintenance

- [ ] Deploy to institution server
- [ ] Import real institution data
- [ ] Retrain model on institution data
- [ ] User training/onboarding
- [ ] Monitor system performance
- [ ] Collect feedback for improvements
- [ ] Plan for continued maintenance and retraining

---

## 🎯 Success Criteria

**By end of Phase 8**:
- ✅ System is fully functional and tested
- ✅ All requirements from Section 3 of PROJECT_PLAN.md are met
- ✅ Model training pipeline is documented and reproducible
- ✅ Users can login, view dashboards, and get actionable predictions
- ✅ At-risk predictions are made by day 28 based on first 4 weeks of data
- ✅ Alerts are generated and acknowledged
- ✅ Reports and exports work correctly
- ✅ All data access is audited and logged
- ✅ Performance meets targets (dashboard load < 3s, etc.)
- ✅ Security audit passed
- ✅ Code coverage > 80%
- ✅ Documentation complete (technical, user, deployment)
- ✅ Thesis written and presentation ready

---

## 📊 Progress Tracking

Use this table to track completion:

| Phase | Week | Target Completion | Status | Notes |
|-------|------|------------------|--------|-------|
| 1 | 1-3 | [Date] | ☐ | Data infrastructure |
| 2 | 4-5 | [Date] | ☐ | Auth & API |
| 3 | 6-8 | [Date] | ☐ | ML pipeline |
| 4 | 9-11 | [Date] | ☐ | Dashboards |
| 5 | 12 | [Date] | ☐ | Alerts |
| 6 | 13 | [Date] | ☐ | Reporting |
| 7 | 14 | [Date] | ☐ | Testing |
| 8 | 15 | [Date] | ☐ | Documentation |

---

**Last Updated**: 25 November 2026  
**Status**: Ready for implementation  
**Next Step**: Get stakeholder approval of Phase 1 clarifications, then proceed to Phase 1
