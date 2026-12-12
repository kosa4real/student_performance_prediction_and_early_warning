"""Tests for the Phase 1B.2a OULAD core-data import.

The tests use small fictional CSV fixtures written to a temporary directory and
run against the dedicated PostgreSQL test database configured in
``student_prediction.test_settings``. The development database is never used.
"""

from __future__ import annotations

import json
import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase

from .models import (
    Assessment,
    CourseOffering,
    Enrollment,
    Module,
    Student,
    Submission,
    VLEInteraction,
    VLEMaterial,
)
from .services import oulad_import
from .services.oulad_import import REQUIRED_FILES, sha256_file

User = get_user_model()

FIXTURES = {
    "courses.csv": """code_module,code_presentation,module_presentation_length
AAA,2013J,268
BBB,2014J,240
""",
    "studentInfo.csv": """code_module,code_presentation,id_student,gender,region,highest_education,imd_band,age_band,num_of_prev_attempts,studied_credits,disability,final_result
AAA,2013J,1001,F,London Region,HE Qualification,90-100%,35-55,0,60,N,Pass
AAA,2013J,1002,M,London Region,HE Qualification,?,35-55,1,120,N,Withdrawn
BBB,2014J,1002,M,London Region,A Level or Equivalent,10-20,0-35,0,60,N,Fail
""",
    "studentRegistration.csv": """code_module,code_presentation,id_student,date_registration,date_unregistration
AAA,2013J,1001,-159,?
AAA,2013J,1002,-30,-5
BBB,2014J,1002,10,?
""",
    "assessments.csv": """code_module,code_presentation,id_assessment,assessment_type,date,weight
AAA,2013J,1752,TMA,19,10
AAA,2013J,1753,Exam,?,90
BBB,2014J,1754,CMA,25,100
""",
    "studentAssessment.csv": """id_assessment,id_student,date_submitted,is_banked,score
1752,1001,18,0,78
1752,1002,-1,1,65
1753,1001,-2,0,?
1754,1002,30,0,42
""",
    "vle.csv": """id_site,code_module,code_presentation,activity_type,week_from,week_to
546943,AAA,2013J,resource,? ,?
546712,AAA,2013J,oucontent,1,2
""",
}

# The trailing space in the first vle row's week_from cell ("? ") is cleaned by
# pandas' string conversion. Keep the fixture simple and valid.
FIXTURES["vle.csv"] = FIXTURES["vle.csv"].replace("? ,?", "?,?")


class OuladImportTestBase(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.data_dir = Path(self.temp_dir.name)
        self.profile_path = self.data_dir / "profile.json"
        for name, content in FIXTURES.items():
            (self.data_dir / name).write_text(content)
        self.write_profile()

        # The import command refuses names that look like test databases. The
        # tests still execute against the real Django test connection; only the
        # reported name is changed so the guard can be exercised realistically.
        self.database_patch = patch.dict(
            connection.settings_dict,
            {"NAME": "student_prediction_import_target"},
        )
        self.database_patch.start()
        self.addCleanup(self.database_patch.stop)

    def write_profile(self):
        files = {}
        for name in REQUIRED_FILES:
            path = self.data_dir / name
            with path.open(encoding="utf-8") as handle:
                rows = sum(1 for _ in handle) - 1
            files[name] = {"sha256": sha256_file(path), "rows": rows}
        self.profile_path.write_text(json.dumps({"files": files}))

    def rewrite_csv(self, name, transform):
        path = self.data_dir / name
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
        frame = transform(frame)
        frame.to_csv(path, index=False)
        self.write_profile()

    def append_line(self, name, line):
        path = self.data_dir / name
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line if line.endswith("\n") else line + "\n")
        self.write_profile()

    def run_command(self, **overrides):
        stdout = StringIO()
        stderr = StringIO()
        options = {
            "data_dir": str(self.data_dir),
            "profile": str(self.profile_path),
            "stdout": stdout,
            "stderr": stderr,
        }
        options.update(overrides)
        call_command("import_oulad", **options)
        return stdout.getvalue()


