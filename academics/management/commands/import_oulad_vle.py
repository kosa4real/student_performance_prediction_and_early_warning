"""Import the OULAD ``studentVle.csv`` file (Phase 1B.2b).

Examples::

    python manage.py import_oulad_vle --data-dir datasets/raw/oulad --dry-run
    python manage.py import_oulad_vle --data-dir datasets/raw/oulad

The six core OULAD files must already have been imported with
``python manage.py import_oulad``. This command streams ``studentVle.csv`` into
a PostgreSQL staging table, validates it, aggregates it to the
``VLEInteraction`` grain and inserts the result in one transaction.
"""

from pathlib import Path

import psycopg
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from academics.services.oulad_vle_import import (
    OuladVleImportConflictError,
    OuladVleValidationError,
    run_vle_import,
)


class Command(BaseCommand):
    help = (
        "Validate and import studentVle.csv as aggregated VLEInteraction rows. "
        "The six core OULAD files must already be imported."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--data-dir",
            default=str(settings.BASE_DIR / "datasets" / "raw" / "oulad"),
            help="Directory containing studentVle.csv.",
        )
        parser.add_argument(
            "--profile",
            default=str(
                settings.BASE_DIR / "datasets" / "processed" / "oulad_profile.json"
            ),
            help=(
                "Exploration profile JSON used for SHA-256, row-count and "
                "duplicate verification."
            ),
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help=(
                "Stage, validate and aggregate the CSV, report the expected "
                "result, then roll back without writing VLEInteraction rows."
            ),
        )

    def handle(self, *args, **options):
        data_dir = Path(options["data_dir"])
        profile_path = Path(options["profile"])
        dry_run = options["dry_run"]

        self.stdout.write("OULAD VLE interaction import (Phase 1B.2b)")
        self.stdout.write(f"Data directory  : {data_dir}")
        self.stdout.write(f"Profile         : {profile_path}")
        self.stdout.write(f"Mode            : {'DRY RUN' if dry_run else 'IMPORT'}")
        self.stdout.write("")

        try:
            summary = run_vle_import(data_dir, profile_path, dry_run=dry_run)
        except OuladVleValidationError as exc:
            self.stderr.write(
                self.style.ERROR("Validation failed. Nothing was imported.")
            )
            for message in exc.errors:
                self.stderr.write(f"  - {message}")
            raise CommandError("OULAD VLE import aborted: validation failed.")
        except OuladVleImportConflictError as exc:
            self.stderr.write(self.style.ERROR(str(exc)))
            for message in exc.details:
                self.stderr.write(f"  - {message}")
            raise CommandError("OULAD VLE import aborted: database conflict.")
        except (DatabaseError, psycopg.Error) as exc:
            self.stderr.write(
                self.style.ERROR(
                    "The database reported an error. The transaction was rolled "
                    "back and nothing was imported."
                )
            )
            self.stderr.write(f"  - {exc}")
            raise CommandError("OULAD VLE import aborted: database error.")

        database = summary.database
        self.stdout.write(
            f"Target database : {database['name']} "
            f"({database['vendor']} at "
            f"{database['host'] or 'local'}:{database['port'] or 'default'})"
        )
        self.stdout.write("")

        self.stdout.write("Raw source (studentVle.csv):")
        expected = (
            f" (profile: {summary.expected_raw_rows:,})"
            if summary.expected_raw_rows is not None
            else ""
        )
        self.stdout.write(f"  Rows                    {summary.raw_rows:>12,}{expected}")
        self.stdout.write(
            f"  Distinct interaction keys {summary.distinct_keys:>11,}"
        )
        self.stdout.write(
            f"  Excess grain rows       {summary.excess_rows:>12,}"
        )
        self.stdout.write(
            f"  Exact duplicate rows    {summary.exact_duplicate_rows:>12,}"
        )
        self.stdout.write(
            f"  Total clicks            {summary.raw_total_clicks:>12,}"
        )
        self.stdout.write("")

        self.stdout.write("Aggregated interaction grain:")
        self.stdout.write(f"  Rows                    {summary.aggregated_rows:>12,}")
        self.stdout.write(
            f"  Total clicks            {summary.aggregated_total_clicks:>12,}"
        )
        self.stdout.write(
            f"  Date range              {summary.min_date} to {summary.max_date} "
            f"({summary.negative_rows:,} negative-day rows)"
        )
        self.stdout.write(
            f"  Largest click value     {summary.max_aggregated_clicks:>12,}"
        )
        self.stdout.write("")

        self.stdout.write("Referential checks:")
        self.stdout.write(
            f"  Unresolved module/presentation {summary.unresolved_offerings:>8,}"
        )
        self.stdout.write(
            f"  Unresolved enrollments          {summary.unresolved_enrollments:>8,}"
        )
        self.stdout.write(
            f"  Unresolved materials            {summary.unresolved_materials:>8,}"
        )
        self.stdout.write(
            f"  Ambiguous site ids              {summary.ambiguous_sites:>8,}"
        )
        self.stdout.write(
            f"  Cross-course interactions       {summary.cross_course_rows:>8,}"
        )
        self.stdout.write("")

        self.stdout.write(f"Destination state: {summary.status}")
        self.stdout.write(
            f"  Existing VLE interactions       {summary.existing_rows:>8,}"
        )
        self.stdout.write(
            f"  Existing total clicks           {summary.existing_total_clicks:>8,}"
        )
        self.stdout.write(
            f"  Rows expected to be inserted    {summary.expected_insert_rows:>8,}"
        )
        self.stdout.write(f"  Rows actually inserted          {summary.created_rows:>8,}")
        self.stdout.write(
            f"  Table statistics refreshed      {'yes' if summary.statistics_updated else 'no'}"
        )
        self.stdout.write("")

        if dry_run:
            if summary.status == "complete":
                self.stdout.write(
                    self.style.SUCCESS(
                        "Dry run complete: this exact VLE interaction set is "
                        "already present; a real run would write nothing."
                    )
                )
            else:
                self.stdout.write(
                    self.style.SUCCESS(
                        "Dry run complete: validation passed and "
                        f"{summary.expected_insert_rows:,} rows would be inserted. "
                        "No records were written."
                    )
                )
        elif summary.status == "complete":
            self.stdout.write(
                self.style.SUCCESS(
                    "Import already complete: no records were written and the "
                    "existing click values match the source."
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Import completed successfully: {summary.created_rows:,} "
                    "VLE interaction rows created."
                )
            )

        self.stdout.write(f"Elapsed: {summary.duration_seconds:.2f}s")
