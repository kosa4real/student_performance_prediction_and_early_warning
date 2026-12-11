# AI-Powered Student Academic Performance Prediction and Early-Warning System
## Bachelor's Final-Year Project - Planning & Documentation

---

## 🚀 Quick Start (Phase 1A.1 Implementation)

### Prerequisites
- Python 3.12+ (3.13 preferred for new environments; current local venv uses Python 3.14.4)
- PostgreSQL 16+ (tested with PostgreSQL 16.15)
- Git
- pip

### Environment Setup

1. **Create and activate virtual environment:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your PostgreSQL credentials if needed
   ```

4. **Configure PostgreSQL database:**
   ```bash
   # Connect as postgres superuser
   psql -U postgres -h localhost
   
   # Execute the following SQL commands (use a strong local password):
   CREATE USER student_prediction_user WITH PASSWORD '<set-a-strong-password>';
   CREATE DATABASE student_prediction_db OWNER student_prediction_user;
   GRANT ALL PRIVILEGES ON DATABASE student_prediction_db TO student_prediction_user;
   
   # Exit psql: \q
   ```
   Then set the same password in `.env` as `DB_PASSWORD`. Do not commit real credentials.

5. **Run migrations:**
   ```bash
   python manage.py migrate
   ```

6. **Start development server:**
   ```bash
   python manage.py runserver
   ```
   
   Server will be available at: `http://localhost:8000/`

### Technology Stack

| Component | Version | Purpose |
|-----------|---------|---------|
| Django | 5.2.20 LTS (latest compatible 5.2.x security patch) | Web framework |
| Django REST Framework | 3.18.3 | REST API |
| PostgreSQL | 16+ | Database |
| Psycopg | 3.3.9 | PostgreSQL adapter |
| Python-dotenv | 1.2.4 | Environment variables |

### Project Structure

```
.
├── manage.py              # Django management script
├── requirements.txt       # Python dependencies
├── .env                   # Environment variables (not in Git)
├── .env.example          # Template for environment variables
├── .gitignore            # Git exclusions
│
├── student_prediction/   # Django project settings
│   ├── settings.py       # Configuration
│   ├── urls.py          # URL routing
│   ├── asgi.py          # ASGI config
│   └── wsgi.py          # WSGI config
│
├── accounts/            # User authentication & management
├── academics/           # Student, course data models
├── predictions/         # ML model & predictions
├── dashboard/           # Web UI views
├── api/                 # REST API endpoints
│
├── templates/           # HTML templates
├── static/              # CSS, JavaScript, images
│   ├── css/
│   ├── js/
│   └── images/
│
├── datasets/            # OULAD data (not in Git)
│   ├── raw/            # Original CSV files
│   └── processed/      # Computed features
│
├── ml/                  # ML scripts & utilities
├── model_artifacts/     # Trained models (not in Git)
└── docs/               # Documentation
```

### Database Configuration

- **Engine**: PostgreSQL (not SQLite)
- **Database**: `student_prediction_db`
- **User**: `student_prediction_user` (local dev credential; see `.env`)
- **Host**: `localhost`
- **Port**: `5432`
- **Connection via**: Environment variables in `.env`

All credentials are loaded from `.env` using `python-dotenv`. The file `.env` is excluded from Git for security.

### Verification Commands

```bash
# Check Django configuration
python manage.py check

# View database tables
python manage.py shell -c "from django.db import connection; cursor = connection.cursor(); cursor.execute(\"SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name;\"); print([row[0] for row in cursor.fetchall()])"

# Test PostgreSQL connection
python manage.py shell -c "from django.db import connection; cursor = connection.cursor(); cursor.execute('SELECT version();'); print(cursor.fetchone()[0])"

# Run tests (currently none)
python manage.py test
```

---

## 📋 Project Documents

### 1. **PROJECT_PLAN.md** (Main Document)
Complete revised project plan incorporating Phase 1 review feedback.

**Sections**:
- Executive Summary (key revisions)
- Problem Statement & Objectives
- Functional & Non-Functional Requirements
- User Roles and Responsibilities
- **NEW: Section 5B - OULAD Dataset Structure & Feature Mapping**
- System Modules & Architecture
- Machine Learning Workflow (with leakage prevention)
- Expected Inputs/Outputs
- Technical & Academic Challenges
- 15-Week Development Roadmap
- Assumptions & Clarifications for Stakeholders

