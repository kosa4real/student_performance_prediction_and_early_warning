from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class Module(models.Model):
    """Academic module (e.g. an OULAD module code such as AAA)."""

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional descriptive name. OULAD provides module codes only.",
    )

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.name or self.code


class CourseOffering(models.Model):
    """A specific presentation/run of a module."""

    module = models.ForeignKey(
        Module,
        on_delete=models.PROTECT,
        related_name="offerings",
    )
    presentation_code = models.CharField(max_length=20)
    duration_days = models.PositiveIntegerField(
        help_text="Presentation length in days (OULAD courses.csv: module_presentation_length)."
    )
    start_date = models.DateField(
        null=True,
        blank=True,
        help_text="Optional real start date for demonstration or institutional records.",
    )

    class Meta:
        ordering = ["module__code", "presentation_code"]
        constraints = [
            models.UniqueConstraint(
                fields=["module", "presentation_code"],
                name="uniq_course_offering_module_presentation",
            )
        ]

    def __str__(self):
        return f"{self.module.code}-{self.presentation_code}"


class LecturerCourse(models.Model):
    """Assignment of a lecturer user to a course offering."""

    lecturer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lecturer_courses",
    )
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.CASCADE,
        related_name="lecturer_assignments",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["lecturer", "course_offering"],
                name="uniq_lecturer_course_offering",
            )
        ]

    def clean(self):
        super().clean()
        # Soft role check: only enforce when role field exists and is set.
        role = getattr(self.lecturer, "role", None)
        if self.lecturer_id and role is not None and role != "lecturer":
            raise ValidationError({"lecturer": "Selected user must have the lecturer role."})

    def __str__(self):
        return f"{self.lecturer} -> {self.course_offering}"


class Student(models.Model):
    """A learner identity from OULAD or a synthetic demo source."""

    class DataSource(models.TextChoices):
        OULAD = "OULAD", "OULAD"
        SYNTHETIC = "SYNTHETIC", "Synthetic"

    external_student_id = models.CharField(
        max_length=64,
        help_text="Source-system student identifier (e.g. OULAD id_student).",
    )
    full_name = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional. Leave blank for anonymized OULAD students.",
    )
    data_source = models.CharField(max_length=16, choices=DataSource.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["data_source", "external_student_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["data_source", "external_student_id"],
                name="uniq_student_source_external_id",
            )
        ]

    def __str__(self):
        label = self.full_name or self.external_student_id
        return f"{label} ({self.data_source})"


class Enrollment(models.Model):
    """A student's registration on a course offering."""

    class FinalResult(models.TextChoices):
        PASS = "Pass", "Pass"
        DISTINCTION = "Distinction", "Distinction"
        FAIL = "Fail", "Fail"
        WITHDRAWN = "Withdrawn", "Withdrawn"

    student = models.ForeignKey(
        Student,
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    registration_date_days = models.IntegerField(
        null=True,
        blank=True,
        help_text="Relative day of registration (OULAD allows negative values).",
    )
    unregistration_date_days = models.IntegerField(
        null=True,
        blank=True,
        help_text="Relative day of unregistration (OULAD allows negative values).",
    )
    final_result = models.CharField(
        max_length=16,
        choices=FinalResult.choices,
        null=True,
        blank=True,
        help_text="Outcome label only; never use as a prediction input feature.",
    )
    studied_credits = models.PositiveIntegerField(null=True, blank=True)
    num_of_prev_attempts = models.PositiveIntegerField(null=True, blank=True)
    is_in_analytic_sample = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["course_offering", "student"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "course_offering"],
                name="uniq_enrollment_student_course_offering",
            ),
            models.CheckConstraint(
                condition=Q(num_of_prev_attempts__gte=0) | Q(num_of_prev_attempts__isnull=True),
                name="chk_enrollment_prev_attempts_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["course_offering", "is_in_analytic_sample"], name="idx_enroll_offering_sample"),
        ]

    def clean(self):
        super().clean()
        if (
            self.registration_date_days is not None
            and self.unregistration_date_days is not None
            and self.unregistration_date_days < self.registration_date_days
        ):
            raise ValidationError(
                {"unregistration_date_days": "Unregistration date cannot be before registration date."}
            )

    def __str__(self):
        return f"{self.student} @ {self.course_offering}"


