"""Import the approved OULAD core CSV files (Phase 1B.2a).

Examples::

    python manage.py import_oulad --data-dir datasets/raw/oulad --dry-run
    python manage.py import_oulad --data-dir datasets/raw/oulad

This command imports ``courses.csv``, ``studentInfo.csv``,
``studentRegistration.csv``, ``assessments.csv``, ``studentAssessment.csv`` and
``vle.csv`` only. It does **not** import ``studentVle.csv`` and does not create
``VLEInteraction`` rows.
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from academics.services.oulad_import import (
    OuladImportConflictError,
    OuladValidationError,
    run_oulad_import,
)


class Command(BaseCommand):
    help = (
        "Validate and import the six approved OULAD core CSV files "
        "(courses, studentInfo, studentRegistration, assessments, "
        "studentAssessment, vle). studentVle.csv is not imported."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--data-dir",
            default=str(settings.BASE_DIR / "datasets" / "raw" / "oulad"),
            help="Directory containing the raw OULAD CSV files.",
        )
        parser.add_argument(
            "--profile",
            default=str(
                settings.BASE_DIR / "datasets" / "processed" / "oulad_profile.json"
            ),
            help=(
                "Exploration profile JSON used for SHA-256 and row-count "
                "verification."
            ),
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate and report what would happen without writing to the database.",
        )

    def handle(self, *args, **options):
        data_dir = Path(options["data_dir"])
        profile_path = Path(options["profile"])
        dry_run = options["dry_run"]

        self.stdout.write("OULAD core import (Phase 1B.2a)")
        self.stdout.write(f"Data directory : {data_dir}")
        self.stdout.write(f"Profile         : {profile_path}")
        self.stdout.write(f"Mode            : {'DRY RUN' if dry_run else 'IMPORT'}")
        self.stdout.write("")

        try:
            summary = run_oulad_import(
                data_dir, profile_path, dry_run=dry_run
            )
        except OuladValidationError as exc:
            self.stderr.write(self.style.ERROR("Validation failed. Nothing was imported."))
            for message in exc.errors:
                self.stderr.write(f"  - {message}")
            raise CommandError("OULAD import aborted: validation failed.")
        except OuladImportConflictError as exc:
            self.stderr.write(self.style.ERROR(str(exc)))
            for message in exc.details:
                self.stderr.write(f"  - {message}")
            raise CommandError("OULAD import aborted: database conflict.")

        self.stdout.write(
            f"Target database : {summary.database['name']} "
            f"({summary.database['vendor']} at "
            f"{summary.database['host'] or 'local'}:"
            f"{summary.database['port'] or 'default'})"
        )
        self.stdout.write("")
        self.stdout.write("Source rows:")
        for name, rows in summary.source_rows.items():
            self.stdout.write(f"  {name:<24} {rows:>8,}")

        self.stdout.write("")
        self.stdout.write("Expected records from the six files:")
        for name, count in summary.expected_counts.items():
            self.stdout.write(f"  {name:<20} {count:>8,}")

        self.stdout.write("")
        self.stdout.write(
            f"Existing related records: {self._format_counts(summary.existing_counts)}"
        )
        self.stdout.write(f"Database state: {summary.status}")

        if dry_run:
            if summary.status == "complete":
                self.stdout.write(
                    self.style.SUCCESS(
                        "Dry run complete: this exact import is already present; "
                        "a real run would write nothing."
                    )
                )
            elif summary.status == "empty":
                self.stdout.write(
                    self.style.SUCCESS(
                        "Dry run complete: validation passed and the target "
                        "database is empty for these keys. No records written."
                    )
                )
        else:
            if summary.status == "complete":
                self.stdout.write(
                    self.style.SUCCESS(
                        "Import already complete: no records were written."
                    )
                )
            else:
                self.stdout.write("")
                self.stdout.write("Records created:")
                for name, count in summary.created_counts.items():
                    self.stdout.write(f"  {name:<20} {count:>8,}")
                self.stdout.write(
                    self.style.SUCCESS("Import completed successfully.")
                )

        self.stdout.write(f"Elapsed: {summary.duration_seconds:.2f}s")

    @staticmethod
    def _format_counts(counts):
        return ", ".join(f"{name}={value:,}" for name, value in counts.items())
