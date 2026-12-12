# OULAD Dataset Exploration and Verification (Phase 1B.1)

**Date of exploration:** 2026-12-11  
**Raw data location:** `datasets/raw/oulad/`  
**Machine-readable profile:** `datasets/processed/oulad_profile.json`  
**Reproduction script:** `scripts/explore_oulad.py`

All statistics in this document were produced from the actual downloaded CSV files.
They are **not** copied from the planning document or from published summaries.
The exploration script is read-only: it does not modify the raw CSVs, does not
import records into PostgreSQL, and does not update `is_in_analytic_sample`.

---

## 1. Dataset description and citation

The Open University Learning Analytics Dataset (OULAD) contains anonymised data
about students, their registrations, assessment submissions, and interactions
with the virtual learning environment (VLE) for seven modules and 22 module
presentations in 2013 and 2014.

### Source and verification

| Item | Value |
|---|---|
| Dataset | Open University Learning Analytics Dataset (OULAD) |
| Primary source | UCI Machine Learning Repository, dataset 349 |
| UCI URL | https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset |
| Alternative official source | https://analyse.kmi.open.ac.uk/open_dataset/ |
| Official archive used for verification | `open+university+learning+analytics+dataset.zip` (44.6 MB) |
| Archive SHA-256 | `f2ed1902616c1fe8d2824d872c0b7d2d72be435bf0124d077044fe4be2c6d3e4` |
| Download/verification date | 2026-12-11 |
| License | Creative Commons Attribution 4.0 International (CC BY 4.0) |
| Citation | Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). *Open University Learning Analytics dataset*. Scientific Data, 4, 170171. https://doi.org/10.1038/sdata.2017.171 |
| UCI DOI | https://doi.org/10.24432/C5KK69 |

The seven expected CSV files were already present in `datasets/raw/oulad/`.
To verify that they were genuine, the official UCI archive was downloaded to a
temporary directory on 2026-12-11 and every file was compared byte-for-byte
using SHA-256. **All seven files match the official archive exactly.** The raw
files were not modified during verification.

### Dataset files and checksums

| File | Rows | Columns | Size | SHA-256 |
|---|---:|---:|---:|---|
| `courses.csv` | 22 | 3 | 526 B | `4f16eee7454b15e109b0a21a0e43be820e6846ed6f9301bb7feb5ab5ad737a75` |
| `studentInfo.csv` | 32,593 | 12 | 3.3 MB | `815fbc3e2de29f79900bc63f0345a35db62c9146afaa1d86e7107b8b3beffc60` |
| `studentRegistration.csv` | 32,593 | 5 | 1.1 MB | `bbc87a0de1fe2a9ec6decce1ca6c1a02cf17b54ad3bdcc673fc6413b41c61d47` |
| `assessments.csv` | 206 | 6 | 8.0 KB | `9ce92381e4a0ac457f8e251b2eb2c179ed51e023ab30d1d671a0268bd62316ba` |
| `studentAssessment.csv` | 173,912 | 5 | 5.4 MB | `b1839e17618a5de36b6d189a242d3123f7939a56c8c9ccef0c17b9199c614a6b` |
| `vle.csv` | 6,364 | 6 | 264.3 KB | `d7a146497edd0e47ef536144b58796c07b554002d3753e848b8e4cd8a56f4c38` |
| `studentVle.csv` | 10,655,280 | 6 | 432.8 MB | `52668253d876c5becbcb72185977152700cecab2942aca807fecc3dd54b937f0` |

The row counts match the published OULAD documentation. The raw files are
excluded from Git by `.gitignore` (`datasets/raw/*` and `datasets/raw/oulad/`).

---

## 2. Data dictionary

The descriptions below follow `OULAD.names` and the published OULAD
documentation. One small source difference is noted: the actual
`courses.csv` header is `module_presentation_length`, while `OULAD.names`
describes it as `length`.

### 2.1 `courses.csv`

| Column | Type | Description |
|---|---|---|
| `code_module` | nominal | Module code (e.g. `AAA`). |
| `code_presentation` | nominal | Presentation code: year plus `B` (February) or `J` (October), e.g. `2013J`. |
| `module_presentation_length` | integer (days) | Length of the module presentation. |

### 2.2 `studentInfo.csv`

