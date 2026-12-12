# AI-Powered Student Academic Performance Prediction and Early-Warning System
## Bachelor's Final-Year Project Planning Document
## REVISED - PHASE 1 REVIEW INCORPORATING OULAD ANALYSIS

---

## EXECUTIVE SUMMARY: KEY REVISIONS

This revised plan reflects technical review of:
1. **The actual OULAD dataset structure** and available outcome variables
2. **Recent peer-reviewed research** on OULAD-based early warning systems (Wu et al., 2026; Frontiers in Education)
3. **Practical constraints** on data leakage, model generalization, and temporal validity
4. **Realistic feature availability** and prediction targets

### Major changes from initial plan:

- ✅ **Prediction target clarified**: Binary classification of "Fail or Withdrawal" (at-risk) vs. "Pass or Distinction" (not at-risk)
- ✅ **Dataset strategy split**: OULAD used exclusively for ML training/validation; synthetic data for UI/demo only (never mixed)
- ✅ **Feature engineering grounded in real OULAD structure** (not invented fields)
- ✅ **Prediction window fixed at Day 28** (end of week 4) with strict data-availability controls
- ✅ **Model evaluation emphasizes precision/recall at operational thresholds** (how many at-risk students are caught), not just aggregate accuracy
- ✅ **Architecture simplified**: Single Django app + PostgreSQL + Scikit-learn only (no Celery, JWT, or Docker required)
- ✅ **Security hardened**: Role-based access control, audit logging, NO demographic profiling in prediction model
- ✅ **Data leakage prevented**: Student-grouped train/test splits, day-28 prediction window enforcement

---

## 1. PROBLEM STATEMENT

Educational institutions face a critical problem: identifying students at risk of poor academic outcomes early enough to intervene effectively. Currently, most institutions use reactive measures—students are only flagged after failing exams or assignments. By this time, intervention may be too late.

### Why It Matters
- **For Students**: Early identification enables timely support before failure occurs
- **For Lecturers**: Data-driven insights to target support efforts
- **For Administrators**: Resource planning and improved retention rates

### Current Gaps
Existing systems typically:
- Monitor performance only after grades are recorded (reactive)
- Lack predictive analytics with early warning capability
- Require manual analysis of attendance and assessment data
- Don't provide actionable early-warning notifications with time to act

### This System's Scope
Predict academic risk from student behavior in the **first four weeks** of a course. This timing allows:
- Enough behavioral signal to accumulate (VLE activity, early submissions)
- Time for intervention (tutoring, academic support) to impact outcomes
- Early identification before dropout/failure becomes inevitable

---

## 2. PROJECT OBJECTIVES

### Primary Objective
Predict which students are at risk of failure or withdrawal **by the end of week 4**, enabling targeted, timely intervention.

### Secondary Objectives
1. **Automated Analysis**: Reduce manual effort in identifying at-risk students
2. **Data Integration**: Consolidate attendance, assignment, and assessment data into a unified platform
3. **Actionable Insights**: Provide lecturers with clear, interpretable risk classifications and contributing factors
4. **Decision Support**: Enable evidence-based intervention decisions through dashboards and reports
5. **Scalability**: Handle typical university class sizes (50-500 students)
6. **Fairness and Privacy**: Minimize demographic profiling while maintaining predictive utility

---

## 3. FUNCTIONAL REQUIREMENTS

### 3.1 Data Management
- **FR-1**: System shall accept student academic records in OULAD-compatible CSV format (studentInfo, assessments, studentAssessment, studentVLE, studentRegistration, courses, vle)
- **FR-2**: System shall store records with relationships: students, courses, enrollments, assessments, submissions, vle_interactions, predictions, alerts, audit_logs
- **FR-3**: System shall support bulk import of CSV files with format validation and clear error reporting
- **FR-4**: System shall maintain data integrity: validate foreign keys, prevent duplicate enrollments, track import timestamps
- **FR-5**: System shall distinguish between real and synthetic data; mark synthetic records; prevent accidental mixing in model evaluation
- **FR-6**: System shall exclude students who unregistered before day 28 from prediction (their outcome already determined)

### 3.2 Prediction and Analysis
- **FR-7**: System shall compute **binary risk prediction**: "Fail or Withdrawal" (at-risk=1) vs. "Pass or Distinction" (at-risk=0)
- **FR-8**: System shall output predicted probability of at-risk outcome (0-1 scale)
- **FR-9**: System shall classify into risk categories based on predicted probability: 
  - Low Risk: 0-33%
  - Medium Risk: 34-66%
  - High Risk: 67-100%
- **FR-10**: System shall provide top 3-5 contributing factors for each prediction (e.g., "Low week-4 activity", "Zero early submissions")
- **FR-11**: System shall make predictions at **Day 28** (end of fourth week) using only information available up to that point
- **FR-12**: System shall use only behavioral and academic features; shall NOT use demographic data (gender, age, socioeconomic status) in prediction model

### 3.3 User Interfaces and Dashboards
- **FR-13**: System shall provide a **Lecturer Dashboard** showing:
  - Class overview: total students, risk distribution (% Low/Med/High), at-risk count
  - Sortable list of all enrolled students with: name, risk category, predicted probability, confidence, prediction date
  - Individual student detail view: current risk, day-28 prediction data, top 3 contributing factors, historical trends
  - Alert summary: number of new high-risk alerts for the lecturer's courses
  
- **FR-14**: System shall provide an **Administrator Dashboard** showing:
  - Institution-wide statistics: total students, at-risk count, at-risk %, high-risk student list
  - Course comparison: average risk scores, at-risk % by course, year-over-year trends
  - System status: last model retraining date, model version, prediction coverage (% of students with day-28 predictions)

- **FR-15**: System shall provide an **Alert System** that:
  - Displays notifications when students transition to High Risk (day 28 or after)
  - Allows lecturers to mark alerts as acknowledged or acted-upon
  - Tracks alert history with timestamps and outcomes

### 3.4 Reporting and Export
- **FR-16**: System shall generate printable/downloadable risk reports with student lists filtered by course, risk category, or date range
- **FR-17**: System shall export prediction data as CSV for external analysis (administrators only)
- **FR-18**: System shall provide audit logs showing: who accessed which student records, when, and for what purpose

