"""Start a disposable, synthetic pilot on a trusted single-user machine."""

import argparse
import io
import json
import os
import secrets

from django.core.management import call_command
from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler
from django.core.wsgi import get_wsgi_application
from django.db import transaction


class LocalServer(ThreadedWSGIServer):
    def handle_error(self, request, client_address):
        # Exception text can contain input, including request paths.
        print("A local pilot request failed.")


class QuietHandler(WSGIRequestHandler):
    timeout = 30

    def log_message(self, *args):
        pass

    def get_stderr(self):
        # Prevent wsgiref from printing exception details.
        return io.StringIO()


@transaction.atomic
def provision(directory):
    from django.contrib.auth.models import User
    from django.contrib.sessions.models import Session

    from .models import Membership, Workspace

    # Sessions are signed by a fresh key on each startup.
    Session.objects.all().delete()
    credentials = directory / "credentials.json"
    if Workspace.objects.exists():
        if not credentials.is_file():
            raise SystemExit("Missing credentials. Choose a fresh YAWN_PILOT_DIR.")
        return

    passwords = {}
    for slug, name in (("aster", "Aster Studio"), ("birch", "Birch Works")):
        workspace = Workspace.objects.create(name=name)
        for role in ("owner", "reviewer"):
            username = f"{slug}-{role}"
            passwords[username] = secrets.token_urlsafe(18)
            user = User.objects.create_user(username=username, password=passwords[username])
            Membership.objects.create(workspace=workspace, user=user, role=role)
    # Never replace an existing file or follow a link if setup was interrupted.
    try:
        with credentials.open("x", encoding="utf-8") as output:
            json.dump(passwords, output, indent=2)
            output.write("\n")
    except FileExistsError:
        raise SystemExit("Existing credentials. Choose a fresh YAWN_PILOT_DIR.") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    options = parser.parse_args()

    os.umask(0o077)
    os.environ["DJANGO_SETTINGS_MODULE"] = "pilot.settings"
    from django.conf import settings

    directory = settings.STATE
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise SystemExit("Use a private directory with mode 0700 for YAWN_PILOT_DIR.")
    with LocalServer(("127.0.0.1", options.port), QuietHandler) as server:
        server.set_app(get_wsgi_application())
        call_command("migrate", verbosity=0, interactive=False)
        provision(directory)
        print("Fictional logins in credentials.json under YAWN_PILOT_DIR (default private/pilot).")
        print(f"Local pilot at http://127.0.0.1:{server.server_port}/  ·  Ctrl+C to stop", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