| Column | Type | Description |
|---|---|---|
| `code_module` | nominal | Module code. |
| `code_presentation` | nominal | Presentation code. |
| `id_student` | integer | Anonymised student identifier. |
| `gender` | nominal | Student gender. **Not used in the prediction model.** |
| `region` | nominal | Student's region. **Not used in the prediction model.** |
| `highest_education` | nominal | Highest education level on entry. **Not used in the prediction model.** |
| `imd_band` | nominal | Index of Multiple Deprivation band. **Not used in the prediction model.** |
| `age_band` | nominal | Age band. **Not used in the prediction model.** |
| `num_of_prev_attempts` | integer | Number of previous attempts of this module. |
| `studied_credits` | integer | Total credits currently studied. |
| `disability` | nominal | Declared disability flag. **Not used in the prediction model.** |
| `final_result` | nominal | Final outcome: `Pass`, `Distinction`, `Fail`, `Withdrawn`. This is the target label only, never an input feature. |

### 2.3 `studentRegistration.csv`

| Column | Type | Description |
|---|---|---|
| `code_module` | nominal | Module code. |
| `code_presentation` | nominal | Presentation code. |
| `id_student` | integer | Student identifier. |
| `date_registration` | integer (days) | Registration day relative to course start. Negative values mean registration before the course started. |
| `date_unregistration` | integer (days) | Unregistration day relative to course start. Empty when the student completed the course. Negative values mean unregistration before the course started. |

### 2.4 `assessments.csv`

| Column | Type | Description |
|---|---|---|
| `code_module` | nominal | Module code. |
| `code_presentation` | nominal | Presentation code. |
| `id_assessment` | integer | Assessment identifier. |
| `assessment_type` | nominal | `TMA` (tutor-marked), `CMA` (computer-marked), or `Exam`. |
| `date` | integer (days) | Final submission/due day relative to course start. |
| `weight` | integer (%) | Assessment weight. Exams are typically 100%; other assessments usually sum to 100%. |

### 2.5 `studentAssessment.csv`

| Column | Type | Description |
|---|---|---|
| `id_assessment` | integer | Assessment identifier (foreign key to `assessments.csv`). |
| `id_student` | integer | Student identifier. |
| `date_submitted` | integer (days) | Submission day relative to course start. |
| `is_banked` | integer (0/1) | 1 means the result was transferred from a previous presentation. |
| `score` | integer (0–100) | Assessment score. Null means no score is available. |

### 2.6 `vle.csv`

| Column | Type | Description |
|---|---|---|
| `id_site` | integer | VLE material identifier. |
| `code_module` | nominal | Module code. |
| `code_presentation` | nominal | Presentation code. |
| `activity_type` | nominal | Role/type of the VLE material (e.g. `resource`, `forumng`, `quiz`). |
| `week_from` | integer (week) | Planned first week of use. |
| `week_to` | integer (week) | Planned last week of use. |

### 2.7 `studentVle.csv`

| Column | Type | Description |
|---|---|---|
| `code_module` | nominal | Module code. |
| `code_presentation` | nominal | Presentation code. |
| `id_student` | integer | Student identifier. |
| `id_site` | integer | VLE material identifier (foreign key to `vle.csv`). |
| `date` | integer (days) | Interaction day relative to course start. |
| `sum_click` | integer | Number of interactions with the material on that day. |

---

## 3. Missing-value analysis

Missing values are indicated by `"?"` in the raw CSVs and were read as nulls
for this analysis. Only columns with at least one missing value are shown.

| File | Column | Missing | % of rows |
|---|---|---:|---:|
| `studentInfo.csv` | `imd_band` | 1,111 | 3.41% |
| `studentRegistration.csv` | `date_registration` | 45 | 0.14% |
| `studentRegistration.csv` | `date_unregistration` | 22,521 | 69.10% |
| `assessments.csv` | `date` | 11 | 5.34% |
| `studentAssessment.csv` | `score` | 173 | 0.10% |
| `vle.csv` | `week_from` | 5,243 | 82.39% |
| `vle.csv` | `week_to` | 5,243 | 82.39% |

All other columns in the seven files have no missing values.

Notes:

- `date_unregistration` is missing for students who completed the course, so a
  high missing rate is expected.
- `imd_band` is a demographic field and is **not** used in the prediction model.
- Missing `score` values do not prevent counting an early submission. The
  submission count feature deliberately does not require a score.
