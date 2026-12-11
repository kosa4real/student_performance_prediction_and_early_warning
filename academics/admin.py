from django.contrib import admin

from .models import (
    Assessment,
    CourseOffering,
    Enrollment,
    LecturerCourse,
    Module,
    Student,
    Submission,
    VLEInteraction,
    VLEMaterial,
)


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ("code", "name")
    search_fields = ("code", "name")
    ordering = ("code",)


@admin.register(CourseOffering)
class CourseOfferingAdmin(admin.ModelAdmin):
    list_display = ("module", "presentation_code", "duration_days", "start_date")
    list_filter = ("presentation_code", "module")
    search_fields = ("module__code", "module__name", "presentation_code")
    autocomplete_fields = ("module",)
    ordering = ("module__code", "presentation_code")


@admin.register(LecturerCourse)
class LecturerCourseAdmin(admin.ModelAdmin):
    list_display = ("lecturer", "course_offering")
    list_filter = ("course_offering__module", "course_offering__presentation_code")
    search_fields = ("lecturer__username", "lecturer__email", "course_offering__module__code")
    autocomplete_fields = ("lecturer", "course_offering")


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("external_student_id", "full_name", "data_source", "created_at")
    list_filter = ("data_source",)
    search_fields = ("external_student_id", "full_name")
    ordering = ("data_source", "external_student_id")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "course_offering",
        "final_result",
        "is_in_analytic_sample",
        "registration_date_days",
        "unregistration_date_days",
    )
    list_filter = ("final_result", "is_in_analytic_sample", "course_offering__module", "course_offering__presentation_code")
    search_fields = (
        "student__external_student_id",
        "student__full_name",
        "course_offering__module__code",
        "course_offering__presentation_code",
    )
    autocomplete_fields = ("student", "course_offering")
    list_select_related = ("student", "course_offering", "course_offering__module")


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("external_assessment_id", "course_offering", "assessment_type", "due_date_days", "weight")
    list_filter = ("assessment_type", "course_offering__module", "course_offering__presentation_code")
    search_fields = ("external_assessment_id", "course_offering__module__code")
    autocomplete_fields = ("course_offering",)
    list_select_related = ("course_offering", "course_offering__module")


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("enrollment", "assessment", "submission_date_days", "score", "is_banked")
    list_filter = ("is_banked", "assessment__assessment_type")
    search_fields = (
        "enrollment__student__external_student_id",
        "assessment__external_assessment_id",
    )
    autocomplete_fields = ("enrollment", "assessment")
    list_select_related = ("enrollment", "enrollment__student", "assessment", "assessment__course_offering")


@admin.register(VLEMaterial)
class VLEMaterialAdmin(admin.ModelAdmin):
    list_display = ("external_site_id", "course_offering", "activity_type", "week_from", "week_to")
    list_filter = ("activity_type", "course_offering__module", "course_offering__presentation_code")
    search_fields = ("external_site_id", "activity_type", "course_offering__module__code")
    autocomplete_fields = ("course_offering",)
    list_select_related = ("course_offering", "course_offering__module")


@admin.register(VLEInteraction)
class VLEInteractionAdmin(admin.ModelAdmin):
    list_display = ("enrollment", "material", "interaction_date_days", "sum_click")
    list_filter = ("material__activity_type", "material__course_offering__module")
    search_fields = ("enrollment__student__external_student_id", "material__external_site_id")
    # Use raw_id_fields to avoid loading millions of rows into dropdowns.
    raw_id_fields = ("enrollment", "material")
    list_select_related = ("enrollment", "material", "material__course_offering")
    show_full_result_count = False
