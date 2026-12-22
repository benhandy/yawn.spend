"""Local commands and loopback service. Startup invalidates prior sessions."""
import os
import sys
from django.core.management import execute_from_command_line
from django.core.wsgi import get_wsgi_application
from pilot.__main__ import LocalServer, QuietHandler


def main():
    os.umask(0o077)
    os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
    if sys.argv[1:] in (["worker"], ["replay_deletions"]):
        import django
        django.setup()
        from . import retention
        retention.check(replay=sys.argv[1] == "replay_deletions")
        if sys.argv[1] == "replay_deletions":
            return
        from .jobs import run
        run()
        return
    if len(sys.argv) > 1:
        execute_from_command_line(sys.argv)
        return
    with LocalServer(("127.0.0.1", 8771), QuietHandler) as server:
        server.set_app(get_wsgi_application())
        from .fixtures import provision
        from . import retention
        retention.check()
        provision()
        print("Fictional businesses · http://127.0.0.1:8771/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
