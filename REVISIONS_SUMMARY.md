# PROJECT_PLAN Revisions - Phase 1 Review Summary

**Date**: 25 November 2026  
**Status**: Complete - Ready for implementation

---

## Changes Made in Response to Phase 1 Review

### 1. Dataset Strategy (Section 2.1)
**Initial**: Vague mention of "OULAD + synthetic"  
**Revised to**: Clear separation of concerns
- OULAD used exclusively for ML training/validation (real-world research)
- Synthetic data marked distinctly; used only for UI testing and demonstration
- Explicit rule: Never mix synthetic and OULAD outcomes when reporting model performance

**Research basis**: Wu et al., 2026; standard data science practice for avoiding contaminated evaluation

---

### 2. Prediction Target (Section 5B.2)
**Initial**: "Assumed < 60% = at-risk; not investigated"  
**Revised to**: Data-driven specification based on OULAD analysis

**New target**: Binary classification
- **At-risk (1)**: "Fail" (< 60%) OR "Withdrawal" (student withdrew)
- **Not at-risk (0)**: "Pass" (60-79%) OR "Distinction" (≥ 80%)

**Justification**:
- Both Fail and Withdrawal are negative outcomes requiring intervention
- Together represent 52.8% of cohort (highly imbalanced; supports early warning)
- Real outcome variable directly available in OULAD's `final_result` field
- Alternative targets (withdrawal only, failure only) analyzed separately for research interest

**Analytic sample after day-28 exclusion**: 27,553 enrollments (removed 5,040 who withdrew before prediction point)

---

### 3. Feature Availability & Mapping (NEW Section 5B.3-5B.4)
**Initial**: "Proposed features" with attendance, CA scores, GPA (many not in OULAD)  
**Revised to**: Detailed feature mapping table with actual OULAD fields

**Features confirmed in OULAD**:
✅ VLE click logs (10.6M records)  
✅ Assessment submissions and scores  
✅ Active days, distinct resources, activity types  
✅ Submission timing and score data  

**Features NOT in OULAD** (explicitly noted):
❌ Class attendance (distance education; not applicable)  
❌ Continuous assessment scores (not separately coded)  
❌ Lecture attendance, forum participation separately  
❌ Prior GPA (only prior attempt count available)  

**Features excluded for privacy** (available but not used in model):
⚠️ Gender, age, region, socioeconomic status (IMD band), education level  
Rationale: Data minimization per GDPR principles; research shows behavior outperforms demographics

**Result**: 10 behavioral features, all computable by day 28, all present in OULAD

---

### 4. Data Leakage Prevention (NEW Section 8.5)
**Initial**: Not explicitly addressed  
**Revised to**: Comprehensive leakage prevention strategy

**Key protections**:
1. **Student-grouped splitting**: Train/test split by student ID, not random rows
   - Prevents: Same student appearing in both sets
   - Cost: Slightly reduced training data (but more realistic evaluation)

2. **Day-28 prediction window enforcement**: All features computed only from days 0-28
   - Prevents: Using information unavailable at prediction time
   - Excludes: Students who unregistered before day 28 (outcome already determined)

3. **Preprocessing isolation**: Scaling, imputation fitted only on training set
   - Prevents: Leaking training statistics to test set
   - Implementation: Fit scaler/imputer on X_train, apply to X_test

4. **Conservative score feature**: Test models with and without early assessment scores
   - Issue: OULAD records submission date + final score, but NOT score-release date
   - Solution: Train two models—one using scores (optimistic), one without (conservative)

**Expected impact**: Realistic but slightly lower AUC (~0.70-0.75 vs. 0.80+ from studies with leakage)

**Research basis**: Wu et al., 2026 demonstrated 15.7% of test records contaminated by record-level splitting on OULAD

---

### 5. Model Evaluation (Section 8.4)
**Initial**: "Promise 70-80% accuracy; don't fabricate results"  
**Revised to**: Specific, empirically-grounded evaluation methodology

**Primary metrics** (beyond accuracy):
- **AUC-ROC**: 0.70-0.75 expected (from Wu et al., 2026 research)
- **Precision @ top-5%**: % of flagged students truly at-risk (targeting ~80-90%)
- **Recall @ top-20%**: % of all at-risk students captured by top 20% list (targeting ~35-40%)
- **Feature importance**: Rank features by contribution to predictions

**Why precision/recall matter more than accuracy**:
- Lecturers have limited time; must prioritize highest-risk students
- Precision tells them: "Of the 50 students I flag, how many really need help?"
- Recall tells them: "Of 1000 at-risk students, how many will I catch with my list of 500?"

**Model comparison**: Logistic Regression (primary; interpretable) vs. Random Forest (secondary; for comparison)

**Expected vs. fantasy**:
- ✅ Empirically grounded: Based on peer-reviewed OULAD research
- ✅ Realistic: Accounts for day-28 window, score release, group leakage
- ❌ NOT guaranteed: Actual performance depends on target institution's data

---

### 6. Risk Scores and Explanations (Section 3.2, 9.2)
**Initial**: "Risk score 0-100; confidence 0-100%"  
**Revised to**: Clear distinction between probability, category, and confidence

**Three separate concepts**:

1. **Predicted probability** (0-1 or 0-100%): Direct output of Logistic Regression
   - Interpretation: "Model thinks there's 72% chance of failure/withdrawal"
   - **NOT a guarantee**, just a probability estimate

2. **Risk category** (Low/Medium/High): Derived from probability thresholds
   - Low Risk: 0-33% probability
   - Medium Risk: 34-66% probability
   - High Risk: 67-100% probability
   - Defensible? Yes—based on research on OULAD decision thresholds

