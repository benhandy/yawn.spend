"""Offline readiness review only. This is deliberately not a settings module."""
import os
from pathlib import Path
import re
import ssl
import stat

from django.core.exceptions import ImproperlyConfigured

from .boundaries import hosted_options
from .profile import application_settings


def read_mount(path, *, private):
    """Validate and read the same file descriptor. Reject aliases and special files."""
    if not path.is_absolute():
        raise ImproperlyConfigured("Absolute mount path required")
    limit = 4096 if private else 1024 * 1024
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_size > limit
                    or info.st_uid not in (0, os.geteuid()) or info.st_mode & 0o022):
                raise ImproperlyConfigured("Invalid mounted file")
            if private and (stat.S_IMODE(info.st_mode) not in (0o400, 0o600) or info.st_nlink != 1):
                raise ImproperlyConfigured("Invalid secret permissions")
            with open(fd, "rb", closefd=False) as stream:
                data = stream.read(limit + 1)
            if not data or len(data) != info.st_size:
                raise ImproperlyConfigured("Empty or changed mounted file")
            return data.decode("utf-8")
        finally:
            os.close(fd)
    except (OSError, ValueError):
        raise ImproperlyConfigured("Unreadable mounted file") from None


def _secret(env, name):
    value = read_mount(Path(env.get(name, "")), private=True).removesuffix("\n")
    if not value or not value.isprintable() or value != value.strip():
        raise ImproperlyConfigured(name)
    return value


def mounted_secret(env, name, minimum=32):
    path = Path(env.get(name, ""))
    if path.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ImproperlyConfigured("Keep mounted secrets outside the source tree")
    value = _secret(env, name)
    if len(value) < minimum:
        raise ImproperlyConfigured("Short mounted secret")
    return value


def _hostname(name):
    labels = name.split(".")
    return (len(name) <= 253 and len(labels) >= 2 and labels[-1].isalpha() and len(labels[-1]) >= 2
            and labels[-1] not in ("local", "localhost")
            and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                    for label in labels))


def profile(env):
    # Never review a mixture of the local rehearsal and the file-only profile.
    allowed = {"YAWN_ENV", "YAWN_APP_ORIGIN", "YAWN_DB_HOST", "YAWN_DB_NAME", "YAWN_DB_USER",
               "YAWN_DB_PASSWORD_FILE", "YAWN_DB_CA_FILE", "YAWN_SECRET_KEY_FILE",
               "YAWN_SITE_PROFILE", "YAWN_SITE_ORIGIN", "YAWN_FREE_WORKSPACES",
               "YAWN_FREE_REVIEWERS", "YAWN_FREE_IMPORTS"}
    overrides = {k for k in env if k.startswith(("PG", "DJANGO_", "YAWN_", "SPEND_"))}
    if env.get("YAWN_ENV") != "hosted-check" or overrides - allowed or "DATABASE_URL" in env:
        raise ImproperlyConfigured("Conflicting hosted configuration")
    origin = env.get("YAWN_APP_ORIGIN", "")
    host = origin.removeprefix("https://")
    database = env.get("YAWN_DB_HOST", "")
    name = env.get("YAWN_DB_NAME", "")
    role = env.get("YAWN_DB_USER", "")
    if not origin.startswith("https://") or not _hostname(host) or not _hostname(database):
        raise ImproperlyConfigured("Expected HTTPS app origin and database DNS hostname")
    if "YAWN_SITE_PROFILE" in env or "YAWN_SITE_ORIGIN" in env:
        site = env.get("YAWN_SITE_ORIGIN", "")
        public = site.removeprefix("https://")
        if (env.get("YAWN_SITE_PROFILE") != "release" or not site.startswith("https://")
                or not _hostname(public) or public in (host, database)):
            raise ImproperlyConfigured("Expected a separate public release origin")
    if (database == host or not all(re.fullmatch(r"[a-z][a-z0-9_]{0,62}", item) for item in (name, role))
            or role in ("workspace", "postgres", "evaluator", "reader_writer", "migrate", "migration")
            or role.endswith(("_migrate", "_migration"))):
        raise ImproperlyConfigured("Expected database and dedicated runtime role")
    ca = Path(env.get("YAWN_DB_CA_FILE", ""))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    trust = read_mount(ca, private=False)
    if "PRIVATE KEY" in trust:
        raise ImproperlyConfigured("Unexpected key in database CA bundle")
    context.load_verify_locations(cadata=trust)
    if not context.get_ca_certs():
        raise ImproperlyConfigured("Missing database CA")
    password = mounted_secret(env, "YAWN_DB_PASSWORD_FILE")
    key = mounted_secret(env, "YAWN_SECRET_KEY_FILE", 50)
    if password == key:
        raise ImproperlyConfigured("Use independent secrets")
    return application_settings() | hosted_options(dict(
        SPEND_HOST=host, SPEND_SECRET=key, PGHOST=database, PGDATABASE=name,
        PGUSER=role, PGPASSWORD=password, PGSSLROOTCERT=str(ca),
    ))


def preflight():
    return deployment_checks(profile(os.environ))


def deployment_checks(options):
    import django
    from django.conf import settings
    from django.core import checks

    settings.configure(**options)
    django.setup()
    # Same deployment registry as "check --deploy". A domain owner must decide
    # whether every subdomain is HTTPS-only and whether to request preloading.
    issues = checks.run_checks(include_deployment_checks=True)
    if any(issue.id not in ("security.W005", "security.W021") for issue in issues):
        raise ImproperlyConfigured("Django deployment checks failed")
    return sorted(issue.id for issue in issues)