- Missing `week_from`/`week_to` values are optional in the source and are not
  required for the baseline features.
- Missing `date_registration` values are discussed in the day-28 cohort section.

### 3.1 Categorical value verification

All categorical fields contain only source values from the expected domains; one
formatting anomaly is noted below. Exact value counts are stored in the JSON
profile under each file's `categorical_value_counts`.

| Field | Observed values | Notes |
|---|---|---|
| `studentInfo.gender` | `F`, `M` | 14,718 `F`; 17,875 `M`. Not a model feature. |
| `studentInfo.region` | 13 named regions | Full counts in JSON. Not a model feature. |
| `studentInfo.highest_education` | `A Level or Equivalent`, `Lower Than A Level`, `HE Qualification`, `No Formal quals`, `Post Graduate Qualification` | Not a model feature. |
| `studentInfo.imd_band` | `0-10%`, `10-20`, `20-30%`, `30-40%`, `40-50%`, `50-60%`, `60-70%`, `70-80%`, `80-90%`, `90-100%` | The `10-20` band is missing its `%` suffix in the source data. 1,111 missing. Not a model feature. |
| `studentInfo.age_band` | `0-35`, `35-55`, `55<=` | Not a model feature. |
| `studentInfo.disability` | `N`, `Y` | Not a model feature. |
| `studentInfo.final_result` | `Pass`, `Distinction`, `Fail`, `Withdrawn` | Target label only; never an input feature. |
| `assessments.assessment_type` | `TMA`, `CMA`, `Exam` | 106 / 76 / 24. |
| `vle.activity_type` | 20 documented types | 18 are accessed in the day-28 window; see Section 4.7. |

The malformed `10-20` IMD band value is preserved as-is; it is not used in the
prediction model.

---

## 4. Duplicate and relationship analysis

### 4.1 Duplicate rows

| File | Exact duplicate rows | Duplicate rows at model grain | Grain |
|---|---:|---:|---|
| `courses.csv` | 0 | 0 | (`code_module`, `code_presentation`) |
| `studentInfo.csv` | 0 | 0 | (`code_module`, `code_presentation`, `id_student`) |
| `studentRegistration.csv` | 0 | 0 | (`code_module`, `code_presentation`, `id_student`) |
| `assessments.csv` | 0 | 0 | (`code_module`, `code_presentation`, `id_assessment`) |
| `studentAssessment.csv` | 0 | 0 | (`id_student`, `id_assessment`) |
| `vle.csv` | 0 | 0 | (`code_module`, `code_presentation`, `id_site`) |
| `studentVle.csv` | **787,170** | **2,195,960** | (`code_module`, `code_presentation`, `id_student`, `id_site`, `date`) |

**Critical finding:** `studentVle.csv` is **not unique** at the grain currently
enforced by the `VLEInteraction` model. There are 10,655,280 rows but only
8,459,320 distinct (`module`, `presentation`, `student`, `site`, `day`) keys.

Duplicate-group details:

- 1,614,505 grain keys occur more than once.
- 435,431 duplicate groups have identical `sum_click` values (exact duplicates).
- 1,179,074 duplicate groups have different `sum_click` values (multiple
  interaction rows for the same student, material, and day).
- The largest duplicate group has 10 rows.

This means an import that inserts `studentVle.csv` row-by-row would violate the
existing `uniq_vle_interaction_enroll_material_day` constraint. The source data
must not be silently deduplicated. Two options need review:

1. **Aggregate** duplicate rows by grain and sum `sum_click` in a documented
   staging/import step (10,655,280 raw rows → 8,459,320 interaction rows), or
2. **Preserve every source row** by adding a source-row identifier and relaxing
   or replacing the current unique constraint.

Option 1 preserves the total number of clicks (the sum is unchanged) and matches
the feature definitions. It also preserves every proposed baseline feature
because those features use sums or distinct counts, not raw row counts. It is
still a deliberate transformation of the source grain. Option 2 preserves the
raw row grain but requires a schema change. No schema change was made in this
phase.

### 4.2 Course structure

- 22 course rows, 7 unique modules (`AAA`–`GGG`), 22 unique module/presentation
  combinations.