3. **Model confidence** (0-100%): Measure of calibration/uncertainty
   - How well-calibrated is this model on this specific data?
   - Computed separately; not the same as probability

**Explanation of predictions**:
- Top 3-5 contributing factors (e.g., "No VLE activity", "Zero early submissions")
- Computed via permutation feature importance
- Simple and actionable for lecturers

**Key language change**: "Early warning indicator" (not "prediction") to emphasize uncertainty and human agency

---

### 7. Architecture Simplification (Section 7)
**Initial**: Django + Celery + Docker + JWT + optional microservices  
**Revised to**: Single Django app, PostgreSQL, Scikit-learn only

**What's IN**:
- ✅ Django REST Framework (REST API)
- ✅ PostgreSQL (relational database)
- ✅ Scikit-learn (ML models)
- ✅ Pandas + NumPy (feature engineering)
- ✅ Bootstrap + Chart.js (frontend)
- ✅ Django built-in authentication (not JWT)

**What's OUT (explicitly removed)**:
- ❌ Celery: Batch processing after grades entered; async not needed
- ❌ Docker/Kubernetes: Overkill for academic project; direct Linux deployment acceptable
- ❌ JWT: Django sessions sufficient; unnecessary complexity
- ❌ Microservices: Single coherent app simpler to understand and deploy
- ❌ gRPC/Kafka: Real-time streaming unnecessary
- ❌ Deep learning: Scikit-learn more interpretable; no business case for complex models

**Rationale**: Bachelor's final-year project should demonstrate software engineering fundamentals, not enterprise infrastructure

---

### 8. Security and Privacy (Section 4.4, 6.5)
**Initial**: Generic security checklist  
**Revised to**: Specific, implementable security measures

**What's explicitly NOT done**:
- ❌ Demographic profiling: Gender, age, socioeconomic status NOT used in prediction model
- ❌ Surveillance: No facial recognition, biometric analysis, or invasive tracking

**What IS done**:
- ✅ Bcrypt password hashing (Django default)
- ✅ Role-based access control: Lecturers see only their courses; full RBAC at API layer
- ✅ Audit logging: All data access logged (user, action, resource, timestamp)
- ✅ Data minimization: Collect only academic data needed for prediction

**Privacy principles**:
- Actionable vs. inactionable features: Use behavior (can change) not demographics (cannot change)
- Fairness audit built-in: Monitor subgroup performance; document disparities
- Transparency: Document model assumptions and limitations
- User consent: Include privacy policy; explain analytics to students

---

### 9. Development Roadmap Refinement (Section 11)
**Initial**: Generic 15-week phase breakdown  
**Revised to**: Specific tasks, dependencies, and deliverables per phase

**Key changes**:
- Phase 1: Focus on data infrastructure + OULAD import (not just generic database setup)
- Phase 3: Explicit emphasis on leakage prevention in ML pipeline
- Phase 7: Security audit as separate step (not afterthought)
- Phase 8: Explicit documentation of ML methodology and deployment guide

**Timeline remains realistic**: 15 weeks, but with clearer task breakdown

---

### 10. Assumptions and Clarifications (Section 13)
**Initial**: Vague list of assumptions  
**Revised to**: Actionable clarification questions

**Decisions requiring institutional input**:
1. When are early assessment scores released? (Affects score feature feasibility)
2. What is "failure" at your institution? (Confirm definition of at-risk)
3. Are role-based permissions sufficient? (Confirm access control model)
4. How often can/should model be retrained? (Data availability, frequency)
5. Should withdrawal and failure be treated separately or combined?

**Clarifications made explicit**: Demographic exclusion, day-28 window, synthetic data use, model performance expectations

---

## Key Takeaways

### What's Stronger in Revised Plan:
✅ **Grounded in real data**: All claims about OULAD structure verified  
✅ **Research-backed**: Citations to Wu et al., 2026 peer review on OULAD early warning  
✅ **Leakage prevention**: Specific code patterns to avoid data leakage  
✅ **Realistic performance expectations**: "0.70-0.75 AUC expected" (not "90% accuracy")  
✅ **Privacy by design**: Demographic data excluded, audit logging built-in  
✅ **Architecturally simple**: Single app, no unnecessary technology

### What's Changed Most:
1. **Outcome definition**: Now specific and justified (Fail + Withdrawal)
2. **Feature list**: Now mapped to actual OULAD fields (not invented)
3. **Prediction window**: Day 28 with strict data-availability controls (not vague "early")
4. **Data leakage**: Addressed explicitly with prevention strategies (not ignored)
5. **Performance evaluation**: Precision/recall at operational thresholds (not just AUC)
6. **Privacy**: Demographic exclusion explicit (not assumed)

---

## Next Steps for Approval

Before implementation, confirm with advisors/stakeholders:

1. **Institution-specific questions** (Section 13.2):
   - Score release timing by day 28?
   - Appropriate target outcome (Fail + Withdrawal)?
   - Acceptable to exclude demographics from scoring?

2. **Timeline fit**:
   - Does 15-week roadmap align with your project deadline?
   - Any phases that need acceleration?

3. **Resource constraints**:
   - Solo developer or team?
   - Access to OULAD dataset?
   - Realistic testing environment (actual institution data)?

---

**Revised Plan Status**: ✅ Technically complete, academically defensible, ready for stakeholder review and implementation planning

For questions or further refinement, refer to specific sections of PROJECT_PLAN.md
