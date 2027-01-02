"""Only for the disposable cluster started by local.sh."""
import os
import sys

from .profile import application_settings

if os.environ.get("YAWN_ENV", "local") != "local":
    raise RuntimeError("Hosted operation disabled")

globals().update(application_settings())
if os.getenv("YAWN_RUNTIME") == "stage-test":
    STATE = ROOT / ("private/stage-check" if os.getenv("YAWN_FRESH_CHECK") == "1" else "private/stage") / "business"
SESSION_COOKIE_NAME = "yawn_business"
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = STATE / "mail"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": "spend",
    "HOST": (STATE / "socket").read_text().strip(),
    "PORT": 5432,
    "USER": "evaluator" if sys.argv[1:2] == ["test"] else (
        "workspace" if sys.argv[1:2] in (["migrate"], ["makemigrations"]) else "reader_writer"),
    "TEST": {"NAME": os.getenv("YAWN_TEST_DB", "test_spend")},
}}
OPS_PATH = None if sys.argv[1:2] == ["test"] else STATE / "operations.sqlite3"
RECEIPT_FILE = None if sys.argv[1:2] == ["test"] else os.getenv("YAWN_RECEIPTS_FILE")