- No duplicate (`code_module`, `code_presentation`) rows.
- Presentation lengths range from 234 to 269 days.
- Module/presentation identifiers in `studentInfo.csv`, `studentRegistration.csv`,
  `assessments.csv`, `vle.csv`, and `studentVle.csv` all match the course table.
  Each of those five files references all 22 module/presentation pairs, with zero
  unresolved pairs.

### 4.3 Students and enrollments

- `studentInfo.csv` has **32,593 enrollment records** but only **28,785 unique
  students**. A student can appear in multiple module presentations.
- Enrollment-per-student distribution:

| Enrollments per student | Students |
|---:|---:|
| 1 | 25,247 |
| 2 | 3,293 |
| 3 | 221 |
| 4 | 23 |
| 5 | 1 |
| **Total students** | **28,785** |

- 3,538 students appear in more than one enrollment.
- The `(code_module, code_presentation, id_student)` grain is unique in
  `studentInfo.csv` and `studentRegistration.csv`.
- Every `studentInfo.csv` enrollment has a matching `studentRegistration.csv`
  row (32,593 both; no left-only or right-only keys).

### 4.4 Registration and unregistration

| Check | Count |
|---|---:|
| Registration rows | 32,593 |
| Missing `date_registration` | 45 |
| Missing `date_unregistration` | 22,521 |
| Negative registration days | 32,312 |
| Negative unregistration days | 2,678 |
| Registration exactly on day 28 | 2 |
| Registration after day 28 | 16 |
| Unregistration exactly on day 28 | 15 |
| Unregistration before day 28 | 5,040 |
| Unregistration after day 28 | 5,017 |
| Withdrawn but missing unregistration | 93 |
| Not withdrawn but has unregistration | 9 (all `Fail`) |
| Unregistration before registration | 0 |

- Registration days range from −322 to 167.
- Unregistration days range from −365 to 444.
- Negative values are valid in OULAD and are accepted by the Django model
  (`IntegerField`, nullable).
- The 93 withdrawn students with a missing unregistration date are ambiguous:
  their outcome is known, but the withdrawal date cannot be compared with day 28.
- The 9 non-withdrawn students with an unregistration date are inconsistent
  registration records; all nine have `final_result = Fail`.

### 4.5 Assessments

- 206 assessment definitions; all 206 `id_assessment` values are globally unique.
- No duplicate (`code_module`, `code_presentation`, `id_assessment`) rows.
- Assessment types: `TMA` 106, `CMA` 76, `Exam` 24.
- Weights range from 0 to 100; no weight is outside 0–100.
- Due dates range from day 12 to day 261 relative to course start.
- 11 assessments have a missing due date.
- 17 assessments have a due date inside the day-28 window.
- The sum of weights per presentation ranges from 100 to 300. This is a property
  of the source data (exams are often weighted separately); weights must not be
  silently rescaled.

### 4.6 Assessment submissions

- 173,912 submission rows.
- No duplicate (`id_student`, `id_assessment`) pairs.
- Every `id_assessment` exists in `assessments.csv`.
- Every submission can be mapped to an enrollment in `studentInfo.csv`.
- `date_submitted` ranges from −11 to 608.
- 2,057 submissions have a negative submission day (148 of them are non-banked).
- Scores range from 0 to 100; no invalid scores.
- 173 submissions have a missing score.
- 1,909 submissions are banked (`is_banked = 1`), covering 523 students and 120
  assessments. **All 1,909 banked rows have `date_submitted = -1`.**
- Banked results are transferred from an earlier presentation and are not new
  student activity. They must be excluded from `n_early_submissions` and
  `early_mean_score`, even though the strict `0 <= day < 28` window already
  excludes the `-1` values.

### 4.7 VLE materials

- 6,364 material rows.
- All 6,364 `id_site` values are globally unique.
- No duplicate (`code_module`, `code_presentation`, `id_site`) rows.
- 20 activity types are defined: `dataplus`, `dualpane`, `externalquiz`,
  `folder`, `forumng`, `glossary`, `homepage`, `htmlactivity`, `oucollaborate`,
  `oucontent`, `ouelluminate`, `ouwiki`, `page`, `questionnaire`, `quiz`,
  `repeatactivity`, `resource`, `sharedsubpage`, `subpage`, `url`.
- 5,243 materials have missing `week_from` and `week_to`.
- No material has `week_to < week_from`.

### 4.8 VLE interactions

