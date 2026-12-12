"""Settings used only for automated tests.

Tests run against a dedicated, isolated PostgreSQL test role/database. The
normal application database configured through ``DB_*`` environment variables
is never used by this module, so running tests cannot modify development data.

Usage::

    DJANGO_SETTINGS_MODULE=student_prediction.test_settings \
        .venv/bin/python manage.py test

The connection values are read from ``TEST_DB_*`` environment variables (see
``.env.example``). Django creates and destroys its own ``test_`` database using
the dedicated test role, which is the only role granted ``CREATEDB``.
"""

import os

from .settings import *  # noqa: F401,F403


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("TEST_DB_NAME", "student_prediction_test_db"),
        "USER": os.getenv("TEST_DB_USER", "student_prediction_test_user"),
        "PASSWORD": os.getenv("TEST_DB_PASSWORD", ""),
        "HOST": os.getenv("TEST_DB_HOST", "127.0.0.1"),
        "PORT": os.getenv("TEST_DB_PORT", "55432"),
        "TEST": {
            # Explicit name so it can never collide with the application database.
            "NAME": os.getenv(
                "TEST_DB_TEST_NAME", "test_student_prediction_test_db"
            ),
        },
    }
}