class OuladImportSuccessTests(OuladImportTestBase):
    def test_successful_import_maps_all_six_files(self):
        self.run_command()

        self.assertEqual(Module.objects.count(), 2)
        self.assertEqual(CourseOffering.objects.count(), 2)
        self.assertEqual(Student.objects.count(), 2)
        self.assertEqual(Enrollment.objects.count(), 3)
        self.assertEqual(Assessment.objects.count(), 3)
        self.assertEqual(Submission.objects.count(), 4)
        self.assertEqual(VLEMaterial.objects.count(), 2)
        self.assertEqual(VLEInteraction.objects.count(), 0)

        self.assertEqual(Module.objects.filter(name="").count(), 2)
        self.assertEqual(
            CourseOffering.objects.filter(start_date__isnull=True).count(), 2
        )
        self.assertEqual(Student.objects.filter(full_name="").count(), 2)
        self.assertEqual(
            Student.objects.filter(data_source=Student.DataSource.OULAD).count(), 2
        )
        self.assertEqual(
            Enrollment.objects.filter(is_in_analytic_sample=False).count(), 3
        )

        enrollment = Enrollment.objects.get(
            student__external_student_id="1001",
            course_offering__module__code="AAA",
            course_offering__presentation_code="2013J",
        )
        self.assertEqual(enrollment.registration_date_days, -159)
        self.assertIsNone(enrollment.unregistration_date_days)
        self.assertEqual(enrollment.final_result, Enrollment.FinalResult.PASS)
        self.assertEqual(enrollment.studied_credits, 60)
        self.assertEqual(enrollment.num_of_prev_attempts, 0)

        withdrawn = Enrollment.objects.get(
            student__external_student_id="1002",
            course_offering__module__code="AAA",
            course_offering__presentation_code="2013J",
        )
        self.assertEqual(withdrawn.final_result, Enrollment.FinalResult.WITHDRAWN)
        self.assertEqual(withdrawn.unregistration_date_days, -5)

        missing_due_date = Assessment.objects.get(external_assessment_id="1753")
        self.assertIsNone(missing_due_date.due_date_days)
        self.assertEqual(missing_due_date.weight, 90)

        banked = Submission.objects.get(
            enrollment__student__external_student_id="1002",
            assessment__external_assessment_id="1752",
        )
        self.assertTrue(banked.is_banked)
        self.assertEqual(banked.submission_date_days, -1)
        self.assertEqual(banked.score, 65)

        missing_score = Submission.objects.get(
            enrollment__student__external_student_id="1001",
            assessment__external_assessment_id="1753",
        )
        self.assertIsNone(missing_score.score)
        self.assertEqual(missing_score.submission_date_days, -2)

        material = VLEMaterial.objects.get(external_site_id="546943")
        self.assertIsNone(material.week_from)
        self.assertIsNone(material.week_to)

    def test_import_creates_no_duplicate_source_keys(self):
        self.run_command()

        self.assertEqual(
            Student.objects.filter(data_source=Student.DataSource.OULAD).count(),
            Student.objects.filter(data_source=Student.DataSource.OULAD)
            .values("external_student_id")
            .distinct()
            .count(),
        )
        self.assertEqual(
            Enrollment.objects.count(),
            Enrollment.objects.values("student_id", "course_offering_id")
            .distinct()
            .count(),
        )
        self.assertEqual(
            Submission.objects.count(),
            Submission.objects.values("enrollment_id", "assessment_id")
            .distinct()
            .count(),
        )

    def test_import_preserves_unrelated_records(self):
        synthetic = Student.objects.create(
            external_student_id="9001",
            data_source=Student.DataSource.SYNTHETIC,
            full_name="Synthetic Student",
        )
        unrelated_oulad = Student.objects.create(
            external_student_id="7777",
            data_source=Student.DataSource.OULAD,
            full_name="",
        )
        unrelated_module = Module.objects.create(code="ZZZ", name="Unrelated")
        user = User.objects.create_user(
            username="existing_user", password="testpass123", role="lecturer"
        )

        self.run_command()

        synthetic.refresh_from_db()
        unrelated_oulad.refresh_from_db()
        unrelated_module.refresh_from_db()
        self.assertEqual(synthetic.full_name, "Synthetic Student")
        self.assertEqual(unrelated_oulad.external_student_id, "7777")
        self.assertEqual(unrelated_module.name, "Unrelated")
        self.assertTrue(User.objects.filter(pk=user.pk).exists())
        self.assertTrue(Student.objects.filter(pk=synthetic.pk).exists())
        self.assertTrue(Student.objects.filter(pk=unrelated_oulad.pk).exists())


class OuladImportModeTests(OuladImportTestBase):
    def test_dry_run_validates_without_writing(self):
        output = self.run_command(dry_run=True)

        self.assertIn("validation passed", output.lower())
        self.assertEqual(Module.objects.count(), 0)
        self.assertEqual(CourseOffering.objects.count(), 0)
        self.assertEqual(Student.objects.count(), 0)
        self.assertEqual(Enrollment.objects.count(), 0)
        self.assertEqual(Assessment.objects.count(), 0)
        self.assertEqual(Submission.objects.count(), 0)
        self.assertEqual(VLEMaterial.objects.count(), 0)

    def test_repeated_import_is_idempotent(self):
        self.run_command()
        first_counts = {
            "modules": Module.objects.count(),
            "offerings": CourseOffering.objects.count(),
            "students": Student.objects.count(),
            "enrollments": Enrollment.objects.count(),
            "assessments": Assessment.objects.count(),
            "submissions": Submission.objects.count(),
            "materials": VLEMaterial.objects.count(),
        }

        output = self.run_command()

        self.assertIn("already complete", output.lower())
        self.assertEqual(
            first_counts,
            {
                "modules": Module.objects.count(),
                "offerings": CourseOffering.objects.count(),
                "students": Student.objects.count(),
                "enrollments": Enrollment.objects.count(),
                "assessments": Assessment.objects.count(),
                "submissions": Submission.objects.count(),
                "materials": VLEMaterial.objects.count(),
            },
        )

    def test_dry_run_after_complete_import_writes_nothing(self):
        self.run_command()
        before = Submission.objects.count()
        output = self.run_command(dry_run=True)
        self.assertIn("already present", output.lower())
        self.assertEqual(Submission.objects.count(), before)

    def test_rejects_test_database_target(self):
        with patch.dict(
            connection.settings_dict, {"NAME": "test_student_prediction_test_db"}
        ):
            with self.assertRaises(CommandError):
                self.run_command(dry_run=True)
        self.assertEqual(Module.objects.count(), 0)

    def test_partial_import_stops_without_writing(self):
        partial = Module.objects.create(code="AAA", name="")
        with self.assertRaises(CommandError):
            self.run_command()
        self.assertEqual(Module.objects.count(), 1)
        self.assertTrue(Module.objects.filter(pk=partial.pk).exists())
        self.assertEqual(CourseOffering.objects.count(), 0)
        self.assertEqual(Student.objects.count(), 0)
        self.assertEqual(Enrollment.objects.count(), 0)