- 10,655,280 interaction rows.
- No missing values in any interaction column.
- Interaction days range from −25 to 269.
- 688,988 rows have a negative day (pre-course activity).
- `sum_click` ranges from 1 to 6,977; there are no zero or negative values.
- All `id_site` values exist in `vle.csv`.
- All (`code_module`, `code_presentation`, `id_student`) interaction keys exist
  in `studentInfo.csv`.
- 29,228 distinct enrollment keys appear in `studentVle.csv`.
- As noted above, 2,195,960 rows are duplicates at the model grain.

---

## 5. Academic outcome distribution

The binary research target is defined directly from `final_result`:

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
| Total modules | 7 |
| Total module presentations | 22 |
| At-risk enrollments (Fail + Withdrawn) | 17,208 |
| Not-at-risk enrollments (Pass + Distinction) | 15,385 |
| Overall at-risk percentage | 52.80% |
| Students with multiple enrollments | 3,538 |

The actual verified outcome counts differ slightly from the planning document:
the plan quoted `Fail = 7,044` and `Withdrawn = 10,164`, whereas the CSV contains
`Fail = 7,052` and `Withdrawn = 10,156`. The actual CSV counts must be used in
all subsequent reports.

**Unique students are not the same as enrollment records.** The 32,593 outcome
labels belong to 28,785 distinct students. Any student-grouped train/test split
must group by `id_student`, not by enrollment row.

---

## 6. Proposed day-28 cohort statistics

### 6.1 Cutoff convention

- Day 0 is the first course day.
- Week 1: days 0–6.
- Week 2: days 7–13.
- Week 3: days 14–20.
- Week 4: days 21–27.
- Prediction checkpoint: start of day 28.
- Observation window: `0 <= relative_day < 28`.

This convention is used consistently for every feature and cohort calculation in
this phase. It supersedes older planning text that described the window as
`BETWEEN 0 AND 28` (inclusive).

### 6.2 Ambiguous records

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

The 5,040 early withdrawals consist of 5,032 `Withdrawn` and 8 `Fail` records.
The 8 `Fail` records with an early unregistration are inconsistent with the
simple "withdrawn before day 28" rule; they are excluded from the plan-aligned
cohort because their `date_unregistration < 28`, but they should be flagged for
review.

The 45 missing registration dates include 39 `Withdrawn`, 5 `Fail`, and 1 `Pass`
enrollment. Of these, 38 `Withdrawn` records are already excluded from Cohort A
because `date_unregistration < 28`; the remaining 7 records (5 `Fail`, 1 `Pass`,
1 `Withdrawn`) are in Cohort A. A registration date cannot be confirmed for any
of the 45, so a full 28-day observation window cannot be guaranteed for them.

### 6.3 Proposed cohort A (plan-aligned)

Cohort A excludes only enrollments with `date_unregistration < 28`, matching the
approved planning rule.

| Metric | Value |
|---|---:|
| Enrollments in cohort A | **27,553** |
| Pass | 12,361 |
| Distinction | 3,024 |
| Fail | 7,044 |
| Withdrawn | 5,124 |
| At-risk (Fail + Withdrawn) | **12,168** |
| Not at-risk (Pass + Distinction) | 15,385 |
| At-risk percentage | **44.16%** |
| Early withdrawals excluded | 5,040 |

This matches the planning document's expected analytic sample size of 27,553 and
approximately 44% at-risk.

### 6.4 Stricter sensitivity cohort B

Cohort B is Cohort A plus the requirement that `date_registration < 28`, so that
a full observation window before the day-28 checkpoint is confirmed.

| Metric | Value |
|---|---:|
| Enrollments in cohort B | **27,528** |
| Pass | 12,355 |
| Distinction | 3,023 |
| Fail | 7,032 |
| Withdrawn | 5,118 |
| At-risk (Fail + Withdrawn) | **12,150** |
| At-risk percentage | **44.14%** |
| Difference from cohort A | 25 enrollments |

The difference is small (25 enrollments), but Cohort B is conceptually cleaner
for a day-28 prediction because every included enrollment has a confirmed
registration before the checkpoint. The 25 excluded records are 18 with
`date_registration >= 28` (2 on day 28 and 16 after it) plus 7 with a missing
registration date. The final choice between A and B should be reviewed and
documented before setting `is_in_analytic_sample`.

### 6.5 Treatment of ambiguous records

