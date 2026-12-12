"""Tests for the Phase 1B.2b OULAD ``studentVle.csv`` import.

The tests use small fictional CSV fixtures written to a temporary directory and
run against the dedicated PostgreSQL test database configured in
``student_prediction.test_settings``. The development database is never used.
"""

from __future__ import annotations

import csv
import json
import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase

from .models import (
    CourseOffering,
    Enrollment,
    Module,
    Student,
    VLEInteraction,
    VLEMaterial,
)
from .services import oulad_vle_import
from .services.oulad_import import sha256_file
from .services.oulad_vle_import import (
    OuladVleImportConflictError,
    OuladVleValidationError,
    run_vle_import,
)

FILE_NAME = "studentVle.csv"
HEADER = "code_module,code_presentation,id_student,id_site,date,sum_click\n"

# Four aggregated keys. The first key has two source rows (4 + 1 clicks), so a
# correct importer must store 5 clicks at that key rather than two rows.
DEFAULT_VLE = HEADER + """AAA,2013J,1001,546943,-10,4
AAA,2013J,1001,546943,-10,1
AAA,2013J,1001,546943,5,2
AAA,2013J,1002,546712,0,3
BBB,2014J,1002,546944,10,7
"""


class OuladVleImportTestBase(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.data_dir = Path(self.temp_dir.name)
        self.profile_path = self.data_dir / "profile.json"
        self.write_vle(DEFAULT_VLE)
        self.core = self.create_core_data()

        # The service refuses names that look like test databases. The tests
        # still execute against the real Django test connection; only the
        # reported name is changed so the guard can be exercised realistically.
        self.database_patch = patch.dict(
            connection.settings_dict,
            {"NAME": "student_prediction_import_target"},
        )
        self.database_patch.start()
        self.addCleanup(self.database_patch.stop)

    def create_core_data(self):
        module_a = Module.objects.create(code="AAA", name="")
        module_b = Module.objects.create(code="BBB", name="")
        offering_a = CourseOffering.objects.create(
            module=module_a,
            presentation_code="2013J",
            duration_days=268,
        )
        offering_b = CourseOffering.objects.create(
            module=module_b,
            presentation_code="2014J",
            duration_days=240,
        )
        student_1 = Student.objects.create(
            external_student_id="1001",
            full_name="",
            data_source=Student.DataSource.OULAD,
        )
        student_2 = Student.objects.create(
            external_student_id="1002",
            full_name="",
            data_source=Student.DataSource.OULAD,
        )
        enrollment_1 = Enrollment.objects.create(
            student=student_1,
            course_offering=offering_a,
        )
        enrollment_2 = Enrollment.objects.create(
            student=student_2,
            course_offering=offering_a,
        )
        enrollment_3 = Enrollment.objects.create(
            student=student_2,
            course_offering=offering_b,
        )
        material_1 = VLEMaterial.objects.create(
            external_site_id="546943",
            course_offering=offering_a,
            activity_type="resource",
        )
        material_2 = VLEMaterial.objects.create(
            external_site_id="546712",
            course_offering=offering_a,
            activity_type="oucontent",
        )
        material_3 = VLEMaterial.objects.create(
            external_site_id="546944",
            course_offering=offering_b,
            activity_type="forumng",
        )
        return {
            "module_a": module_a,
            "module_b": module_b,
            "offering_a": offering_a,
            "offering_b": offering_b,
            "student_1": student_1,
            "student_2": student_2,
            "enrollment_1": enrollment_1,
            "enrollment_2": enrollment_2,
            "enrollment_3": enrollment_3,
            "material_1": material_1,
            "material_2": material_2,
            "material_3": material_3,
        }

    def write_vle(self, content: str):
        (self.data_dir / FILE_NAME).write_text(content, encoding="utf-8")
        self.write_profile()

    def _profile(self, *, sha256=None, rows=None, include_duplicates=True):
        path = self.data_dir / FILE_NAME
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = list(reader.fieldnames or [])
            records = list(reader)

        meta = {
            "sha256": sha256 or sha256_file(path),
            "rows": len(records) if rows is None else rows,
        }

        grain = [
            "code_module",
            "code_presentation",
            "id_student",
            "id_site",
            "date",
        ]
        if include_duplicates and all(name in fieldnames for name in grain):
            keys = {tuple(record[name] for name in grain) for record in records}
            full_rows = [tuple(record.get(name, "") for name in fieldnames) for record in records]
            meta["duplicates"] = {
                "distinct_grain_keys": len(keys),
                "duplicate_rows_at_grain": len(records) - len(keys),
                "exact_duplicate_rows": len(full_rows) - len(set(full_rows)),
            }

        return {"files": {FILE_NAME: meta}}

    def write_profile(self, **overrides):
        self.profile_path.write_text(
            json.dumps(self._profile(**overrides)), encoding="utf-8"
        )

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
        call_command("import_oulad_vle", **options)
        return stdout.getvalue()

    def run_service(self, *, dry_run=False):
        return run_vle_import(self.data_dir, self.profile_path, dry_run=dry_run)

    def interactions(self):
        return list(
            VLEInteraction.objects.order_by(
                "enrollment_id", "material_id", "interaction_date_days"
            ).values_list(
                "enrollment_id",
                "material_id",
                "interaction_date_days",
                "sum_click",
            )
        )

    def assert_nothing_imported(self):
        self.assertEqual(VLEInteraction.objects.count(), 0)


class OuladVleImportSuccessTests(OuladVleImportTestBase):
    def test_imports_aggregated_rows_and_maps_foreign_keys(self):
        summary = self.run_service()

        self.assertEqual(summary.status, "empty")
        self.assertEqual(summary.created_rows, 4)
        self.assertEqual(summary.expected_insert_rows, 4)
        self.assertEqual(VLEInteraction.objects.count(), 4)

        core = self.core
        exact_duplicate_key = VLEInteraction.objects.get(
            enrollment=core["enrollment_1"],
            material=core["material_1"],
            interaction_date_days=-10,
        )
        # The source contains two separate rows with 4 and 1 clicks. Both are
        # activity records, so the aggregated value must be 5.
        self.assertEqual(exact_duplicate_key.sum_click, 5)

        later_day = VLEInteraction.objects.get(
            enrollment=core["enrollment_1"],
            material=core["material_1"],
            interaction_date_days=5,
        )
        self.assertEqual(later_day.sum_click, 2)

        other_student = VLEInteraction.objects.get(
            enrollment=core["enrollment_2"],
            material=core["material_2"],
            interaction_date_days=0,
        )
        self.assertEqual(other_student.sum_click, 3)

        other_offering = VLEInteraction.objects.get(
            enrollment=core["enrollment_3"],
            material=core["material_3"],
            interaction_date_days=10,
        )
        self.assertEqual(other_offering.sum_click, 7)

    def test_aggregation_sums_non_identical_rows_at_the_same_key(self):
        self.write_vle(
            HEADER
            + "AAA,2013J,1001,546943,-10,4\n"
            + "AAA,2013J,1001,546943,-10,3\n"
        )

        summary = self.run_service()

        self.assertEqual(summary.raw_rows, 2)
        self.assertEqual(summary.distinct_keys, 1)
        self.assertEqual(summary.excess_rows, 1)
        self.assertEqual(summary.exact_duplicate_rows, 0)
        self.assertEqual(summary.raw_total_clicks, 7)
        self.assertEqual(summary.aggregated_rows, 1)
        self.assertEqual(summary.aggregated_total_clicks, 7)
        self.assertEqual(VLEInteraction.objects.count(), 1)
        self.assertEqual(VLEInteraction.objects.get().sum_click, 7)

    def test_exact_duplicate_rows_are_summed_not_discarded(self):
        self.write_vle(
            HEADER
            + "AAA,2013J,1001,546943,-10,4\n"
            + "AAA,2013J,1001,546943,-10,4\n"
        )

        summary = self.run_service()

        self.assertEqual(summary.raw_rows, 2)
        self.assertEqual(summary.distinct_keys, 1)
        self.assertEqual(summary.excess_rows, 1)
        self.assertEqual(summary.exact_duplicate_rows, 1)
        self.assertEqual(summary.raw_total_clicks, 8)
        self.assertEqual(summary.aggregated_rows, 1)
        self.assertEqual(summary.aggregated_total_clicks, 8)
        self.assertEqual(VLEInteraction.objects.count(), 1)
        self.assertEqual(VLEInteraction.objects.get().sum_click, 8)

    def test_preserves_total_clicks_and_negative_days(self):
        summary = self.run_service()

        self.assertEqual(summary.raw_rows, 5)
        self.assertEqual(summary.distinct_keys, 4)
        self.assertEqual(summary.excess_rows, 1)
        self.assertEqual(summary.exact_duplicate_rows, 0)
        self.assertEqual(summary.raw_total_clicks, 17)
        self.assertEqual(summary.aggregated_total_clicks, 17)
        self.assertEqual(summary.negative_rows, 1)
        self.assertEqual(summary.min_date, -10)
        self.assertEqual(summary.max_date, 10)
        self.assertEqual(
            sum(VLEInteraction.objects.values_list("sum_click", flat=True)), 17
        )
        self.assertTrue(
            VLEInteraction.objects.filter(interaction_date_days=-10).exists()
        )

    def test_keeps_separate_dates_and_offerings_separate(self):
        self.run_service()

        core = self.core
        same_material_days = list(
            VLEInteraction.objects.filter(
                enrollment=core["enrollment_1"],
                material=core["material_1"],
            )
            .order_by("interaction_date_days")
            .values_list("interaction_date_days", "sum_click")
        )
        self.assertEqual(same_material_days, [(-10, 5), (5, 2)])

        offerings = set(
            VLEInteraction.objects.values_list(
                "enrollment__course_offering__module__code", flat=True
            )
        )
        self.assertEqual(offerings, {"AAA", "BBB"})

    def test_referential_checks_are_clean(self):
        summary = self.run_service()

        self.assertEqual(summary.unresolved_offerings, 0)
        self.assertEqual(summary.unresolved_enrollments, 0)
        self.assertEqual(summary.unresolved_materials, 0)
        self.assertEqual(summary.ambiguous_sites, 0)
        self.assertEqual(summary.cross_course_rows, 0)
        self.assertEqual(summary.max_aggregated_clicks, 7)
        self.assertGreater(summary.duration_seconds, 0)
        self.assertTrue(summary.statistics_updated)

    def test_import_preserves_unrelated_records(self):
        unrelated_module = Module.objects.create(code="ZZZ", name="Unrelated")
        unrelated_offering = CourseOffering.objects.create(
            module=unrelated_module,
            presentation_code="2020J",
            duration_days=200,
        )
        synthetic_student = Student.objects.create(
            external_student_id="9001",
            full_name="Synthetic Student",
            data_source=Student.DataSource.SYNTHETIC,
        )
        unrelated_enrollment = Enrollment.objects.create(
            student=synthetic_student,
            course_offering=unrelated_offering,
        )
        unrelated_material = VLEMaterial.objects.create(
            external_site_id="900001",
            course_offering=unrelated_offering,
            activity_type="resource",
        )
        unrelated_interaction = VLEInteraction.objects.create(
            enrollment=unrelated_enrollment,
            material=unrelated_material,
            interaction_date_days=1,
            sum_click=99,
        )

        # A synthetic student may also be enrolled in a course that has OULAD
        # data. Their interactions must not be counted as OULAD source rows.
        synthetic_in_source = Student.objects.create(
            external_student_id="9002",
            full_name="Another Synthetic",
            data_source=Student.DataSource.SYNTHETIC,
        )
        source_offering_enrollment = Enrollment.objects.create(
            student=synthetic_in_source,
            course_offering=self.core["offering_a"],
        )
        synthetic_interaction = VLEInteraction.objects.create(
            enrollment=source_offering_enrollment,
            material=self.core["material_1"],
            interaction_date_days=2,
            sum_click=88,
        )

        self.run_service()

        unrelated_interaction.refresh_from_db()
        synthetic_interaction.refresh_from_db()
        self.assertEqual(unrelated_interaction.sum_click, 99)
        self.assertEqual(synthetic_interaction.sum_click, 88)
        self.assertTrue(
            VLEInteraction.objects.filter(pk=unrelated_interaction.pk).exists()
        )
        self.assertTrue(
            VLEInteraction.objects.filter(pk=synthetic_interaction.pk).exists()
        )
        self.assertEqual(VLEInteraction.objects.count(), 6)


class OuladVleImportModeTests(OuladVleImportTestBase):
    def test_dry_run_validates_and_aggregates_without_writing(self):
        output = self.run_command(dry_run=True)

        self.assertIn("DRY RUN", output)
        self.assertIn("Excess grain rows", output)
        self.assertIn("Largest click value", output)
        self.assertIn("4 rows would be inserted", output)
        self.assertIn("No records were written", output)
        self.assert_nothing_imported()
        self.assertEqual(Module.objects.count(), 2)
        self.assertEqual(Enrollment.objects.count(), 3)
        self.assertEqual(VLEMaterial.objects.count(), 3)

    def test_repeated_import_is_idempotent(self):
        first_output = self.run_command()
        self.assertIn("Import completed successfully", first_output)
        first = self.interactions()

        second_output = self.run_command()

        self.assertIn("already complete", second_output.lower())
        self.assertIn("no records were written", second_output.lower())
        self.assertEqual(self.interactions(), first)
        self.assertEqual(len(first), 4)

    def test_dry_run_after_complete_import_writes_nothing(self):
        self.run_command()
        before = self.interactions()

        output = self.run_command(dry_run=True)

        self.assertIn("already present", output.lower())
        self.assertEqual(self.interactions(), before)


class OuladVleImportValidationTests(OuladVleImportTestBase):
    def test_missing_required_column_stops(self):
        self.write_vle(
            "code_module,code_presentation,id_student,id_site,date\n"
            "AAA,2013J,1001,546943,-10\n"
        )

        with self.assertRaises(CommandError):
            self.run_command()

        self.assert_nothing_imported()

    def test_non_numeric_value_stops(self):
        self.write_vle(
            HEADER + "AAA,2013J,not-a-number,546943,-10,4\n"
        )

        with self.assertRaises(CommandError):
            self.run_command()

        self.assert_nothing_imported()

    def test_negative_click_count_stops(self):
        self.write_vle(
            HEADER + "AAA,2013J,1001,546943,-10,-1\n"
        )

        with self.assertRaises(OuladVleValidationError) as context:
            self.run_service()

        self.assertTrue(
            any("negative" in message.lower() for message in context.exception.errors)
        )
        self.assert_nothing_imported()

    def test_unknown_student_stops_without_partial_import(self):
        self.write_vle(
            DEFAULT_VLE.replace("AAA,2013J,1001", "AAA,2013J,9999", 1)
        )

        with self.assertRaises(OuladVleValidationError) as context:
            self.run_service()

        self.assertTrue(
            any(
                "no OULAD enrollment" in message
                for message in context.exception.errors
            )
        )
        self.assert_nothing_imported()

    def test_unknown_material_stops(self):
        self.write_vle(
            DEFAULT_VLE.replace("546943", "999999", 1)
        )

        with self.assertRaises(OuladVleValidationError) as context:
            self.run_service()

        self.assertTrue(
            any(
                "does not exist in the same offering" in message
                for message in context.exception.errors
            )
        )
        self.assert_nothing_imported()

    def test_unknown_offering_stops(self):
        self.write_vle(
            DEFAULT_VLE.replace("AAA,2013J,1001", "CCC,2013J,1001", 1)
        )

        with self.assertRaises(OuladVleValidationError) as context:
            self.run_service()

        self.assertTrue(
            any(
                "module/presentation that does not exist" in message
                for message in context.exception.errors
            )
        )
        self.assert_nothing_imported()

    def test_cross_course_material_reference_stops(self):
        # Site 546944 belongs to BBB/2014J, but this row claims AAA/2013J.
        self.write_vle(
            DEFAULT_VLE.replace("AAA,2013J,1001,546943", "AAA,2013J,1001,546944", 1)
        )

        with self.assertRaises(OuladVleValidationError) as context:
            self.run_service()

        self.assertTrue(
            any(
                "differs from the student's enrollment offering" in message
                for message in context.exception.errors
            )
        )
        self.assert_nothing_imported()

    def test_checksum_mismatch_stops(self):
        self.write_profile(sha256="0" * 64)

        with self.assertRaises(OuladVleValidationError) as context:
            self.run_service()

        self.assertTrue(
            any("SHA-256 checksum" in message for message in context.exception.errors)
        )
        self.assert_nothing_imported()

    def test_row_count_mismatch_stops(self):
        self.write_profile(rows=999)

        with self.assertRaises(OuladVleValidationError) as context:
            self.run_service()

        self.assertTrue(
            any("actual row count" in message for message in context.exception.errors)
        )
        self.assert_nothing_imported()

    def test_duplicate_statistics_mismatch_stops(self):
        profile = self._profile()
        profile["files"][FILE_NAME]["duplicates"]["exact_duplicate_rows"] = 99
        self.profile_path.write_text(json.dumps(profile), encoding="utf-8")

        with self.assertRaises(OuladVleValidationError) as context:
            self.run_service()

        self.assertTrue(
            any(
                "exact duplicate rows" in message
                for message in context.exception.errors
            )
        )
        self.assert_nothing_imported()

    def test_aggregated_click_capacity_is_checked(self):
        with patch.object(oulad_vle_import, "MAX_POSITIVE_INTEGER", 4):
            with self.assertRaises(OuladVleValidationError) as context:
                self.run_service()

        self.assertTrue(
            any(
                "PositiveIntegerField maximum" in message
                for message in context.exception.errors
            )
        )
        self.assert_nothing_imported()

    def test_write_failure_rolls_back_the_whole_transaction(self):
        original = oulad_vle_import._insert_expected

        def insert_then_fail(cursor):
            original(cursor)
            raise RuntimeError("simulated VLE write failure")

        with patch.object(
            oulad_vle_import,
            "_insert_expected",
            side_effect=insert_then_fail,
        ):
            with self.assertRaises(RuntimeError):
                self.run_command()

        self.assert_nothing_imported()


class OuladVleImportStateTests(OuladVleImportTestBase):
    def test_conflicting_click_values_abort_without_changes(self):
        self.run_service()
        row = VLEInteraction.objects.get(
            enrollment=self.core["enrollment_1"],
            material=self.core["material_1"],
            interaction_date_days=-10,
        )
        row.sum_click = 999
        row.save(update_fields=["sum_click"])
        before = self.interactions()

        with self.assertRaises(OuladVleImportConflictError) as context:
            self.run_service()

        self.assertTrue(
            any("Click-value mismatches" in detail for detail in context.exception.details)
        )
        row.refresh_from_db()
        self.assertEqual(row.sum_click, 999)
        self.assertEqual(self.interactions(), before)
        self.assertEqual(VLEInteraction.objects.count(), 4)

    def test_partial_import_aborts_and_preserves_existing_rows(self):
        partial = VLEInteraction.objects.create(
            enrollment=self.core["enrollment_1"],
            material=self.core["material_1"],
            interaction_date_days=-10,
            sum_click=5,
        )

        with self.assertRaises(OuladVleImportConflictError) as context:
            self.run_service()

        self.assertTrue(
            any("Missing interaction keys" in detail for detail in context.exception.details)
        )
        self.assertTrue(VLEInteraction.objects.filter(pk=partial.pk).exists())
        self.assertEqual(VLEInteraction.objects.count(), 1)
