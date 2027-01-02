"""Private cluster and Django process owned by demo.py. Never imported by hosted settings."""
from contextlib import contextmanager
import http.client
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time

import django
from django.conf import settings
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from django.db import connections
import psycopg

from demo import APP, ROOT, STATE, say, show
from pilot.__main__ import LocalServer, QuietHandler
from .profile import application_settings


def configure(socket, role):
    if "DJANGO_SETTINGS_MODULE" in os.environ or os.getenv("YAWN_ENV", "local") != "local" or "YAWN_RUNTIME" in os.environ:
        raise RuntimeError("Local demo only")
    values = application_settings()
    values.update(
        STATE=STATE, DEMO_MODE=True, ROOT_URLCONF="enterprise.demo_urls",
        DATABASES={"default": dict(ENGINE="django.db.backends.postgresql", HOST=socket,
                                   NAME="spend", PORT=5432, USER=role)},
        OPS_PATH=STATE / "operations.sqlite3", SESSION_COOKIE_NAME="yawn_demo_" + Path(socket).name,
        LOGIN_URL="/demo/", LOGOUT_REDIRECT_URL="/demo/",
        EMAIL_BACKEND="django.core.mail.backends.filebased.EmailBackend", EMAIL_FILE_PATH=STATE / "mail",
    )
    settings.configure(**values)
    django.setup()


def migrate(socket):
    configure(socket, "workspace")
    call_command("migrate", interactive=False, verbosity=0)


def provision(socket):
    # Only the setup phase uses the cluster owner. The app and import worker
    # share exactly the same grants as the existing enterprise preview.
    options = dict(user="postgres", host=socket, autocommit=True, port=5432)
    with psycopg.connect(dbname="postgres", **options) as db:
        for role in ("workspace", "reader_writer"):
            if not db.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)).fetchone():
                db.execute(psycopg.sql.SQL("CREATE ROLE {} LOGIN").format(psycopg.sql.Identifier(role)))
        if not db.execute("SELECT 1 FROM pg_database WHERE datname='spend'").fetchone():
            db.execute("CREATE DATABASE spend OWNER workspace")
    with psycopg.connect(dbname="spend", **options) as db:
        db.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        db.execute("GRANT USAGE, CREATE ON SCHEMA public TO workspace")
        code = ("import sys;sys.path[:0]=sys.argv[1:3];"
                "from enterprise.demo_runtime import migrate;migrate(sys.argv[3])")
        subprocess.run([sys.executable, "-I", "-c", code, APP, ROOT, socket], check=True)
        db.execute(Path(__file__).with_name("grants.sql").read_text())
    configure(socket, "reader_writer")
    from . import demo, retention
    ready = STATE / "initialized"
    if not ready.exists() and not (STATE / "deletions.sqlite3").exists():
        retention.initialize()
    retention.check()
    demo.prepare()
    ready.touch()


@contextmanager
def cluster(tools, lock):
    data = STATE / "db"
    with (STATE / "startup.log").open("w") as log, tempfile.TemporaryDirectory(dir="/tmp", prefix="yawn") as socket:
        if not data.exists():
            if (STATE / "initialized").exists():
                sys.exit("Demo cluster missing. Existing records left untouched. See docs/demo.md.")
            with tempfile.TemporaryDirectory(dir=STATE) as tmp:
                fresh = Path(tmp) / "new"
                subprocess.run([tools / "initdb", "-D", fresh, "-U", "postgres", "--locale=C",
                                "-E", "UTF8", "-A", "trust"], stdout=log, stderr=log, check=True)
                fresh.rename(data)
        if (data / "PG_VERSION").read_text().strip() != "18":
            sys.exit("Incompatible demo database. Existing records left untouched.")
        guard = Path(__file__).with_name("demo_guard.py")
        process = subprocess.Popen([sys.executable, "-I", guard, str(lock), tools, data, socket],
                                   stdin=subprocess.PIPE, stdout=log, stderr=log,
                                   start_new_session=True, pass_fds=(lock,))
        try:
            for _ in range(300):
                if process.poll() is not None:
                    raise RuntimeError("Database stopped")
                try:
                    psycopg.connect(host=socket, port=5432, user="postgres", dbname="postgres",
                                    connect_timeout=2).close()
                    break
                except psycopg.OperationalError:
                    time.sleep(.1)
            else:
                raise RuntimeError("Database timed out")
            yield process, socket
        finally:
            if settings.configured:
                connections.close_all()
            process.stdin.close()
            process.wait(timeout=30)


class DemoServer(LocalServer):
    def handle_error(self, request, client_address):
        # A browser may abandon a speculative connection during navigation.
        if not isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError)):
            super().handle_error(request, client_address)


def serve(database, browser, started):
    from . import jobs

    first_poll = threading.Event()
    last = time.monotonic()

    def beat():
        nonlocal last
        last = time.monotonic()
        first_poll.set()

    worker = threading.Thread(target=jobs.run, kwargs={"on_poll": beat}, daemon=True)
    worker.start()
    if not first_poll.wait(30):
        raise RuntimeError("No worker")
    with DemoServer(("127.0.0.1", 0), QuietHandler) as server:
        server.set_app(get_wsgi_application())
        web = threading.Thread(target=server.serve_forever, daemon=True)
        web.start()
        try:
            port = server.server_port
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            try:
                connection.request("GET", "/demo/")
                response = connection.getresponse()
                if response.status != 200 or b"aster-owner" not in response.read():
                    raise RuntimeError("Demo page unavailable")
            finally:
                connection.close()
            show(f"http://127.0.0.1:{port}/demo/", browser, started)
            while database.poll() is None and web.is_alive() and worker.is_alive() and time.monotonic()-last < 30:
                time.sleep(.5)
            raise RuntimeError("A demo process stopped")
        finally:
            server.shutdown()


def run():
    _, lock, bundle, started, browser = sys.argv
    os.set_inheritable(int(lock), False)

    def stop(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    try:
        say("Opening the private database and checking the fictional bills…")
        with cluster(Path(bundle) / "bin", int(lock)) as (database, socket):
            provision(socket)
            serve(database, bool(int(browser)), float(started))
    except KeyboardInterrupt:
        say("Demo stopped. Your local review is saved.")
    except Exception as exc:
        # No Django tracebacks or imported values on the console.
        sys.exit(f"Demo unavailable ({type(exc).__name__}). See private/team-demo/startup.log and docs/demo.md.")