- **Withdrawal exactly on day 28:** reported separately (15 records). Because the
  checkpoint is the start of day 28, a withdrawal on day 28 is not treated as
  "withdrawn before day 28"; these records remain in Cohort A.
- **Withdrawal with a missing unregistration date:** 93 records. The plan-aligned
  rule keeps them (their unregistration is not `< 28`), but this is ambiguous.
  They should be flagged and reviewed, and possibly excluded or treated
  separately in the final analytic sample definition.
- **Non-withdrawn with an unregistration date:** 9 records (all `Fail`). These
  are inconsistent source records and should be flagged; they are not silently
  corrected.
- **Missing registration date:** 45 records. 38 are already excluded from Cohort A
  by `date_unregistration < 28`; the remaining 7 are in Cohort A, and Cohort B
  excludes them. They should not be silently imputed.
- **No records are filtered or deleted from the raw data.** The cohort definitions
  exist only in this analysis; `is_in_analytic_sample` was **not** updated in
  PostgreSQL.

---

## 7. Database schema compatibility findings

The implementation was checked against the actual CSV values. The academic
models generally fit the real data, with one important exception.

| Django model | Actual source check | Compatibility |
|---|---|---|
| `Module` | 7 unique module codes. | Compatible. |
| `CourseOffering` | 22 unique (`module`, `presentation`) pairs; durations 234–269 days. `start_date` is not in OULAD and remains null. | Compatible. |
| `Student` | 28,785 unique `id_student` values; `data_source = OULAD`; `full_name` should stay blank. | Compatible. |
| `Enrollment` | 32,593 rows; unique (`student`, `course_offering`); signed registration/unregistration days; `final_result` values match the four choices. 45 missing registration dates, 93 withdrawn with missing unregistration, 9 non-withdrawn with unregistration, 0 unregistration-before-registration. | Compatible; ambiguous records need a documented cohort rule. |
| `Assessment` | 206 rows; globally unique `id_assessment`; 206 unique (`offering`, `external_assessment_id`); types `TMA`/`CMA`/`Exam`; weights 0–100; 11 missing due dates. | Compatible. |
| `Submission` | 173,912 rows; unique (`enrollment`, `assessment`); every assessment and enrollment resolves; scores 0–100 or null; 1,909 banked rows. | Compatible. |
| `VLEMaterial` | 6,364 rows; globally unique `id_site`; unique (`offering`, `external_site_id`); 20 activity types; week range nullable; no `week_to < week_from`. | Compatible. |
| `VLEInteraction` | 10,655,280 rows; all foreign keys resolve; `sum_click` ≥ 1; signed days. **2,195,960 rows duplicate the (`enrollment`, `material`, `day`) grain.** | **Incompatible with the current unique constraint unless the grain strategy is resolved.** |

### 7.1 Source records that would violate existing database constraints

- `VLEInteraction`: the unique constraint
  `uniq_vle_interaction_enroll_material_day` would reject 2,195,960 source rows
  (1,614,505 duplicate groups). Exact duplicate rows account for 787,170 of
  these. This is the only hard constraint violation found.
- No enrollment, assessment, submission, or VLE material record violates its
  declared uniqueness or range constraints.
- Negative relative days are allowed by the models and are present in the source;
  they are not violations.
- Missing values are allowed by the nullable fields designed for them.

### 7.2 `clean()` and bulk import

Django's `Model.clean()` is **not** called automatically by `bulk_create()` or by
an ordinary `save()` (unless `full_clean()` is called explicitly). The
cross-table rules currently implemented in `clean()` are:

- `Submission.enrollment.course_offering == Submission.assessment.course_offering`
- `VLEInteraction.enrollment.course_offering == VLEInteraction.material.course_offering`
- `Enrollment.unregistration_date_days >= registration_date_days`
- `LecturerCourse.lecturer.role == "lecturer"`

For the future OULAD import, these rules must be enforced by set-based SQL or a
staging-table validation step **before** bulk insertion. The database unique and
check constraints then act as the final integrity gate. An import cannot rely on
`save()` or `bulk_create()` to run `clean()`.

No schema changes were made in this phase. The VLE grain decision and the final
cohort rule are reported for review.

---

## 8. Verified feature availability

All baseline features are derivable from the actual CSVs. The table below
summarises the source, calculation, missing-data handling, and day-28
availability. The JSON profile contains the detailed verification numbers.

