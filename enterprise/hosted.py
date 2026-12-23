"""Offline readiness review only. This is deliberately not a settings module."""
import os
from pathlib import Path
import re
import ssl

from django.core.exceptions import ImproperlyConfigured

from .boundaries import hosted_options
from .profile import application_settings


def _file(env, name, *, private=True):
    path = Path(env.get(name, ""))
    if not path.is_absolute() or not path.is_file():
        raise ImproperlyConfigured(name)
    if private and (path.stat().st_mode & 0o077 or path.stat().st_size > 4096):
        raise ImproperlyConfigured(name)
    return path


def _secret(env, name):
    value = _file(env, name).read_text(encoding="utf-8").removesuffix("\n")
    if not value or not value.isprintable() or value != value.strip():
        raise ImproperlyConfigured(name)
    return value


def _hostname(name):
    labels = name.split(".")
    return (len(name) <= 253 and len(labels) >= 2 and labels[-1].isalpha()
            and labels[-1] != "localhost"
            and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                    for label in labels))


def profile(env):
    origin = env.get("YAWN_APP_ORIGIN", "")
    host = origin.removeprefix("https://")
    database = env.get("YAWN_DB_HOST", "")
    name = env.get("YAWN_DB_NAME", "")
    role = env.get("YAWN_DB_USER", "")
    if not origin.startswith("https://") or not _hostname(host) or not _hostname(database):
        raise ImproperlyConfigured("Expected HTTPS app origin and database DNS hostname")
    if (not all(re.fullmatch(r"[a-z][a-z0-9_]{0,62}", item) for item in (name, role))
            or role in ("workspace", "postgres", "evaluator", "reader_writer")):
        raise ImproperlyConfigured("Expected database and dedicated runtime role")
    ca = _file(env, "YAWN_DB_CA_FILE", private=False)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cafile=str(ca))
    if not context.get_ca_certs():
        raise ImproperlyConfigured("Missing database CA")
    password = _secret(env, "YAWN_DB_PASSWORD_FILE")
    key = _secret(env, "YAWN_SECRET_KEY_FILE")
    if password == key:
        raise ImproperlyConfigured("Use independent secrets")
    return application_settings() | hosted_options(dict(
        SPEND_HOST=host, SPEND_SECRET=key, PGHOST=database, PGDATABASE=name,
        PGUSER=role, PGPASSWORD=password, PGSSLROOTCERT=str(ca),
    ))


def preflight():
    import django
    from django.conf import settings
    from django.core import checks

    settings.configure(**profile(os.environ))
    django.setup()
    # Same deployment registry as "check --deploy". A domain owner must decide
    # whether every subdomain is HTTPS-only and whether to request preloading.
    issues = checks.run_checks(include_deployment_checks=True)
    if any(issue.id not in ("security.W005", "security.W021") for issue in issues):
        raise ImproperlyConfigured("Django deployment checks failed")
    return sorted(issue.id for issue in issues)
