"""Only for the disposable cluster started by local.sh."""
import sys
from pilot.settings import *  # noqa: F403

if os.environ.get("YAWN_ENV", "local") != "local":
    raise RuntimeError("Hosted operation disabled")

STATE = ROOT / "private/enterprise"
ROOT_URLCONF = "enterprise.urls"
INSTALLED_APPS = [*INSTALLED_APPS[:-1], "enterprise"]
TEMPLATES[0]["DIRS"] = [ROOT / "enterprise/templates", ROOT / "pilot/templates"]
SESSION_COOKIE_NAME = "yawn_business"
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = STATE / "mail"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + name + "Validator", "OPTIONS": options}
    for name, options in [
        ("UserAttributeSimilarity", {}), ("MinimumLength", {"min_length": 12}),
        ("CommonPassword", {}), ("NumericPassword", {}),
    ]
]
PASSWORD_RESET_TIMEOUT = 1800
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": "spend",
    "HOST": (STATE / "socket").read_text().strip(),
    "PORT": 5432,
    "USER": "evaluator" if sys.argv[1:2] == ["test"] else (
        "workspace" if sys.argv[1:2] in (["migrate"], ["makemigrations"]) else "reader_writer"),
    "TEST": {"NAME": os.getenv("YAWN_TEST_DB", "test_spend")},
}}


# Resolve the authenticated seat before CSRF accesses a multipart body.
MIDDLEWARE = MIDDLEWARE.copy()
auth = "django.contrib.auth.middleware.AuthenticationMiddleware"
MIDDLEWARE.remove(auth)
csrf = MIDDLEWARE.index("django.middleware.csrf.CsrfViewMiddleware")
MIDDLEWARE[csrf:csrf] = [auth, "enterprise.intake.authorize_upload"]

OPS_PATH = None if sys.argv[1:2] == ["test"] else STATE / "operations.sqlite3"
MIDDLEWARE.insert(0, "enterprise.ops.measure")
MIDDLEWARE.insert(MIDDLEWARE.index("pilot.boundary.local") + 1, "enterprise.limits.local_identity")