| Feature | Source file(s) | Source columns / joins | Proposed calculation | Missing-data handling | Available before day 28? |
|---|---|---|---|---|---|
| `total_clicks` | `studentVle.csv` | `code_module`, `code_presentation`, `id_student`, `date`, `sum_click` | Sum `sum_click` for `0 <= date < 28`. | No source missing values. Zero means no activity, not missing. | Yes. 2,112,323 rows in the window; 7,781,403 clicks. |
| `active_days` | `studentVle.csv` | `code_module`, `code_presentation`, `id_student`, `date` | Count distinct `date` for `0 <= date < 28`. | No missing values. Zero means no active days. | Yes. All 28 days (0–27) are present. |
| `n_sites` | `studentVle.csv` | `id_site` | Count distinct `id_site` for interactions in the window. | No missing values. Zero means no sites. | Yes. 3,734 distinct sites in the window. |
| `n_activity_types` | `studentVle.csv` + `vle.csv` | Join on `id_site`; use `activity_type` | Count distinct `activity_type` for interactions in the window. | No missing activity types after the join. Zero if no VLE activity. | Yes. 18 of the 20 defined types are accessed in the window. |
| `trend` | `studentVle.csv` (computed) | `date`, `sum_click` | `(week_3_clicks + week_4_clicks) - (week_1_clicks + week_2_clicks)`, using weeks 0–6, 7–13, 14–20, 21–27. | No missing values. Trend can be negative. | Yes. Weekly click totals: W1 2,013,077; W2 1,797,648; W3 2,307,080; W4 1,663,598. |
| `no_vle_activity` | `studentVle.csv` | Derived from `total_clicks` | 1 if `total_clicks == 0`, else 0. | No missing values. | Yes. In Cohort A, 1,249 enrollments have no in-window activity and 26,304 have activity. |
| `n_early_submissions` | `studentAssessment.csv` + `assessments.csv` | Join on `id_assessment`; use `id_student`, `date_submitted`, `is_banked`, `score` | Count distinct `id_assessment` per enrollment for `0 <= date_submitted < 28`, **excluding `is_banked = 1`**. Do not require a non-null score. | Missing scores do not remove a submission. Zero means no early submissions. | Yes. 23,291 non-banked early submissions; 18,947 students; 23,275 have a score and 16 do not. |
| `early_mean_score` | `studentAssessment.csv` + `assessments.csv` | Same join as above; `score` | Mean score of non-banked early submissions in the window. | Null if no scored submission. | **Conditional.** OULAD has no score-release timestamp. Excluded from the primary baseline; exploratory only. |

### 8.1 Weekly click totals

| Week | Days | Rows | Clicks |
|---|---|---:|---:|
| Week 1 | 0–6 | 573,154 | 2,013,077 |
| Week 2 | 7–13 | 495,241 | 1,797,648 |
| Week 3 | 14–20 | 580,361 | 2,307,080 |
| Week 4 | 21–27 | 463,567 | 1,663,598 |

The weekly totals are intermediate calculations used to derive `trend`.

### 8.2 Banked assessments

- 1,909 banked submissions exist (523 students, 120 assessments).
- Every banked row has `date_submitted = -1`; one banked row has a missing score.
- Because the observation window is `0 <= day < 28`, these rows do not fall in
  the window. The explicit `is_banked = 1` exclusion is still recommended so
  that the rule remains correct if the window or source convention changes.
- Banked results must not be counted as new student activity in
  `n_early_submissions` or `early_mean_score`.

### 8.3 Score-release limitation

OULAD records the submission date and score, but not the date on which the score
was released to the student. Using `early_mean_score` in the primary baseline
would assume that scores were available by day 28, which the dataset cannot
prove. It is therefore excluded from the primary baseline model and retained
only as a possible exploratory experiment. The conservative baseline uses the
VLE features plus `n_early_submissions` (without scores).

### 8.4 Feature scope reminder

This phase only verified that the features can be derived. The complete feature
dataset was **not** computed or persisted, and no feature-engineering pipeline
was implemented.

---

## 9. Data-quality issues

