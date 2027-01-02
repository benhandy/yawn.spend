"""Run the loopback WSGI rehearsal, its worker or an offline configuration check."""
import argparse
from io import StringIO
import json
import logging
import os
import sys


def event(name, **fields):
    print(json.dumps({"event": name, **fields}), flush=True)


class _ServerLog(logging.Handler):
    def emit(self, record):
        # Raw Waitress errors can contain request paths and exception text.
        event("wsgi_notice", level=record.levelname)


def local(action):
    import django
    from django.conf import settings
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from django.db import connection
    from waitress import serve

    port = int(os.getenv("YAWN_WEB_PORT", "8771"))
    if not 1024 <= port <= 65535:
        raise ValueError("Invalid loopback port")
    os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
    settings.ROOT_URLCONF = "enterprise.runtime_urls"
    settings.WORKER_LEASE = settings.STATE / f"worker-{port}.lock"
    mode = os.getenv("YAWN_RUNTIME", "single")
    if mode == "shared-test":
        from . import shared
        shared.configure(settings)
    elif mode == "stage-test":
        from . import stage_settings
        stage_settings.configure(settings)
    elif mode != "single":
        raise ValueError("Unknown runtime")
    django.setup()
    from . import health, jobs, readiness, retention

    if action == "overview":
        from . import overview
        snapshot = overview.collect(port)
        event("operator_overview", **snapshot, hosting_enabled=False)
        return {"clear": 0, "stop": 1, "review": 2}[snapshot["verdict"]]
    if action in ("diagnose", "operations"):
        checks = readiness.diagnose()
        if action == "operations":
            from . import diagnostics
            event("local_operations", checks=checks, operations=diagnostics.report(checks), hosting_enabled=False)
        else:
            event("local_diagnostics", checks=checks, hosting_enabled=False)
        return 0 if all(checks.values()) else 1
    if not all(readiness.isolation().values()):
        raise RuntimeError("Unexpected database privileges or policy inventory")

    call_command("check", fail_level="WARNING", stdout=StringIO(), stderr=StringIO())
    if not readiness.schema_current():
        raise RuntimeError("Match the application release to the database migrations")
    retention.check()
    connection.close()
    if action == "worker":
        with health.worker_lease() as heartbeat:
            event("worker_started")
            jobs.run(on_poll=heartbeat)
    elif action == "web":
        logger = logging.getLogger("waitress")
        logger.handlers = [_ServerLog()]
        logger.setLevel(logging.WARNING)
        logger.propagate = False
        event("web_starting", port=port)
        serve(get_wsgi_application(), host="127.0.0.1", port=port, threads=4,
              connection_limit=32, channel_timeout=30, max_request_header_size=16384,
              max_request_body_size=settings.DATA_UPLOAD_MAX_MEMORY_SIZE + 1,
              inbuf_overflow=settings.DATA_UPLOAD_MAX_MEMORY_SIZE + 1,
              clear_untrusted_proxy_headers=True, expose_tracebacks=False, ident="")
    else:
        event("local_checks_passed")


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("web", "worker", "check", "diagnose", "operations", "overview", "preflight"))
    action = cli.parse_args().action
    env = os.getenv("YAWN_ENV", "local")
    try:
        if action == "preflight" and env == "hosted-check":
            from .hosted import preflight
            event("offline_checks_passed", warnings=preflight(), hosting_enabled=False)
        elif action != "preflight" and env == "local":
            return local(action) or 0
        else:
            raise ValueError("Unsupported environment")
    except Exception as exc:
        event("runtime_refused", action=action, reason=type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