class Assessment(models.Model):
    """An assessment within a course offering."""

    class AssessmentType(models.TextChoices):
        TMA = "TMA", "Tutor Marked Assessment"
        CMA = "CMA", "Computer Marked Assessment"
        EXAM = "Exam", "Exam"

    external_assessment_id = models.CharField(
        max_length=64,
        help_text="Source-system assessment identifier (e.g. OULAD id_assessment).",
    )
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.CASCADE,
        related_name="assessments",
    )
    assessment_type = models.CharField(max_length=8, choices=AssessmentType.choices)
    due_date_days = models.IntegerField(
        null=True,
        blank=True,
        help_text="Relative due day; may be negative in source data.",
    )
    weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Assessment weight as provided by source (e.g. 0-100).",
    )

    class Meta:
        ordering = ["course_offering", "due_date_days", "external_assessment_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["course_offering", "external_assessment_id"],
                name="uniq_assessment_offering_external_id",
            ),
            models.CheckConstraint(
                condition=Q(weight__gte=0) & Q(weight__lte=100),
                name="chk_assessment_weight_0_100",
            ),
        ]

    def __str__(self):
        return f"{self.course_offering} {self.assessment_type} {self.external_assessment_id}"


class Submission(models.Model):
    """A student's submission/result for an assessment."""

    enrollment = models.ForeignKey(
        Enrollment,
        on_delete=models.CASCADE,
        related_name="submissions",
    )
    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name="submissions",
    )
    submission_date_days = models.IntegerField(
        null=True,
        blank=True,
        help_text="Relative submission day; may be negative in source data.",
    )
    is_banked = models.BooleanField(
        default=False,
        help_text="Whether the result was transferred from a previous presentation.",
    )
    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Score 0-100; null when not available.",
    )

    class Meta:
        ordering = ["enrollment", "assessment"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "assessment"],
                name="uniq_submission_enrollment_assessment",
            ),
            models.CheckConstraint(
                condition=Q(score__gte=0) & Q(score__lte=100) | Q(score__isnull=True),
                name="chk_submission_score_0_100",
            ),
        ]

    def clean(self):
        super().clean()
        if self.enrollment_id and self.assessment_id:
            if self.enrollment.course_offering_id != self.assessment.course_offering_id:
                raise ValidationError(
                    "Submission enrollment and assessment must belong to the same course offering."
                )

    def __str__(self):
        return f"Submission({self.enrollment_id}, {self.assessment_id})"


class VLEMaterial(models.Model):
    """A VLE resource/site within a course offering."""

    external_site_id = models.CharField(
        max_length=64,
        help_text="Source-system VLE site identifier (e.g. OULAD id_site).",
    )
    course_offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.CASCADE,
        related_name="vle_materials",
    )
    activity_type = models.CharField(max_length=64)
    week_from = models.IntegerField(null=True, blank=True)
    week_to = models.IntegerField(null=True, blank=True)

    class Meta:
        ordering = ["course_offering", "external_site_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["course_offering", "external_site_id"],
                name="uniq_vle_material_offering_site",
            ),
            models.CheckConstraint(
                condition=Q(week_to__gte=models.F("week_from"))
                | Q(week_from__isnull=True)
                | Q(week_to__isnull=True),
                name="chk_vle_material_week_range",
            ),
        ]

    def clean(self):
        super().clean()
        if self.week_from is not None and self.week_to is not None and self.week_to < self.week_from:
            raise ValidationError({"week_to": "week_to cannot be before week_from."})

    def __str__(self):
        return f"{self.course_offering} site {self.external_site_id} ({self.activity_type})"


class VLEInteraction(models.Model):
    """Daily interaction summary for an enrollment and VLE material (OULAD studentVle grain)."""

    enrollment = models.ForeignKey(
        Enrollment,
        on_delete=models.CASCADE,
        related_name="vle_interactions",
    )
    material = models.ForeignKey(
        VLEMaterial,
        on_delete=models.CASCADE,
        related_name="interactions",
    )
    interaction_date_days = models.IntegerField(
        help_text="Relative day of interaction; may be negative in source data."
    )
    sum_click = models.PositiveIntegerField(
        help_text="Number of clicks/interactions on that day."
    )

    class Meta:
        ordering = ["enrollment", "interaction_date_days"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "material", "interaction_date_days"],
                name="uniq_vle_interaction_enroll_material_day",
            ),
            models.CheckConstraint(
                condition=Q(sum_click__gte=0),
                name="chk_vle_interaction_sum_click_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["enrollment", "interaction_date_days"], name="idx_vle_enroll_day"),
            models.Index(fields=["material", "interaction_date_days"], name="idx_vle_material_day"),
        ]

    def clean(self):
        super().clean()
        if self.enrollment_id and self.material_id:
            if self.enrollment.course_offering_id != self.material.course_offering_id:
                raise ValidationError(
                    "VLE interaction enrollment and material must belong to the same course offering."
                )

    def __str__(self):
        return f"VLE({self.enrollment_id}, {self.material_id}, day={self.interaction_date_days})"