| Issue | Count | Severity | Recommended action |
|---|---:|---|---|
| `studentVle` is not unique at the `VLEInteraction` grain | 2,195,960 duplicate rows | High | Decide before import: aggregate by grain and sum clicks, or add a source-row identifier and relax/replace the unique constraint. Do not silently deduplicate. |
| Banked assessment results are not new activity | 1,909 rows | Medium | Exclude `is_banked = 1` from `n_early_submissions` and `early_mean_score`. |
| Withdrawn students with missing unregistration dates | 93 | Medium | Flag for review; their withdrawal date cannot be compared with day 28. |
| Non-withdrawn students with an unregistration date | 9 (all `Fail`) | Medium | Flag as inconsistent registration records; do not silently correct. |
| Missing registration dates | 45 | Low | Keep and report; 38 are already excluded by early withdrawal, 7 remain in Cohort A and are excluded by Cohort B. |
| Submissions with missing scores | 173 | Low | Count early submissions without requiring a score; do not use `early_mean_score` as a primary feature. |
| Assessments with missing due dates | 11 | Low | Keep nullable; do not infer due dates. |
| VLE materials with missing week ranges | 5,243 | Low | Keep nullable; not needed for the baseline features. |
| Negative relative dates | See table below | Low | Keep signed integer fields; use `0 <= day < 28` for features. |
| Actual outcome counts differ slightly from the plan | Fail 7,052 / Withdrawn 10,156 | Low | Use the verified CSV counts in all reports. |
| Assessment weights do not always sum to 100 per presentation | 100–300 | Low | Preserve source weights; do not rescale. |

Negative relative dates:

| File | Rows with negative day |
|---|---:|
| `studentVle.csv` | 688,988 |
| `studentAssessment.csv` | 2,057 (148 non-banked) |
| `studentRegistration.csv` (`date_registration`) | 32,312 |
| `studentRegistration.csv` (`date_unregistration`) | 2,678 |

These are valid OULAD conventions, not data corruption.

---

## 10. Recommended actions before import

1. **Resolve the VLE interaction grain before importing `studentVle.csv`.**
   Either (a) aggregate by
   (`module`, `presentation`, `student`, `site`, `day`) and sum `sum_click` in a
   documented staging step, or (b) preserve raw rows by adding a source-row
   identifier and changing the unique constraint. No change has been made yet;
   this needs review and approval.
2. **Finalise the analytic cohort rule.** Cohort A (27,553; 44.16% at-risk) is
   plan-aligned. Cohort B (27,528; 44.14% at-risk) additionally requires a
   confirmed registration before day 28. Decide how to treat the 93 withdrawn
   records with missing unregistration dates and the 9 non-withdrawn records
   with unregistration dates.
3. **Exclude banked assessments** (`is_banked = 1`) from `n_early_submissions`
   and `early_mean_score`.
4. **Exclude `early_mean_score` from the primary baseline model** because OULAD
   has no score-release timestamp. Keep it only for an exploratory experiment.
5. **Enforce cross-table rules with staging/set-based validation.** Django
   `clean()` is not called by `bulk_create()` or ordinary `save()`. Validate at
   least: submission offering == assessment offering, interaction offering ==
   material offering, enrollment unregistration >= registration, and all foreign
   keys before bulk insert.
6. **Preserve the raw CSVs.** Do not modify, deduplicate, or overwrite
   `datasets/raw/oulad/`. Any transformation belongs in a documented staging
   step.
7. **Use the verified outcome counts** in later reports: Pass 12,361;
   Distinction 3,024; Fail 7,052; Withdrawn 10,156.
8. **Do not use demographic fields** (`gender`, `region`, `highest_education`,
   `imd_band`, `age_band`, `disability`) as prediction features.
9. **Add import tests** for VLE grain, foreign-key coverage, score range, and the
   day-28 cohort rule before loading full data.
10. **Do not set `is_in_analytic_sample` in PostgreSQL yet.** The cohort
    definition and VLE grain decision need review first.

---

## 11. Reproducibility

Run:

```bash
.venv/bin/python scripts/explore_oulad.py
```

This writes `datasets/processed/oulad_profile.json` and prints a concise summary.
The script reads the raw CSVs only and is safe to run repeatedly. The JSON
profile includes the generation timestamp, file checksums, file profiles,
relationship checks, outcomes, cohort statistics, feature verification, and
data-quality issues.

The raw dataset files are excluded from Git. The profile JSON is generated output
and is also excluded from Git by the existing `datasets/processed/*` rule.
