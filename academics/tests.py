from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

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

User = get_user_model()


class AcademicModelTests(TestCase):
    def setUp(self):
        self.module = Module.objects.create(code="AAA", name="")
        self.offering = CourseOffering.objects.create(
            module=self.module,
            presentation_code="2013J",
            duration_days=268,
        )
        self.other_offering = CourseOffering.objects.create(
            module=self.module,
            presentation_code="2014J",
            duration_days=269,
        )
        self.lecturer = User.objects.create_user(
            username="lect1",
            password="testpass123",
            role="lecturer",
        )
        self.student = Student.objects.create(
            external_student_id="1001",
            data_source=Student.DataSource.OULAD,
            full_name="",
        )

    def test_module_and_offering_creation(self):
        self.assertEqual(self.module.code, "AAA")
        self.assertEqual(str(self.offering), "AAA-2013J")
        self.assertEqual(self.offering.duration_days, 268)

    def test_course_offering_unique_per_module_presentation(self):
        with self.assertRaises(IntegrityError):
            CourseOffering.objects.create(
                module=self.module,
                presentation_code="2013J",
                duration_days=200,
            )

    def test_lecturer_course_assignment_and_duplicate_prevention(self):
        assignment = LecturerCourse.objects.create(
            lecturer=self.lecturer,
            course_offering=self.offering,
        )
        self.assertEqual(assignment.lecturer_id, self.lecturer.id)
        with self.assertRaises(IntegrityError):
            LecturerCourse.objects.create(lecturer=self.lecturer, course_offering=self.offering)

    def test_student_identity_unique_per_source(self):
        from django.db import transaction

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Student.objects.create(
                    external_student_id="1001",
                    data_source=Student.DataSource.OULAD,
                )
        # Same external ID is allowed for a different source.
        other = Student.objects.create(
            external_student_id="1001",
            data_source=Student.DataSource.SYNTHETIC,
            full_name="Demo Student",
        )
        self.assertEqual(other.data_source, Student.DataSource.SYNTHETIC)

    def test_enrollment_creation_and_duplicate_prevention(self):
        enrollment = Enrollment.objects.create(
            student=self.student,
            course_offering=self.offering,
            registration_date_days=-10,  # negative is valid in OULAD
            final_result=Enrollment.FinalResult.PASS,
            studied_credits=60,
            num_of_prev_attempts=0,
        )
        self.assertEqual(enrollment.registration_date_days, -10)
        with self.assertRaises(IntegrityError):
            Enrollment.objects.create(student=self.student, course_offering=self.offering)

    def test_enrollment_nullable_fields_and_valid_negative_dates(self):
        enrollment = Enrollment(
            student=self.student,
            course_offering=self.other_offering,
            registration_date_days=-30,
            unregistration_date_days=-1,
            final_result=None,
            studied_credits=None,
            num_of_prev_attempts=None,
        )
        # Should not raise (negative dates allowed; nulls allowed).
        enrollment.full_clean()
        enrollment.save()
        self.assertIsNone(enrollment.final_result)

    def test_enrollment_rejects_unregistration_before_registration(self):
        enrollment = Enrollment(
            student=self.student,
            course_offering=self.other_offering,
            registration_date_days=10,
            unregistration_date_days=5,
        )
        with self.assertRaises(ValidationError):
            enrollment.full_clean()

    def test_assessment_allows_negative_due_date_and_validates_weight(self):
        assessment = Assessment(
            external_assessment_id="A1",
            course_offering=self.offering,
            assessment_type=Assessment.AssessmentType.TMA,
            due_date_days=-5,
            weight=10,
        )
        assessment.full_clean()
        assessment.save()
        self.assertEqual(assessment.due_date_days, -5)

        bad = Assessment(
            external_assessment_id="A2",
            course_offering=self.offering,
            assessment_type=Assessment.AssessmentType.TMA,
            due_date_days=10,
            weight=150,
        )
        with self.assertRaises(ValidationError):
            bad.full_clean()

    def test_submission_invalid_score_and_duplicate_prevention(self):
        enrollment = Enrollment.objects.create(student=self.student, course_offering=self.offering)
        assessment = Assessment.objects.create(
            external_assessment_id="A10",
            course_offering=self.offering,
            assessment_type=Assessment.AssessmentType.TMA,
            due_date_days=30,
            weight=20,
        )
        ok = Submission(
            enrollment=enrollment,
            assessment=assessment,
            submission_date_days=25,
            score=85,
        )
        ok.full_clean()
        ok.save()

        bad = Submission(
            enrollment=enrollment,
            assessment=Assessment.objects.create(
                external_assessment_id="A11",
                course_offering=self.offering,
                assessment_type=Assessment.AssessmentType.CMA,
                due_date_days=40,
                weight=10,
            ),
            score=101,
        )
        with self.assertRaises(ValidationError):
            bad.full_clean()

        with self.assertRaises(IntegrityError):
            Submission.objects.create(
                enrollment=enrollment,
                assessment=assessment,
                submission_date_days=26,
                score=90,
            )

    def test_submission_must_match_course_offering(self):
        other_student = Student.objects.create(
            external_student_id="2002",
            data_source=Student.DataSource.OULAD,
        )
        enrollment_other = Enrollment.objects.create(
            student=other_student, course_offering=self.other_offering
        )
        assessment = Assessment.objects.create(
            external_assessment_id="A20",
            course_offering=self.offering,
            assessment_type=Assessment.AssessmentType.TMA,
            due_date_days=10,
            weight=10,
        )
        submission = Submission(enrollment=enrollment_other, assessment=assessment, score=50)
        with self.assertRaises(ValidationError):
            submission.full_clean()

    def test_vle_interaction_must_match_course_offering(self):
        enrollment = Enrollment.objects.create(student=self.student, course_offering=self.offering)
        material_other = VLEMaterial.objects.create(
            external_site_id="S1",
            course_offering=self.other_offering,
            activity_type="oucontent",
        )
        interaction = VLEInteraction(
            enrollment=enrollment,
            material=material_other,
            interaction_date_days=5,
            sum_click=3,
        )
        with self.assertRaises(ValidationError):
            interaction.full_clean()

    def test_lecturer_course_requires_lecturer_role(self):
        non_lecturer = User.objects.create_user(
            username="adminlike",
            password="testpass123",
            role="admin",
        )
        assignment = LecturerCourse(lecturer=non_lecturer, course_offering=self.offering)
        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_vle_interaction_uniqueness_per_enrollment_material_day(self):
        enrollment = Enrollment.objects.create(student=self.student, course_offering=self.offering)
        material = VLEMaterial.objects.create(
            external_site_id="S10",
            course_offering=self.offering,
            activity_type="forumng",
            week_from=1,
            week_to=2,
        )
        VLEInteraction.objects.create(
            enrollment=enrollment,
            material=material,
            interaction_date_days=12,
            sum_click=4,
        )
        with self.assertRaises(IntegrityError):
            VLEInteraction.objects.create(
                enrollment=enrollment,
                material=material,
                interaction_date_days=12,
                sum_click=2,
            )

    def test_vle_interaction_allows_negative_day(self):
        enrollment = Enrollment.objects.create(student=self.student, course_offering=self.offering)
        material = VLEMaterial.objects.create(
            external_site_id="S11",
            course_offering=self.offering,
            activity_type="homepage",
        )
        interaction = VLEInteraction(
            enrollment=enrollment,
            material=material,
            interaction_date_days=-1,
            sum_click=1,
        )
        interaction.full_clean()
        interaction.save()
        self.assertEqual(interaction.interaction_date_days, -1)