### 3.5 Authentication and Authorization
- **FR-19**: System shall require login with username and password (hashed using Django's default PBKDF2+SHA256)
- **FR-20**: System shall enforce role-based access control:
  - **Lecturer**: View only their own course students; cannot modify predictions; can mark alerts
  - **Administrator**: View all students, all courses, system settings; can retrain models, configure thresholds, manage users
- **FR-21**: System shall audit access: log all data access with timestamp, user, and resource accessed

---

## 4. NON-FUNCTIONAL REQUIREMENTS

### 4.1 Performance
- **NFR-1**: Dashboard pages shall load within 3 seconds for class sizes < 500 students
- **NFR-2**: Prediction computation shall complete within 10 seconds for 500 students
- **NFR-3**: The system shall handle 5-10 concurrent users without noticeable degradation

### 4.2 Reliability
- **NFR-4**: System uptime target: 99% during institution operating hours (not strict; monitor and report actual uptime)
- **NFR-5**: The system shall validate all input data; reject invalid records with clear error messages
- **NFR-6**: The system shall maintain transaction integrity when updating predictions or student records

### 4.3 Usability
- **NFR-7**: Interface shall be intuitive for academic staff; minimal training required (< 1 hour)
- **NFR-8**: Dashboard layouts shall be responsive on desktop and tablet devices
- **NFR-9**: All predictions shall be presented with clear risk categories, confidence levels, and explanation of contributing factors

### 4.4 Security and Privacy
- **NFR-10**: Passwords shall be hashed using Django's default algorithm (PBKDF2 with SHA256, 320,000 iterations; bcrypt available as option)
- **NFR-11**: The system shall NOT collect or use demographic data (gender, age, socioeconomic status) in prediction scoring models
- **NFR-12**: Database access shall be restricted by role; lecturers see only their courses; full audit trails maintained
- **NFR-13**: System shall maintain audit logs of all data access (who, what, when)
- **NFR-14**: Student records shall be treated as sensitive data

### 4.5 Maintainability
- **NFR-15**: Code shall follow PEP 8 standards (Python) and best practices (JavaScript/HTML/CSS)
- **NFR-16**: System shall include documentation: ML methodology, data flow, deployment guide, user manual
- **NFR-17**: Model performance and feature importance shall be logged and reported with each prediction batch

### 4.6 Accuracy and Fairness (NOT guaranteed)
- **NFR-18**: The system shall **NOT** promise specific accuracy levels. Actual performance depends on:
  - Data quality and completeness at target institution
  - Similarity of target institution to OULAD (UK Open University context)
  - Consistency of grading definitions and assessment timing
- **NFR-19**: Model shall be evaluated separately for each institution/course before deployment
- **NFR-20**: Subgroup performance (by course, cohort) shall be audited; disparities shall be documented and explained

---

## 5. USER ROLES AND RESPONSIBILITIES

### 5.1 Lecturer
**Who**: Academic staff teaching one or more courses

**Responsibilities**:
- Review their students' risk profiles at day 28
- Identify at-risk students requiring intervention
- Mark alerts as acknowledged or acted-upon
- Track intervention outcomes

**System Permissions**:
- View: Own course students only
- Cannot: Modify predictions, retrain models, or access other courses

**Key Use Cases**:
- "Show me all high-risk students in my Data Science course"
- "What is causing Alice's risk score to be high?"
- "I've met with Bob; mark this alert as acted-upon"

### 5.2 Administrator
**Who**: Educational institution staff (registrars, academic deans, data analysts)

**Responsibilities**:
- Manage system users and permissions
- Import student data and course information
- Monitor institution-wide performance trends
- Retrain the ML model with new data
- Configure prediction thresholds and risk categories

**System Permissions**:
- View: All students, all courses, institution-wide reports
- Can: Update user accounts, retrain models, configure system settings

**Key Use Cases**:
- "Which courses have the highest risk concentrations?"
- "Compare risk trends across the past three semesters"
- "Export a report of all high-risk students for intervention planning"

---

## 5B. OULAD DATASET STRUCTURE AND FEATURE MAPPING (NEW SECTION)

This section documents the actual OULAD dataset structure to guide feature engineering and prevent inventing nonexistent fields.

### 5B.1 OULAD Data Tables Overview

The OULAD consists of 7 linked CSV tables covering 2013-2014 presentations:

| Table | Rows | Purpose |
|-------|------|---------|
| **courses.csv** | 22 | 7 modules × 2 presentations per year |
| **studentInfo.csv** | 32,593 | Student demographics, prior education, **final outcome (target)** |
| **studentRegistration.csv** | 32,593 | Registration and unregistration dates |
| **assessments.csv** | 206 | Assessment definitions (Tutor Marked, Computer Marked, Exam) |
| **studentAssessment.csv** | 173,912 | Individual submission records and scores |
| **studentVLE.csv** | 10,655,280 | Daily VLE click logs (virtual learning environment interactions) |
| **vle.csv** | 6,364 | VLE material definitions (pages, PDFs, quizzes, forums) |

**Total coverage**: 32,593 enrollments, 8.46 million aggregated VLE interactions (from 10.66 million raw rows), 173k+ assessments, fully anonymized, CC-BY 4.0 license

**Phase 1B.2a verified import status (2026-12-12):** The six core files
(`courses`, `studentInfo`, `studentRegistration`, `assessments`,
`studentAssessment`, `vle`) are imported into PostgreSQL with verified counts of
7 modules, 22 offerings, 28,785 students, 32,593 enrollments, 206 assessments,
173,912 submissions, and 6,364 VLE materials. See `docs/oulad_import.md` and
`PHASE_1B2A_COMPLETION_REPORT.md`.

**Phase 1B.2b verified import status (2026-12-12):** `studentVle.csv` is imported
as 8,459,320 aggregated `VLEInteraction` rows (10,655,280 raw rows grouped by
enrollment/material/day, with exact duplicates summed). All 39,605,099 clicks
were preserved, the first-four-week window (`0 <= day < 28`) contains 7,781,403
clicks, and a second import wrote zero rows. See `docs/oulad_import.md` Section 8
and `PHASE_1B2B_COMPLETION_REPORT.md`.

### 5B.2 Outcome Variable: final_result (PREDICTION TARGET)

The `final_result` field in studentInfo.csv contains four outcomes recorded at course completion:

| Outcome | Published Count | % | Definition |
|---------|---|---|-----------|
| Pass | 12,361 | 37.9% | Final cumulative score 60-79% |
| Distinction | 3,024 | 9.3% | Final cumulative score ≥ 80% |
| Fail | 7,052 | 21.6% | Final cumulative score < 60% |
| Withdrawn | 10,156 | 31.2% | Student withdrew (any time during course) |
| **TOTAL** | **32,593** | **100%** | All enrollments in OULAD |

**Important clarification on "Withdrawn"**:
- The `final_result` field only contains a single categorical value per enrollment
- "Withdrawn" indicates the student withdrew at ANY point, not necessarily by day 28
- To identify early withdrawal (day < 28), use `studentRegistration.date_unregistration`
- Students with no `date_unregistration` value completed the course

**Day-28 Exclusion Logic**:
- Observation window: `0 <= relative_day < 28` (days 0–27 inclusive); the checkpoint is the start of day 28.
- Find: Enrollments where `date_unregistration IS NOT NULL AND date_unregistration < 28`
- Exclude: These students (their outcome is already determined; not a prediction)
- Also exclude from the primary analytic cohort: missing registration dates, late registrations (`date_registration >= 28`), withdrawn records with unknown withdrawal dates, and inconsistent withdrawal records (non-withdrawn records with an unregistration date).
- Preserve all original records in the database. Cohort membership is a future flag (`is_in_analytic_sample`), not an import-time deletion.
- Cohort A (plan-aligned, only early withdrawals removed): **27,553 enrollments**, 44.16% at-risk.
- Cohort B (adds confirmed registration before day 28): **27,528 enrollments**, 44.14% at-risk; this is the primary analytic-cohort starting point, with the ambiguous withdrawal records reviewed before final sample selection.

### Binary Classification Target

```
at_risk = 1 if final_result in ["Fail", "Withdrawn"] else 0
at_risk = 0 if final_result in ["Pass", "Distinction"]
```

**Before day-28 exclusion**: 32,593 enrollments, 10,156 + 7,052 = 17,208 at-risk (52.80%)

**After day-28 exclusion**:
- Cohort A: 27,553 enrollments (44.16% at-risk).
- Cohort B (primary starting point): 27,528 enrollments (44.14% at-risk).
- The final primary analytic cohort additionally excludes missing registration dates, late registrations, withdrawn records with unknown withdrawal dates, and inconsistent withdrawal records; its exact size is a future verified step.

**Justification**:
- Withdrawal and Fail are both adverse outcomes requiring intervention
- Combining them reflects the binary problem: "Student will not successfully complete"
- Separating them is possible (future analysis) but adds complexity for initial MVP
- Pass and Distinction are grouped as positive outcomes

### 5B.3 DEFINITIVE UNIFIED FEATURE LIST (Authoritative for all sections and implementation)

**Candidate feature list (Day 28 prediction; source verified in OULAD). The primary baseline excludes `early_mean_score` and `studied_credits`.**

| # | Feature Name | OULAD Source Table(s) | Exact Calculation | Day-28 Availability | Type | Use in Model | Notes |
|---|---|---|---|---|---|---|---|
| 1 | `total_clicks` | studentVLE | SUM(studentVLE.sum_click) WHERE 0 <= studentVLE.date < 28 AND enrollment matches | Complete by day 28 | Numeric | Yes | Cumulative engagement volume; measured in clicks per student-course |
| 2 | `active_days` | studentVLE | COUNT(DISTINCT studentVLE.date) WHERE 0 <= studentVLE.date < 28 AND enrollment matches | Complete by day 28 | Numeric (0-28) | Yes | Days with any VLE activity; regularity more predictive than raw clicks |
| 3 | `n_sites` | studentVLE + vle | COUNT(DISTINCT vle_materials.material_id) for interactions in days 0-27 | Complete by day 28 | Numeric | Yes | Breadth of VLE resource access; proxy for engagement diversity |
| 4 | `n_activity_types` | vle | COUNT(DISTINCT vle_materials.activity_type) for materials accessed in days 0-27 | Complete by day 28 | Numeric | Yes | Types of activities (Page/Quiz/Forum/etc); 0 if no VLE activity |
| 5 | `clicks_w1` | studentVLE | SUM(studentVLE.sum_click) WHERE 0 <= studentVLE.date < 7 | Complete by day 7 | Numeric | Derived | Week 1 clicks (day 0-6); used to compute trend |
| 6 | `clicks_w2` | studentVLE | SUM(studentVLE.sum_click) WHERE 7 <= studentVLE.date < 14 | Complete by day 14 | Numeric | Derived | Week 2 clicks (day 7-13); used to compute trend |
| 7 | `clicks_w3` | studentVLE | SUM(studentVLE.sum_click) WHERE 14 <= studentVLE.date < 21 | Complete by day 21 | Numeric | Derived | Week 3 clicks (day 14-20); used to compute trend |
| 8 | `clicks_w4` | studentVLE | SUM(studentVLE.sum_click) WHERE 21 <= studentVLE.date < 28 | Complete by day 28 | Numeric | Derived | Week 4 clicks (day 21-27); used to compute trend |
| **T1** | `trend` | studentVLE (computed) | (clicks_w3 + clicks_w4) - (clicks_w1 + clicks_w2) | Complete by day 28 | Numeric (can be negative) | Yes | Engagement direction: improving (positive) vs. declining (negative) |
| 9 | `no_vle_activity` | studentVLE | IF(total_clicks = 0, 1, 0) | Complete by day 28 | Binary (0 or 1) | Yes | Strong disengagement signal; 1 if zero VLE interactions by day 28 |
| 10 | `n_early_submissions` | studentAssessment | COUNT(DISTINCT studentAssessment.id_assessment) WHERE 0 <= studentAssessment.date_submitted < 28 AND is_banked = 0 | Complete by day 28 | Numeric (0-N) | Yes | Non-banked assessments submitted by day 28; score not required; banked results are not new activity |
| 11 | `early_mean_score` | studentAssessment | MEAN(studentAssessment.score) WHERE 0 <= studentAssessment.date_submitted < 28 AND is_banked = 0 AND score IS NOT NULL | **CONDITIONAL** (see note) | Numeric (0-100) or NULL | No (exploratory only) | Excluded from the primary ML baseline because OULAD has no score-release timestamp; NULL if no scored submission |
| 12 | `studied_credits` | studentInfo | studentInfo.studied_credits | Complete at registration | Numeric (0-N) | Optional | Total credits enrolled in; proxy for concurrent workload; not used in baseline |

**Observation Window Definition (Critical for reproducibility)**:
- Days 0–27: First 4 weeks of course (half-open 28-day window, `0 <= relative_day < 28`)
- Day 0 = course start date (defined in courses table as `start_date`)
- All features computed from day 0 through day 27 inclusive; the prediction checkpoint is the start of day 28
- Any older `BETWEEN 0 AND 28` or `<= 28` wording in this document is superseded by this half-open definition
- Dates in OULAD are relative to course start (day 0 = first day)

**Mandatory Features (primary baseline)**:
✓ total_clicks, active_days, n_sites, n_activity_types, trend, no_vle_activity, n_early_submissions
(`clicks_w1`–`clicks_w4` are intermediate inputs to `trend`. `early_mean_score` is exploratory only and excluded from the primary baseline.)

**Optional/Experimental Features**:
- `studied_credits`: Available but not used in baseline (investigate in future)
- Pre-course activity: Not used in baseline model

**Missing Values & Imputation Rules**:

| Feature | Missing Scenario | Handling | Rationale |
|---|---|---|---|
| total_clicks | Never NULL | 0 = no activity (not missing) | True zero in distance education |
| active_days | Never NULL | 0 = no activity days | Same |
| n_sites | Never NULL | 0 = no sites accessed | Same |
| n_activity_types | Never NULL | 0 = no activity types accessed | Same |
| trend | Never NULL | Can be negative | Computed from weekly sums |
| no_vle_activity | Never NULL | Computed binary | Derived flag |
| n_early_submissions | Never NULL | 0 = no submissions | True zero |
| early_mean_score | NULLABLE | Impute: Median of non-NULL training values + indicator flag (exploratory only; not in primary baseline) | Student may not have submitted assessments by day 28 |
| studied_credits | Rare NULL | Impute: Median of non-NULL training values | Missing data at registration |

**Feature Availability at Day 28**:
- Primary baseline features (VLE aggregates + `n_early_submissions`) are available by day 28
- `early_mean_score` is exploratory only: it depends on assessment due date, student submission, and score release; OULAD has no score-release timestamp, so exclude it from the primary baseline
- Conservative variant remains the primary baseline: VLE + submission count, without early scores

**Feature Scaling & Normalization**:
- Apply within sklearn Pipeline, fit on training set only
- StandardScaler: (X - mean) / std for numeric features
- Fit scaler on training data, apply to training and test
- Never compute statistics on full dataset before split

### 5B.4 Recommended Feature Engineering Pipeline

For day-28 prediction on OULAD:

**Step 1: Data Loading and Cleaning**
1. Load studentInfo (get final_result)
2. Load studentRegistration (get unregistration dates)
3. **Filter**: Remove students with `date_unregistration < 28` (withdrew before prediction point), and exclude missing registration dates, late registrations, withdrawn records with unknown withdrawal dates, and inconsistent withdrawal records from the primary cohort
4. Result: Cohort B starts at 27,528 enrollments with known outcomes; final primary analytic cohort size is verified in the cohort phase

**Step 2: Feature Computation**
For each student-module-presentation enrollment, compute from day 0 to day 27:

| Feature Name | Type | Computation |
|---|---|---|
| `total_clicks` | Numeric | SUM(studentVLE.sum_click) where 0 <= date < 28 |
| `active_days` | Numeric | COUNT(DISTINCT studentVLE.date) where 0 <= date < 28 |
| `n_sites` | Numeric | COUNT(DISTINCT studentVLE.id_site) where 0 <= date < 28 |
| `n_activity_types` | Numeric | COUNT(DISTINCT vle.activity_type) where 0 <= date < 28 |
| `clicks_w1` through `clicks_w4` | Numeric | SUM(sum_click) per teaching week |
| `trend` | Numeric | (clicks_w3 + clicks_w4) - (clicks_w1 + clicks_w2) |
| `no_vle_activity` | Binary (0/1) | 1 if total_clicks = 0, else 0 |
| `n_early_submissions` | Numeric | COUNT(DISTINCT id_assessment) where 0 <= date_submitted < 28 and is_banked = 0 |
| `early_mean_score` | Numeric | MEAN(score) for non-banked submissions with 0 <= date_submitted < 28; NULL if none; exploratory only |
| `studied_credits` | Numeric | studentInfo.studied_credits (optional; not used in model) |

**Step 3: Preprocessing**
1. **Imputation**: Missing early_mean_score → median of non-missing values + indicator flag
2. **Normalization**: Scale numeric features to 0-1 (improves model convergence)
3. **Validation**: Check for unexpected ranges, outliers, missing patterns

**Step 4: Train/Test Split**
- **Grouped by student** (not random rows) to prevent data leakage
- Student must appear in only one of training or test set
- 80/20 split: ~22k training, ~5.5k test

**Step 5: Model Training** (see Section 7)

---

## 6. MAJOR SYSTEM MODULES

### 6.1 Data Management Module
**Purpose**: Load OULAD tables, validate data, store in PostgreSQL, prevent data leakage

**Components**:
- CSV import pipeline (studentInfo, assessments, studentAssessment, studentVLE, etc.)
- Input validation engine (foreign keys, date ranges, score bounds)
- PostgreSQL ORM (Django models)
- Day-28 exclusion filter: remove unregistered students
- Feature computation engine: aggregate VLE, assessments, registration data

**Key responsibilities**:
- Accept and validate OULAD or institution-equivalent CSV files
- Compute day-28 snapshot of features (VLE activity, submissions, scores)
- Prevent overlap between students in training vs. test sets (critical for avoiding leakage)
- Track prediction dates and data freshness

### 6.2 Machine Learning Module
**Purpose**: Train and execute predictive models for academic risk classification

**Components**:
- Feature engineering pipeline (data aggregation, imputation, normalization)
- Model training service (train Logistic Regression + optional Random Forest)
- Prediction inference engine (load model, generate predictions, explain decisions)
- Model evaluation and validation (compute AUC, precision, recall, feature importance)

**Key responsibilities**:
- Transform raw OULAD data into ML-ready features (10 behavioral features)
- Train binary classification model(s) on training set
- Evaluate on separate held-out test set (grouped by student to prevent leakage)
- Generate risk predictions and confidence scores
- Provide feature importance for prediction explanations
- Serialize and version the trained model

### 6.3 Backend API Module
**Purpose**: Provide RESTful endpoints for data and predictions to frontend

**Components**:
- Django REST framework with endpoints for:
  - `POST /api/data/import/` - Upload and import CSV
  - `GET /api/students/{course_id}/` - List students
  - `GET /api/predictions/{student_id}/` - Get prediction for student
  - `GET /api/dashboard/lecturer/` - Dashboard data for lecturer
  - `GET /api/dashboard/admin/` - Dashboard data for admin
  - `GET /api/alerts/{lecturer_id}/` - Get alerts for lecturer
  - `POST /api/alerts/{alert_id}/acknowledge/` - Mark alert acknowledged
  - `GET /api/exports/` - Prepare export files

**Key responsibilities**:
- Enforce authentication (login/logout)
- Enforce role-based access control (lecturer sees only their courses)
- Coordinate calls between data and ML modules
- Return data in formats suitable for frontend
- Log all data access for audit

### 6.4 Frontend Dashboard Module
**Purpose**: Present predictions, trends, and insights through user-friendly interfaces

**Components**:
- Lecturer Dashboard (class overview, at-risk students, individual profiles)
- Administrator Dashboard (institution statistics, course comparisons, trends)
- Alert notification system
- Responsive HTML/CSS/JavaScript interface (no JavaScript framework required; keep simple)
- Chart.js visualizations (simple bar, pie, line charts)

**Key responsibilities**:
- Display predictions and risk classifications clearly
- Provide filtering, sorting, and search capabilities
- Show trend charts and performance metrics
- Handle user interactions (alerts, exports, confirmations)

### 6.5 Authentication and Authorization Module
**Purpose**: Manage user accounts and enforce access control

**Components**:
- User account management (create, update, delete users)
- Login/logout functionality (Django built-in)
- Role-based access control (Lecturer vs. Administrator)
- Password hashing and session management (Django default)

**Key responsibilities**:
- Authenticate users securely
- Enforce role-based permissions at API level
- Maintain audit logs of all data access

### 6.6 Reporting and Export Module
**Purpose**: Generate downloadable reports and data exports

**Components**:
- Report generation engine
- CSV/PDF export functionality
- Filtered data export for analysis

**Key responsibilities**:
- Generate risk reports for selected students or courses
- Export data in appropriate formats (CSV, PDF)
- Respect access control when exporting (lecturers only their courses)

---

## 7. PROPOSED TECHNOLOGY ARCHITECTURE

### 7.1 Simplified Architecture (Single App, No Microservices)

```
┌─────────────────────────────────────────────────────────────┐
│                     Frontend Layer                          │
│           (HTML/CSS/JavaScript + Bootstrap)                │
│  - Lecturer Dashboard                                       │
│  - Administrator Dashboard                                  │
│  - Alert & Notification UI                                  │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP/HTTPS
┌──────────────────────▼──────────────────────────────────────┐
│                 Backend API Layer (Django)                  │
│           - Authentication (Django built-in)               │
│           - Role-Based Access Control                       │
│           - Student Data Endpoints                          │
│           - Prediction Endpoints                            │
│           - Dashboard Data Endpoints                        │
│           - Alert & Export Endpoints                        │
└──────────────────────┬──────────────────────────────────────┘
                       │
        ┌──────────────┼──────────────┐
        │              │              │
┌───────▼────────┐ ┌──▼──────────┐ ┌─▼─────────────┐
│  Data Layer    │ │  ML Module  │ │  File Storage │
│  (Django ORM)  │ │  (Scikit-   │ │  (Serialized  │
│  - Models      │ │   learn)    │ │   models,     │
│  - Queries     │ │  - Train    │ │   exports)    │
│  - Validation  │ │  - Predict  │ │               │
└───────┬────────┘ └──┬──────────┘ └─┬─────────────┘
        │              │            │
        └──────────────┼────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────┐
│              Data Persistence Layer                         │
│         - PostgreSQL Database (normalized schema)           │
│         - Local file storage (models, exports)              │
└─────────────────────────────────────────────────────────────┘
```

### 7.2 Technology Stack (Simplified from Initial Plan)

| Component | Technology | Rationale | Required? |
|-----------|-----------|-----------|-----------|
| Backend Framework | Django 4.x | Mature, security best practices, ORM | **Yes** |
| REST API | Django REST Framework | Integrates seamlessly with Django | **Yes** |
| Database | PostgreSQL | Reliable, complex queries, strong integrity | **Yes** |
| ML Libraries | Scikit-learn | Perfect for classification, interpretable | **Yes** |
| Data Processing | Pandas, NumPy | Feature engineering, aggregations | **Yes** |
| Frontend Framework | Bootstrap 5 | Responsive, minimal configuration | **Yes** |
| Visualization | Chart.js | Lightweight, easy integration | **Yes** |
| Authentication | Django built-in (not JWT) | Secure, well-tested, no extra complexity | **Yes** |
| Task Queue | ~~Celery~~ | **NOT required** for MVP; batch processing acceptable | **No** |
| Container | ~~Docker~~ | **NOT required** for academic project; deploy direct to Linux | **No** |
| **What we explicitly DO NOT use** | | | |
| Deep Learning | ~~TensorFlow/PyTorch~~ | Overkill; Scikit-learn sufficient and more interpretable | **No** |
| Microservices | ~~gRPC/Kafka~~ | Complexity unjustified for single institution | **No** |
| GraphQL | ~~GraphQL~~ | REST API sufficient | **No** |
| Real-time streaming | ~~Spark/Flink~~ | Batch processing after grades entered is fine | **No** |

### 7.3 Database Schema (Normalized)

**13 Core Tables** (supports all ML features, preserves OULAD structure, enables reproducible analysis):

**1. User Management**
- **users**: user_id (PK), username, email, password_hash, role (lecturer/admin), active, created_date
- **lecturer_courses**: lecturer_id (FK to users), course_id (FK), assigned_date (maps lecturers to courses for RBAC)

**2. Course Structure (preserves OULAD module/presentation hierarchy)**
- **modules**: module_id (PK), module_code (AAA-GGG), module_name
- **presentations**: presentation_id (PK), module_id (FK), presentation_code (e.g., '2013B', '2013J'), length_days, start_date
- **courses**: course_id (PK), presentation_id (FK), created_date (single presentation = one course offering)

**3. Student Enrollment**
- **students**: oulad_student_id (PK, anonymized from OULAD), is_synthetic (bool), created_date
  - Note: Anonymous OULAD ID preserved; display_name is fictional for synthetic only
- **enrollments**: enrollment_id (PK), student_id (FK), course_id (FK), registration_date_days, unregistration_date_days, final_result (Pass/Fail/Distinction/Withdrawn), is_in_analytic_sample (bool), created_date
  - Critical: `is_in_analytic_sample` = False if unregistration_date_days < 28

**4. Assessments & Submissions (supports early_mean_score feature)**
- **assessments**: assessment_id (PK), course_id (FK), assessment_type (TMA/CMA/Exam), due_date_days (from course start), weight_pct
- **submissions**: submission_id (PK), enrollment_id (FK), assessment_id (FK), submission_date_days, score_0_100, is_banked (bool)
  - Note: `score_0_100` NULL means no submission; date NULL means not submitted

**5. VLE Interactions (supports all click-based features and activity_type diversity)**
- **vle_materials**: material_id (PK), course_id (FK), activity_type (Page/Quiz/Forum/etc), week_from, week_to
- **vle_interactions**: interaction_id (PK), enrollment_id (FK), material_id (FK), interaction_date_days, sum_clicks
  - Note: One row per enrollment-material-day; sum_clicks > 0. Imported in Phase 1B.2b as 8,459,320 aggregated rows from 10.66 million raw `studentVle` rows.

**6. Computed Features (materialized day-28 snapshot; supports recomputation)**
- **computed_features**: feature_id (PK), enrollment_id (FK), computation_timestamp, model_version, 
  - Feature columns: total_clicks, active_days, n_sites, n_activity_types, clicks_w1, clicks_w2, clicks_w3, clicks_w4, trend, no_vle_activity, n_early_submissions, early_mean_score, studied_credits
  - Note: One row per enrollment per model version; allows rollback to prior features

**7. Predictions & Model Tracking**
- **predictions**: prediction_id (PK), enrollment_id (FK), feature_id (FK), prediction_date, model_version, predicted_probability (0-1), risk_category (Low/Med/High), top_factors_json
  - Note: top_factors_json = JSON array of {feature_name: string, importance: float}
- **models**: model_id (PK), model_version (string), model_name (LogisticRegression/RandomForest), training_date, training_set_size, test_auc, test_precision_top20, model_path, metadata_json

**8. Alerts & Notifications**
- **alerts**: alert_id (PK), enrollment_id (FK), course_id (FK), alert_date, risk_before, risk_after, alert_reason (TransitionLowToMed/TransitionMedToHigh/etc), status (Open/Acknowledged/Resolved)
- **alert_actions**: action_id (PK), alert_id (FK), lecturer_id (FK), action_date, action_type (Acknowledged/InIntervention/Complete), notes

**9. Audit & Access Control**
- **audit_logs**: log_id (PK), user_id (FK), action (View/Export/Update/Train), resource_type (Student/Prediction/Report), resource_id, timestamp, ip_address, details_json

**Total: 13 tables** (up from stated 11; includes module/presentation hierarchy and lecturer_courses mapping)

---

## 8. PROPOSED MACHINE LEARNING WORKFLOW

### 8.1 Overview of Prediction Pipeline

```
OULAD Dataset (Real)        Feature Engineering        Model Training
(32,593 enrollments)   -->   (Day 28 Snapshot)    -->   (Scikit-learn)
  - studentInfo              - 10 behavioral                - 70% train
  - studentAssessment        features               - 30% test
  - studentVLE             - Normalize               (grouped by
  - etc.                   - Impute missing         student)
                                                           |
                                                           ▼
                                                   Model Evaluation
                                                   & Validation
                                                   - AUC, Precision,
                                                   Recall, F1-score
                                                   - Feature importance
                                                           |
                                                           ▼
                                           Serialized Model in Production
                                           (risk_model.pkl)
                                                           |
                                                           ▼
New Student Data    -->  Feature Engineering  -->  Prediction Inference
(Current semester)        (Same pipeline)          --> Risk Classification
(day 0-27)                                         --> Alert if High Risk
                                                   --> Store in DB
```

### 8.2 Data Sources

**Primary**: Open University Learning Analytics Dataset (OULAD)
- 32,593 enrollments across 7 courses, 22 presentations
- Fully anonymized, CC-BY 4.0 licensed
- Use for: Training and validating predictive models

**Secondary**: Synthetic Records (for demonstration only)
- Realistic but fictional student data
- Use for: UI testing, dashboard demo, feature verification
- **Never** mix with OULAD for model evaluation

### 8.3 Feature Engineering

**Input features** (all computed by day 28):

| # | Feature | Type | Min-Max | Importance | Notes |
|---|---------|------|---------|-----------|-------|
| 1 | total_clicks | Numeric | 0-9000+ | Medium | VLE engagement volume |
| 2 | active_days | Numeric | 0-28 | **High** | Regularity > raw clicks |
| 3 | n_sites | Numeric | 0-100+ | Low | Breadth of access |
| 4 | n_activity_types | Numeric | 0-10 | Low | Diversity |
| 5 | trend | Numeric | -10000 to +10000 | Medium | Direction: improving or declining |
| 6 | no_vle_activity | Binary | 0 or 1 | **High** | Strong disengagement signal |
| 7 | n_early_submissions | Numeric | 0-5+ | High | Does not require grades |
| 8 | early_mean_score | Numeric | 0-100 | Exploratory | Not in primary baseline (no score-release timestamp) |
| 9 | studied_credits | Numeric | 0-100+ | Low | Workload indicator (optional) |
| 10 | (pre-course clicks) | Numeric | 0-1000+ | Low | Optional warm-up activity |

**Output (target)**: Binary
- 1 = At-risk (Fail or Withdrawal)
- 0 = Not at-risk (Pass or Distinction)

### 8.4 Model Training Methodology (Standardized)

**MVP Approach**: Single holdout test set (80/20 student-grouped split) for final evaluation only

#### Phase 1: Baseline Model Training on OULAD

**Step 1: Data Preparation**
1. Load OULAD with day-28 computed features (from computed_features table)
2. Apply the approved cohort exclusions: remove early withdrawals (`unregistration_date_days < 28`), then exclude missing registration dates, late registrations, withdrawn records with unknown withdrawal dates, and inconsistent withdrawal records from the primary analytic cohort
3. Cohort B (early withdrawals removed plus confirmed registration before day 28) starts at **27,528 enrollments**; the final primary analytic-cohort size remains **TBD** pending the cohort-filtering phase
4. At-risk (Fail + Withdrawn) base rate: Cohort B is **44.14%**; the final primary cohort rate is confirmed after the remaining exclusions

**Step 2: Train/Test Split (Prevents Student Leakage)**
```
Use: sklearn.model_selection.GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
Groups by: student_id (ensures same student never in both train and test)
Result: ~80% training, ~20% test (exact counts TBD)
```

**Step 3: Model Selection and Training Pipeline**

Create a Scikit-learn Pipeline (critical for proper data isolation):

```python
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, SimpleImputer
from sklearn.linear_model import LogisticRegression

# Pipeline fits ONLY on training set
pipeline = Pipeline([
    ('impute', SimpleImputer(strategy='median', add_indicator=True)),
    ('scale', StandardScaler()),
    ('model', LogisticRegression(solver='lbfgs', max_iter=1000, random_state=42))
])

# FIT ONLY ON TRAINING SET
pipeline.fit(X_train, y_train)

# PREDICT ON TRAINING AND TEST (never refit on test)
y_train_pred = pipeline.predict_proba(X_train)[:, 1]  # Probability of at-risk
y_test_pred = pipeline.predict_proba(X_test)[:, 1]
```

**Why this matters**:
- Imputer learns median from training data only → prevents leakage
- Scaler learns mean/std from training data only → prevents leakage
- Model trained only on training set → test set untouched during training
- Both pipelines (train and test) use identical transformations

**Step 4: Model Hyperparameters (Fixed, not tuned)**
- Logistic Regression: `C=1.0` (default regularization), `solver='lbfgs'`, `max_iter=1000`
- Random Forest (optional comparison): `n_estimators=100`, `max_depth=10`, `random_state=42`
- **NO hyperparameter tuning on test set** (would introduce leakage)

**Step 5: Evaluation on Test Set (Once, final only)**

Compute on held-out test set:

| Metric | Definition | Expected Value (from Wu et al., 2026) | Why It Matters |
|---|---|---|---|
| **ROC-AUC** | Area under receiver-operating curve | 0.70-0.75 | Overall discrimination ability |
| **Accuracy** | (TP + TN) / Total | ~65-70% | Baseline comparison |
| **Precision @ top-20%** | Of flagged students, % truly at-risk | ~75-80% | Lecture intervention efficiency |
| **Recall @ top-20%** | Of all at-risk students, % captured | ~35-40% | Coverage; students who could be helped |
| **F1-score** | Harmonic mean of precision/recall | Varies | Balanced performance |
| **Calibration** | P(predicted probability = actual %) | Key for decisions | Probability reliability |

**Step 6: Feature Importance (Explain Predictions)**

For Logistic Regression:
- Extract coefficients: `pipeline.named_steps['model'].coef_`
- Scaled coefficients: `coef * feature_std` (account for normalization)
- Higher absolute coefficient = more important

For top-N predictions, use permutation importance:
- Randomly shuffle each feature, measure AUC drop
- Features with larger AUC drop are more important

**Step 7: Serialize Model and Metadata**
```
Save to disk:
- models/v1/risk_model_lr.pkl (serialized pipeline)
- models/v1/feature_config.json:
  {
    "feature_names": ["total_clicks", "active_days", ...],
    "imputer_median": {median values},
    "scaler_mean": {...},
    "scaler_std": {...},
    "training_set_size": N,
    "training_date": "2026-11-25",
    "model_version": "1.0",
    "oulad_analytic_sample_size": TBD,
    "test_auc": 0.72,
    "test_precision_top20": 0.78,
    "test_recall_top20": 0.37
  }
```

#### Phase 2: Primary Baseline (Without Early Scores)

**Rationale**: OULAD doesn't record score release date. The approved Phase 1B.2 decision excludes `early_mean_score` from the primary ML baseline; this conservative model is the deployment baseline.

Train second model using only:
- VLE features: total_clicks, active_days, n_sites, n_activity_types, trend, no_vle_activity
- Assessment features (no scores): n_early_submissions only

Expected performance:
- Slightly lower AUC (~0.68-0.70 vs 0.72-0.75 with scores)
- Still sufficient for early warning
- More defensible deployment (no assumptions about score release)

**Use this model if**: Institution cannot guarantee score release by day 28

#### Phase 3: Optional Comparison (Random Forest)

Train Random Forest on same training data for comparison:
- Evaluate on same test set
- Compare AUC, feature importance
- Document any meaningful differences

**Decision rule**: If Logistic Regression AUC > Random Forest AUC, use LR (simpler, interpretable)

---

### 8.5 Data Leakage Prevention (Critical Implementation Details)

**Common leakage mistakes to AVOID**:

❌ WRONG:
```python
# LEAKS: Fits imputer on full dataset before splitting
imputer.fit(X)  
X_imputed = imputer.transform(X)
train_idx, test_idx = train_test_split(X_imputed, test_size=0.2)
# ^ Test set median values in imputer, inflates train metrics
```

✅ CORRECT:
```python
# LEAKAGE-FREE: Split FIRST, fit preprocessing on train ONLY
train_idx, test_idx = train_test_split(range(len(X)), test_size=0.2)
X_train, X_test = X[train_idx], X[test_idx]

pipeline = Pipeline([...])
pipeline.fit(X_train, y_train)  # Fit imputer and scaler on train only

y_train_pred = pipeline.predict_proba(X_train)[:, 1]
y_test_pred = pipeline.predict_proba(X_test)[:, 1]  # Uses train statistics
```

**Data leakage risks specific to this project**:

1. **Student Leakage**: Same student appears in train AND test
   - **FIX**: Use `GroupShuffleSplit(groups=student_id)` to prevent
   - Verification: `assert len(set(train_students) & set(test_students)) == 0`

2. **Score Release Leakage**: Using scores that wouldn't be released by day 28
   - **FIX**: Exclude `early_mean_score` from the primary baseline; an exploratory comparison may include it, but deployment uses the conservative model
   - Primary baseline retains VLE + submission count features

3. **Feature Statistics Leakage**: Computing normalization on full dataset
   - **FIX**: Fit StandardScaler ONLY on X_train inside Pipeline

4. **Temporal Leakage** (not in MVP, Phase 2):
   - **FIX**: Train on 2013, test on 2014 for future validation

### 8.6 Model Retraining and Maintenance

**When to retrain**:
- End of each semester with new academic outcomes
- When performance on validation cohort drops below acceptable threshold (< 0.70 AUC)
- When institutional grading or assessment structure changes materially

**How to retrain**:
1. Collect new semester's completed academic records
2. Apply day-28 exclusion; compute features for all students
3. Train new model on training set from new semester only (do NOT use historical data for retraining; test against historical held-out data)
4. Evaluate on new held-out test set
5. If new model AUC > prior model AUC: deploy new model; otherwise retain current
6. Document model version, training date, performance metrics, training cohort size

---

## 9. PREDICTIONS, RISK CATEGORIES, AND EXPLANATIONS

### 9.1 Prediction Output: Three Distinct Concepts

**Concept 1: Predicted Probability (Raw Model Output)**
- Range: 0.0 to 1.0
- Definition: Logistic Regression outputs P(at-risk | features)
- Interpretation: "Model's estimated likelihood student will fail or withdraw"
- **NOT** a guarantee; not necessarily well-calibrated
- Example: 0.72 = model thinks 72% chance of at-risk outcome

**Concept 2: Risk Category (Binned Probability)**
- Range: Low / Medium / High
- Thresholds: Justified by decision-making context (not arbitrary percentages)
- Derivation:

| Risk Category | Threshold | Rationale | Action |
|---|---|---|---|
| **Low Risk** | Prob < 0.33 | Below typical base rate (~44%); intervention may not be cost-effective | Monitor; no immediate action |
| **Medium Risk** | Prob 0.33-0.66 | Near or above base rate; possible intervention value | Consider outreach; monitor closely |
| **High Risk** | Prob > 0.66 | Well above base rate; intervention clearly indicated | Recommend immediate engagement |

**Rationale for thresholds**:
- Base rate in OULAD (after day-28 exclusion): ~44% at-risk
- Low threshold (33%) = safe; most students in this band are likely safe
- High threshold (66%) = actionable; interventions statistically justified at this level
- Medium = borderline; lecturer discretion appropriate

**Concept 3: Model Confidence and Calibration**
- Definition: How well does predicted probability match actual outcome frequency?
- Example: If model predicts 72% at-risk for 100 students, do ~72 actually fail/withdraw?
- **Calibration is NOT the same as accuracy**:
  - Accurate model: Correctly predicts many outcomes
  - Calibrated model: Predicted probabilities match actual frequencies
  - Both matter: Need accuracy AND calibration for deployment
- Measured with Brier Score, Calibration Curves, ECE (Expected Calibration Error)
- **Neither the model probability NOR the category should be treated as a guarantee**

### 9.2 Contributing Factors and Explanations

**What we CAN explain**: Feature importance for a prediction

Using permutation importance on the test set:
1. For each feature, randomly shuffle its values
2. Measure drop in AUC
3. Features with larger AUC drops are "more important" to the model

Example output:
```
Prediction for Student X: 72% at-risk (High Risk)

Top Contributing Factors:
1. no_vle_activity = True [importance: 0.08]
   → Student has zero VLE interactions; model considers this high signal
2. n_early_submissions = 0 [importance: 0.06]  
   → No assessments submitted by day 28; correlated with withdrawal
3. active_days = 2 [importance: 0.04]
   → Only 2 distinct days with any VLE activity; suggests sporadic engagement
```

**Critical caveats**:
- These are CORRELATIONS observed in historical data, not proven CAUSES
- Zero VLE activity is associated with poor outcomes, but doesn't CAUSE poor outcomes
- Student may be absent due to illness, job loss, family crisis—issues that require support but won't be solved by VLE engagement alone
- **Explanation should prompt investigation, not mechanistic response**

**What we CANNOT claim**:
- ❌ "Low VLE activity CAUSED this student to fail" (correlation ≠ causation)
- ❌ "If we increased clicks, grades would improve" (may require behavioral change that isn't possible)
- ❌ "This prediction is 72% certain" (probability is calibrated estimate, not confidence)
- ❌ Per-student explanation of which specific intervention would help (outside model scope)

### 9.3 Prediction Timeline and Workflow

**MVP Approach**: Single prediction at day 28

- **When**: End of week 4 (day 28 of course)
- **For whom**: All students with `is_in_analytic_sample = True` (enrolled, not withdrawn by day 28)
- **Input**: Computed features from days 0-27
- **Output**: 
  - predicted_probability (0-1)
  - risk_category (Low/Med/High)
  - top_3_factors (JSON: feature names + importances)
  - prediction_timestamp
  - model_version

**Alert generation** (triggered by day-28 prediction):

Alerts are generated based on **risk category transitions** compared to previous prediction (or no previous prediction):

| Trigger Condition | Alert Reason | Priority | Action |
|---|---|---|---|
| **New prediction** AND `risk_category = Low` | No alert | - | Student on track; no action needed |
| **Transition** Low → Medium | `TransitionLowToMed` | Medium | Encourage engagement; monitor |
| **Transition** Low → High | `TransitionLowToHigh` | High | Immediate intervention recommended |
| **Transition** Medium → High | `TransitionMedToHigh` | High | Escalate support; check in soon |
| **Transition** Medium → Low | `TransitionMedToLow` | Low | Student improving; acknowledge progress |
| **No transition** (stays Medium or High) | No new alert | - | Previous alert exists; no duplicate |
| **Consecutive High** (was High, still High) | No new alert | - | No duplicate; prior alert sufficient |

**Alert status workflow**:
- Status at creation: `Open` (awaiting lecturer acknowledgment)
- Lecturer can update status to:
  - `Acknowledged` (noted but no action yet)
  - `InIntervention` (action taken; supporting student)
  - `Resolved` (student improved; alert closed)
  - `Dismissed` (false alarm; alert dismissed)

**Key MVP constraint**: 
- **Single day-28 prediction window** (not multiple checkpoints)
- Lecturers see **all alerts** from day-28 prediction, **not** separate alerts for each transition
- If student transitions Low → Medium → High in a single prediction, system generates **one alert** with reason `TransitionLowToHigh` (the most severe)
- **Deduplication**: No duplicate alerts for same student in same prediction run

**Future extensions** (Phase 2):
- Weekly predictions (day 7, 14, 21, 28, then monthly) to detect mid-course changes
- Trend analysis: "Risk increasing" vs. "Risk stable" vs. "Risk improving"
- Trajectory alerts: "Student on improving trend" vs. "Student on declining trend"
- Early warning for students who maintain High Risk across multiple predictions

---

## 10. DATASET TRANSFER LIMITATIONS: OULAD to Real Institutions

### 10.1 This System is a Research Prototype, Not an Off-the-Shelf Product

**Current Status**:
- Model trained on OULAD (UK Open University, 2013-2014 cohorts)
- Validated on OULAD test set (AUC ~0.72-0.75)
- **Predictions NOT portable to other institutions without validation**

### 10.2 Why OULAD-Trained Models May Not Generalize

**Data Incompatibilities** (likely differences between OULAD and your institution):

1. **Grading Scales**
   - OULAD: Fail < 60%, Pass 60-79%, Distinction ≥ 80%
   - Your institution: May use 0-100, A-F, percentages, credit/no-credit, etc.
   - **FIX**: Map your grading scale to OULAD scale; document mapping; validate on pilot cohort

2. **Assessment Structure**
   - OULAD: Mix of Tutor Marked Assignments (TMA), Computer Marked (CMA), Exams
   - Your institution: May have different assessment types, timing, weight distribution
   - Early assessments may not exist or fall outside day 28
   - **FIX**: Analyze your institution's assessment calendar; retrain on local data if few early assessments

3. **Student Demographics & Behaviors**
   - OULAD: Distance/online learners, UK-based, mature students
   - Your institution: May be campus-based, international, younger, different socioeconomic profile
   - Different student populations engage differently with VLE
   - **FIX**: Pilot model on initial cohort; monitor subgroup performance; retrain if diverges

4. **VLE Platform and Features**
   - OULAD: Open University's VLE; specific activity types (pages, quizzes, forums)
   - Your institution: Moodle, Blackboard, Canvas, etc.; different activity types and tracking
   - Feature definitions may not translate (clicks ≠ clicks across platforms)
   - **FIX**: Document your VLE's activity types; verify feature extraction matches OULAD concepts

5. **Course Length and Pacing**
   - OULAD: Courses typically 150-270 days, defined presentation periods (B = Feb, J = Oct)
   - Your institution: May have semester-based (13-15 weeks), trimester, or year-long courses
   - Day 28 prediction window may not align with meaningful course milestones
   - **FIX**: Pilot on a typical semester; consider alternative prediction windows if needed

### 10.3 Required Validation Steps Before Deployment

**Step 1: Local Feature Extraction** (1 week)
- Extract the primary-baseline features from your institution's data for a past cohort with known outcomes
- Verify feature distributions match OULAD (e.g., active_days median ~10, not ~3)
- If distributions diverge significantly, model retraining is required

**Step 2: Pilot Testing** (1 semester)
- Apply OULAD model to your students in pilot semester
- Track predictions vs. actual outcomes
- Measure AUC on your data (expect 0.60-0.72, may be lower than 0.72-0.75 on OULAD)
- Document any unexpected patterns or failures

**Step 3: Subgroup Audit** (ongoing)
- Monitor prediction accuracy across cohorts (year 1 vs. year 2, full-time vs. part-time, etc.)
- Identify any groups where model systematically over/under-predicts
- Document fairness findings

**Step 4: Retraining Decision** (after pilot)
- If AUC > 0.70: Continue with OULAD model; monitor performance each semester
- If AUC 0.60-0.70: Acceptable for prototype; collect data for retraining
- If AUC < 0.60: Retrain on your institution's data before full deployment

**Step 5: Institutionalization** (ongoing)
- Establish process to retrain model after each semester
- Set up monitoring dashboard for model performance
- Document all decision thresholds and institutional assumptions
- Plan for model maintenance and updates

### 10.4 Data Required to Retrain on Your Institution

To retrain the model on your institution's data, provide:
- **studentInfo equivalent**: Enrollment records with final grade/outcome
- **studentAssessment equivalent**: Submission dates and scores
- **studentVLE equivalent**: Daily interaction logs (dates and click counts)
- **assessments equivalent**: Assessment due dates and types
- **At least 2-3 complete cohorts** (semesters) with mature outcomes (grades known)

---

## 11. MAJOR TECHNICAL AND ACADEMIC CHALLENGES

### 11.1 Technical Challenges

**Challenge 1: Ensuring Prediction by Day 28 is Feasible**
- **Problem**: Can we really predict academic risk in just 4 weeks?
- **Evidence**: Yes. Research (Wu et al., 2026) shows AUC 0.75+ achievable by day 28 using VLE + early assessment data
- **Mitigation**: 
  - Use both VLE engagement (high signal) and early submission counts (don't require grades)
  - Test performance with and without early grades (conservative approach)
  - Document realistic performance expectations (not all students have early submissions)

**Challenge 2: Data Availability at Day 28**
- **Problem**: Are assessment scores released by day 28?
- **Issue**: OULAD records submission date and final score but not score release date
- **Mitigation**:
  - Train two models: one with early scores (optimistic), one without (conservative)
  - For deployment, check with institution: when are scores released?
  - Use submission counts (doesn't require grades) as fallback

**Challenge 3: Generalizing from OULAD to Your Institution**
- **Problem**: Model trained on UK Open University data may not work elsewhere
- **Why**: Grading systems, student demographics, assessment timing differ
- **Mitigation**:
  - Test model on OULAD first (establish baseline)
  - Then apply to your institution's data
  - Retrain on your institution if performance drops
  - Document which features transfer well vs. poorly

**Challenge 4: Preventing Data Leakage**
- **Problem**: Accidentally using test-set information during training
- **Result**: Unrealistic performance estimates that fail in deployment
- **Mitigation** (see Section 8.5):
  - Group train/test split by student (not random rows)
  - Fit all preprocessing (scaling, imputation) only on training set
  - Never compute statistics on full dataset before splitting
  - Code review and testing to verify correct pipeline

**Challenge 5: Handling Missing Data**
- **Problem**: Not all students have early submissions, VLE activity, or other features
- **Issue**: Missing values can't be ignored; must be handled explicitly
- **Mitigation**:
  - Zero = no activity (true zero, not missing)
  - Scores missing when no submission: use mean imputation + indicator flag
  - Test model with and without missing-value strategies

### 11.2 Academic and Methodological Challenges

**Challenge 6: Defining "At-Risk" Correctly**
- **Problem**: Institution-dependent. What GPA is "failing"? Who should be intervened?
- **Solution**: OULAD uses "< 60% = fail"; "withdrawal" is explicit
- **Mitigation**:
  - Document our definition: "At-risk = likely to fail or withdraw"
  - Make thresholds configurable (administrators can adjust)
  - Involve academic staff in defining local thresholds
  - Compare against institutional grading standards

**Challenge 7: Ethical Concerns and Fairness**
- **Problem**: ML models can perpetuate or amplify bias
- **Example**: If historical data shows certain groups underperform, model learns this bias
- **Mitigation**:
  - **Do NOT use demographic features** (gender, age, socioeconomic status) in prediction model
  - **Audit subgroup performance**: compare prediction accuracy across different cohorts
  - **Document limitations**: predictions are correlational, not causal
  - **Emphasize human agency**: predictions are early warnings, not destiny; intervention changes outcomes
  - Include fairness discussion in thesis

**Challenge 8: Causality vs. Correlation**
- **Problem**: Low VLE activity might not *cause* poor grades; both could be symptoms of deeper issue (illness, family crisis)
- **Solution**: Model identifies *associations*, not causes
- **Mitigation**:
  - Clearly label predictions as "early warning" not "deterministic"
  - Encourage lecturers to investigate reasons, not just respond mechanically
  - Use predictions as prompts for conversation, not autonomous decision-making
  - Document limitations in thesis

**Challenge 9: Data Privacy and Compliance**
- **Problem**: Student data is sensitive; must comply with privacy laws (GDPR, local regulations)
- **Mitigation**:
  - Implement role-based access control (users see only authorized data)
  - Maintain audit logs (track who accessed what, when)
  - Minimize data collection (only academic data needed)
  - Anonymize data for research/publication
  - Include privacy policy and consent process

**Challenge 10: Limited Historical Data Initially**
- **Problem**: New institution may have small or incomplete dataset
- **Solution**: Start with OULAD as baseline model; fine-tune on local data
- **Mitigation**:
  - Use transfer learning: train on OULAD, retrain on institution's data
  - Document model uncertainty with small datasets
  - Gradually improve as more data accumulates
  - Validate on each new cohort before deployment

---

## 12. REALISTIC DEVELOPMENT ROADMAP

### Phase 1: Foundation & Data Infrastructure (Weeks 1-3)
**Goals**: Setup project and data handling

**Tasks**:
- [ ] Set up Django project, PostgreSQL database, git repository
- [ ] Design normalized database schema (students, enrollments, assessments, submissions, vle_interactions, predictions, alerts, audit_logs)
- [ ] Write Django ORM models for all tables
- [ ] Implement OULAD CSV import pipeline with validation
- [ ] Create data management scripts (load OULAD, compute day-28 features, generate synthetic data)
- [ ] Write database documentation and migrations

**Deliverables**:
- Django project with PostgreSQL backend working
- OULAD CSV import functional with error reporting
- Day-28 feature computation pipeline tested
- Database migrations and documentation

### Phase 2: Authentication & Core API (Weeks 4-5)
**Goals**: Build authentication, authorization, and core API

**Tasks**:
- [ ] Implement user authentication (login/logout) using Django built-in
- [ ] Implement role-based access control (Lecturer vs. Administrator roles)
- [ ] Build RESTful API endpoints:
  - GET /api/students/ (list students for lecturer's courses)
  - GET /api/predictions/{enrollment_id}/ (get prediction data)
  - GET /api/dashboard/lecturer/ (dashboard data)
  - GET /api/dashboard/admin/ (admin dashboard)
  - GET /api/alerts/ (alerts for user)
  - POST /api/alerts/{alert_id}/acknowledge/ (mark alert)
- [ ] Implement audit logging (all data access logged)
- [ ] Write API documentation

**Deliverables**:
- Secure authentication system (bcrypt passwords, Django sessions)
- Role-based access control verified
- Complete backend API
- API documentation (swagger/postman)

### Phase 3: Machine Learning Pipeline (Weeks 6-8)
**Goals**: Build ML model and prediction system

**Tasks**:
- [x] Load OULAD dataset (studentInfo, assessments, studentAssessment, studentVLE) *(loaded in Phases 1B.2a/1B.2b)*
- [ ] Implement day-28 feature engineering (candidate feature set computed; 7 primary-baseline features)
- [ ] Data cleaning: remove students with early withdrawal, handle missing values
- [ ] Split data: 80% training, 20% test (grouped by student to prevent leakage)
- [ ] Train Logistic Regression model on training set
- [ ] Evaluate on test set: compute AUC, precision, recall, F1-score, feature importance
- [ ] Optionally train Random Forest for comparison
- [ ] Document model performance metrics
- [ ] Serialize model to pkl file, save features metadata

**Deliverables**:
- Trained ML model (Logistic Regression)
- Feature engineering code (fully tested)
- Model performance report (AUC, precision, recall, etc.)
- Model files and metadata (serialized models, feature config)

### Phase 4: Frontend - Dashboards (Weeks 9-11)
**Goals**: Build user interfaces for lecturers and administrators

**Tasks**:
- [ ] Design Lecturer Dashboard UI:
  - Class overview (risk distribution pie chart, at-risk count)
  - Student list table (sortable by name, risk, probability)
  - Individual student detail view (prediction, factors, history)
  - Alert summary
- [ ] Design Administrator Dashboard UI:
  - Institution statistics (total students, at-risk count)
  - Course comparison (risk by course)
  - Trend analysis (risk over time)
- [ ] Integrate Chart.js for visualizations
- [ ] Implement responsive design (desktop/tablet)
- [ ] Connect frontend to backend API
- [ ] Test all dashboard views with real and synthetic data

**Deliverables**:
- Fully functional Lecturer Dashboard
- Fully functional Administrator Dashboard
- Responsive UI/UX documentation

### Phase 5: Alerts and Notifications (Week 12)
**Goals**: Implement early-warning alert system

**Tasks**:
- [ ] Design alert trigger logic (when does student transition to High Risk?)
- [ ] Implement alert generation (compute risk category, check for transitions)
- [ ] Build alert notification UI (notification list, acknowledgment)
- [ ] Add alert history and tracking
- [ ] Test alert workflow end-to-end

**Deliverables**:
- Functional alert system
- Alert dashboard for lecturers

### Phase 6: Reporting and Export (Week 13)
**Goals**: Add report generation and data export

**Tasks**:
- [ ] Implement CSV export for student lists (filtered by course/risk/date)
- [ ] Implement PDF report generation (using reportlab or similar)
- [ ] Add date range and filter selection
- [ ] Enforce role-based export restrictions (lecturers export own courses only)

**Deliverables**:
- CSV export functionality
- PDF report generation

### Phase 7: Testing and Refinement (Week 14)
**Goals**: Test all functionality, fix bugs, security audit

**Tasks**:
- [ ] Unit testing (backend logic, ML predictions)
- [ ] Integration testing (API endpoints, database queries, full workflows)
- [ ] User acceptance testing (ask test users for feedback)
- [ ] Security audit (password handling, SQL injection prevention, XSS protection, audit logs)
- [ ] Performance testing (load test with 500 students)
- [ ] Bug fixes and optimization

**Deliverables**:
- Test suite (target >80% code coverage)
- Security audit report
- Known issues documented

### Phase 8: Documentation and Deployment (Week 15)
**Goals**: Complete documentation and prepare for deployment

**Tasks**:
- [ ] Write comprehensive technical documentation (architecture, data model, API)
- [ ] Write ML methodology document (feature engineering, model training, evaluation)
- [ ] Create user guide for lecturers (screenshots, step-by-step)
- [ ] Create user guide for administrators (settings, retraining, maintenance)
- [ ] Create deployment guide (server setup, environment config, database migration)
- [ ] Write thesis/report
- [ ] Prepare presentation slides
- [ ] Setup local deployment for demonstration

**Deliverables**:
- Complete project documentation
- Deployment guide with setup instructions
- User guides (lecturer, admin)
- Thesis/final report
- Working demo setup

### Timeline Summary
```
Week  1-3    : Database & data import
Week  4-5    : Auth & API
Week  6-8    : ML pipeline
Week  9-11   : Dashboards
Week  12     : Alerts
Week  13     : Reporting
Week  14     : Testing & security
Week  15     : Documentation & demo
```

**Total Duration**: ~15 weeks (typical 1-semester final project)

---

## 13. REMAINING ASSUMPTIONS AND CLARIFICATIONS

### 13.1 Key Assumptions

**A1: Availability of OULAD Data**
- Assumption: OULAD dataset can be downloaded from UCI Machine Learning Repository
- Status: Confirmed; available CC-BY 4.0 licensed

**A2: Score Release Timing**
- Assumption: Assessment scores are released by day 28 (or at least some early submission scores are)
- Status: **Needs confirmation at target institution**
- Action: Check with institution: when are early assessment scores released?

**A3: Day-28 Prediction Window is Feasible**
- Assumption: Can make meaningful predictions by end of week 4
- Status: Confirmed by research (Wu et al., 2026 achieved AUC 0.75 by day 28)

**A4: Model Retraining Feasible**
- Assumption: Institution can provide updated student data periodically for model retraining
- Status: **Needs confirmation**
- Action: Discuss data availability and update frequency with institution

**A5: Role-Based Access Control Sufficient**
- Assumption: Lecturers only need to see their own course students
- Status: **Needs confirmation**
- Action: Confirm with academic staff that this permission model is appropriate

**A6: Risk Definition Appropriate**
- Assumption: "Fail or Withdrawal" is the correct target outcome for intervention
- Status: **Needs confirmation**
- Action: Discuss with institution: should "Fail" and "Withdrawal" be treated separately?

### 13.2 Decisions Requiring Clarification (Before Implementation)

| Decision | Current Proposal | Action Required |
|----------|---|---|
| **Score availability at day 28** | Assume scores released; test without scores as fallback | Contact institution: When are early submission scores released? |
| **Risk thresholds** | Low: 0-33%, Med: 34-66%, High: 67-100% | Confirm with academic staff; make configurable |
| **Alert frequency** | Alert once per risk transition + daily digest | How often should lecturers receive alerts? |
| **Historical data display** | Show last 4 weeks of trends (if available) | How much history is useful? |
| **Model selection** | Logistic Regression as primary | Acceptable or should evaluate others? |
| **Demographic data use** | Excluded from scoring (privacy minimization) | Confirm this is acceptable/desired |
| **Retraining frequency** | End of semester | How often should model be retrained? |
| **Explanation depth** | 2-3 top factors | Should all features be shown? |
| **Deployment target** | Single server deployment | Multi-institution support needed? |

### 13.3 Out of Scope (Explicitly Excluded)

1. **Deep Learning**: Complex neural networks are overkill; Scikit-learn sufficient and more interpretable
2. **Microservices**: Single, monolithic Django app keeps it simple and deployable
3. **Kubernetes**: Too complex; direct Linux deployment or simple Docker acceptable
4. **Facial Recognition or Biometric Analysis**: Unnecessary and raises privacy concerns
5. **Blockchain**: Not applicable to this problem
6. **Real-time Streaming Data**: Batch processing after grades entered is sufficient
7. **Mobile App**: Web dashboard responsive; dedicated app not needed
8. **Multi-language Support**: English-only initially
9. **AI Chatbot or NLP**: Not relevant to this system
10. **Automated Decision-Making**: System provides recommendations; humans make decisions

---

## SUMMARY AND NEXT STEPS

This revised project plan is now:

✅ **Technically realistic**: Based on actual OULAD structure and peer-reviewed research
✅ **Academically defensible**: Data leakage prevented, outcome variable justified, limitations acknowledged
✅ **Manageable for 1-semester project**: 15-week roadmap with clear phases
✅ **Ethically grounded**: Privacy minimization, fairness audit built in, limitations documented
✅ **Architecturally simple**: Single Django app, no unnecessary complexity

### Critical Next Steps (Before Implementation):

1. **Clarify institutional requirements** (Section 13.2):
   - Score release timing by day 28?
   - Appropriate risk category definitions?
   - Retraining frequency and data availability?

2. **Review assumptions with academic advisors**:
   - Is "Fail or Withdrawal" the right outcome to predict?
   - Are role-based access controls appropriate?
   - Acceptable to exclude demographic data from scoring?

3. **Confirm OULAD usage**:
   - Download OULAD dataset and verify structure
   - Inspect actual feature distributions
   - Confirm reproducibility of day-28 prediction window

4. **Lock down timeline**:
   - Does 15-week roadmap fit your project deadline?
   - Any phases that need acceleration or extension?

5. **Assign team roles** (if applicable):
   - Who leads frontend? ML? Database? Testing?
   - Regular check-in schedule?

---

## REFERENCES

Wu, M., Jia, J., & Pham, T. T. (2026). Early warning of academic risk from the first four weeks of online learning activity and assessment performance: A leakage-controlled, demographic-data-minimizing study on the OULAD benchmark. *Frontiers in Education*, 11, 1917092. https://doi.org/10.3389/feduc.2026.1917092

Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). Open university learning analytics dataset. *Scientific Data*, 4, 170171. https://doi.org/10.1038/sdata.2017.171

---

**Document version**: 2.0 (Revised Phase 1 Review)
**Date**: 25 November 2026
**Status**: Ready for implementation review and approval