class OuladImportValidationTests(OuladImportTestBase):
    def assert_nothing_imported(self):
        self.assertEqual(Module.objects.count(), 0)
        self.assertEqual(CourseOffering.objects.count(), 0)
        self.assertEqual(Student.objects.count(), 0)
        self.assertEqual(Enrollment.objects.count(), 0)
        self.assertEqual(Assessment.objects.count(), 0)
        self.assertEqual(Submission.objects.count(), 0)
        self.assertEqual(VLEMaterial.objects.count(), 0)

    def test_missing_file_stops(self):
        (self.data_dir / "vle.csv").unlink()
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_missing_required_column_stops(self):
        self.rewrite_csv(
            "studentInfo.csv", lambda frame: frame.drop(columns=["final_result"])
        )
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_checksum_mismatch_stops(self):
        path = self.data_dir / "courses.csv"
        path.write_text(
            path.read_text().replace("AAA,2013J,268", "AAA,2013J,269")
        )
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_unknown_assessment_reference_stops(self):
        def make_unknown(frame):
            frame.loc[frame.index[0], "id_assessment"] = "9999"
            return frame

        self.rewrite_csv("studentAssessment.csv", make_unknown)
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_duplicate_grain_key_stops(self):
        self.append_line("courses.csv", "AAA,2013J,268")
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_duplicate_submission_key_stops(self):
        self.append_line("studentAssessment.csv", "1752,1001,18,0,78")
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_missing_registration_row_stops(self):
        self.rewrite_csv(
            "studentRegistration.csv",
            lambda frame: frame[frame["id_student"] != "1002"].reset_index(drop=True),
        )
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_out_of_range_score_stops(self):
        def make_invalid(frame):
            frame.loc[frame.index[0], "score"] = "101"
            return frame

        self.rewrite_csv("studentAssessment.csv", make_invalid)
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_cross_course_submission_stops(self):
        def make_cross_course(frame):
            frame.loc[frame.index[3], "id_student"] = "1001"
            return frame

        self.rewrite_csv("studentAssessment.csv", make_cross_course)
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_invalid_final_result_stops(self):
        def make_invalid(frame):
            frame.loc[frame.index[0], "final_result"] = "Unknown"
            return frame

        self.rewrite_csv("studentInfo.csv", make_invalid)
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_invalid_numeric_value_stops(self):
        def make_invalid(frame):
            frame.loc[frame.index[0], "weight"] = "not-a-number"
            return frame

        self.rewrite_csv("assessments.csv", make_invalid)
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_unregistration_before_registration_stops(self):
        def make_invalid(frame):
            frame.loc[frame.index[0], "date_unregistration"] = "-200"
            return frame

        self.rewrite_csv("studentRegistration.csv", make_invalid)
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_invalid_vle_week_range_stops(self):
        def make_invalid(frame):
            frame.loc[frame.index[1], "week_to"] = "0"
            return frame

        self.rewrite_csv("vle.csv", make_invalid)
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_row_count_mismatch_stops(self):
        self.append_line("studentRegistration.csv", "BBB,2014J,9999,1,?")
        with self.assertRaises(CommandError):
            self.run_command()
        self.assert_nothing_imported()

    def test_transaction_rolls_back_on_write_failure(self):
        original = oulad_import._bulk_create

        def failing_bulk_create(model, objects, batch_size=oulad_import.BATCH_SIZE):
            if model is Submission:
                raise RuntimeError("simulated submission write failure")
            return original(model, objects, batch_size)

        with patch(
            "academics.services.oulad_import._bulk_create",
            side_effect=failing_bulk_create,
        ):
            with self.assertRaises(RuntimeError):
                self.run_command()

        self.assertEqual(Module.objects.count(), 0)
        self.assertEqual(CourseOffering.objects.count(), 0)
        self.assertEqual(Student.objects.count(), 0)
        self.assertEqual(Enrollment.objects.count(), 0)
        self.assertEqual(Assessment.objects.count(), 0)
        self.assertEqual(Submission.objects.count(), 0)
        self.assertEqual(VLEMaterial.objects.count(), 0)