**Use this for**: Complete reference during implementation; share with advisors; clarify requirements

### 2. **REVISIONS_SUMMARY.md** (What Changed)
High-level summary of all revisions made in Phase 1 review.

**Coverage**:
- 10 major areas revised
- Changes explained with justification
- Research citations (Wu et al., 2026)
- Key takeaways
- Next steps for approval

**Use this for**: Quick understanding of revisions; executive summary for stakeholders; before/after comparison

---

## 🔍 Key Changes from Initial Plan

| Area | Initial | Revised | Impact |
|------|---------|---------|--------|
| **Prediction target** | Vague "< 60%" | Binary: Fail + Withdrawal | Specific, defensible, empirically grounded |
| **Features** | Invented fields | Real OULAD structure (10 features) | Actually implementable |
| **Leakage prevention** | Not addressed | Day-28 window + grouped splitting | Realistic performance estimates |
| **Demographic data** | Vague mention | Explicitly excluded | Privacy-by-design |
| **Model performance** | "70-80% accuracy promised" | "0.70-0.75 AUC expected" | Realistic, backed by research |
| **Architecture** | Celery + Docker + JWT | Single Django app + PostgreSQL | Appropriate for academic project |
| **Data handling** | OULAD + synthetic mixed | Explicitly separated | Avoids contamination |

---

## 🎯 Critical Decisions Made

### 1. Prediction Target: "Fail or Withdrawal"
**Definition**: Binary classification at day 28
- **At-risk (1)**: Students predicted to fail (< 60%) or withdraw
- **Not at-risk (0)**: Students predicted to pass (60-79%) or earn distinction (≥ 80%)

**Why combined?**
- Both negative outcomes requiring intervention
- Together represent 52.8% of cohort (highly imbalanced; supports early warning)
- Explicit outcome available in OULAD's `final_result` field

**Base rate after exclusion**: 44.2% at-risk (27,553 students after removing day-28 withdrawals)

### 2. 10 Behavioral Features (All Computable by Day 28)
1. Total VLE clicks
2. Active days (regularity > volume)
3. Distinct resources accessed
4. Distinct activity types
5. Weekly click trend (direction of engagement)
6. Zero VLE activity flag (strong signal)
7. Early assessments submitted (doesn't require grade release)
8. Mean assessment score (conditional; test with/without)
9. Number of assessments due (optional; workload)
10. Pre-course activity (optional; warm-up)

**What we DON'T use**: Gender, age, socioeconomic status (privacy minimization)

### 3. Day 28 Prediction Window
**Why week 4?**
- Early enough for intervention to matter
- Late enough for behavioral signal to accumulate
- Empirically validated: Wu et al., 2026 achieved AUC 0.75 by day 28

**Data leakage prevention**:
- Exclude students who unregistered before day 28 (outcome already determined)
- Use only information available by day 28
- Split train/test grouped by student (not random rows)
- Fit preprocessing only on training set

### 4. Logistic Regression as Primary Model
**Why?**
- Interpretable: Outputs probability 0-1; coefficients show feature impact
- Fast: Trains in seconds; predicts instantly
- Calibrated: Probabilities have real meaning (not just scores)
- Research-backed: Comparable to complex models on OULAD with day-28 window

**Secondary**: Random Forest for comparison and feature importance

**What we DON'T use**: Deep learning (unnecessary complexity), ensemble stacking (overkill for this problem)

### 5. Simplified Architecture: Single Django App
**Included**:
- ✅ Django + Django REST Framework
- ✅ PostgreSQL
- ✅ Scikit-learn
- ✅ Bootstrap + Chart.js
- ✅ Django built-in authentication (not JWT)

**NOT included**:
- ❌ Celery: Batch processing sufficient
- ❌ Docker/Kubernetes: Direct Linux deployment acceptable
- ❌ Microservices: Single coherent app simpler for academic project
- ❌ gRPC/Kafka: Real-time streaming unnecessary

**Rationale**: Demonstrate software engineering fundamentals, not enterprise infrastructure

### 6. Privacy by Design
**Demographics excluded from prediction model**:
- Gender, age, region, socioeconomic status (IMD band), education level
- **Why**: Data minimization per GDPR; research shows behavior outperforms demographics
- **Effect**: Slightly lower AUC (~0.024 cost per Wu et al., 2026) but more defensible

**Features used instead**: Actionable behavior (can intervene) vs. inactionable demographics (cannot change)

**Fairness audit built-in**: Monitor subgroup performance; document disparities

---

## 🏗️ 15-Week Development Roadmap

| Phase | Week | Focus | Output |
|-------|------|-------|--------|
| **1** | 1-3 | Database, data import | OULAD imported, features computed |
| **2** | 4-5 | Auth, API | Secure authentication, REST endpoints |
| **3** | 6-8 | ML pipeline | Trained model, performance report |
| **4** | 9-11 | Dashboards | Lecturer & admin UIs functional |
| **5** | 12 | Alerts | Alert system working |
| **6** | 13 | Reporting | Export and report generation |
| **7** | 14 | Testing & Security | Tests, security audit, bug fixes |
| **8** | 15 | Documentation | Docs, guides, deployment setup |

---

## ❓ Clarifications Needed from Institution

Before starting implementation, confirm with academic advisors/stakeholders:

1. **Score release timing**: When are early assessment scores available? (Affects score feature feasibility)
2. **Target outcome**: Is "Fail or Withdrawal" the right definition of at-risk?
3. **Demographic exclusion**: Acceptable to exclude demographics from prediction model?
4. **Data availability**: Can institution provide updated student data for model retraining?
5. **Role-based access**: Are role-based permissions (Lecturer sees only own course) sufficient?
6. **Retraining frequency**: How often should model be retrained?

---

## 📚 Research & References

**Primary reference**: Wu, M., Jia, J., & Pham, T. T. (2026). Early warning of academic risk from the first four weeks of online learning activity and assessment performance: A leakage-controlled, demographic-data-minimizing study on the OULAD benchmark. *Frontiers in Education*, 11, 1917092.

**Dataset**: Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). Open university learning analytics dataset. *Scientific Data*, 4, 170171.

**Key insights from research**:
- Day-28 prediction is feasible; AUC 0.70-0.75 achievable
- VLE engagement + early assessment scores are dominant signals
- Behavioral features outperform demographics
- Student-grouped splitting prevents unrealistic performance estimates
- Early assessment score release date not recorded; must test conservatively

---

## ✅ Project Status

**Phase 1 (Planning)**: ✅ COMPLETE
- Requirements analyzed
- Dataset structure verified
- Architecture designed
- Roadmap detailed
- Assumptions documented

**Phase 2-8 (Implementation)**: 🔄 READY TO START
- All planning documents complete
- Stakeholder clarifications needed (see above)
- Ready for code start

---

## 📖 How to Use These Documents

**For you (developer)**:
1. Read PROJECT_PLAN.md Section 5B (OULAD structure) first
2. Refer to Section 8 (ML workflow) during data engineering
3. Follow Section 12 (roadmap) for phase-by-phase implementation
4. Check Section 13 (assumptions) if uncertain about decisions

**For your advisors**:
1. Read REVISIONS_SUMMARY.md for quick overview
2. Review PROJECT_PLAN.md Sections 1-4 (problem, objectives, requirements)
3. Provide feedback on Section 13 (clarifications needed)

**For your institution/stakeholders**:
1. Share REVISIONS_SUMMARY.md as executive summary
2. Review PROJECT_PLAN.md Section 5 (user roles) and Section 3 (what system does)
3. Confirm clarifications in Section 13 before implementation starts

---

## 📝 Document Versions

| Version | Date | Status | Changes |
|---------|------|--------|---------|
| 1.0 | Before 25 Nov | Initial Plan | Baseline (not in use) |
| 2.0 | 25 Nov 2026 | Current | Phase 1 Review revisions (THIS VERSION) |

---

**Next milestone**: Stakeholder review and approval of Section 13 clarifications

**Expected timeline**: Implementation starts after clarifications confirmed (estimated 24-48 hours)

---

For questions, refer to the detailed sections of PROJECT_PLAN.md or contact your project advisor.
