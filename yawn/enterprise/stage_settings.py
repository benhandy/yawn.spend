"""Compose only the local rehearsal. No network or hosted configuration fallback."""
import os


def configure(settings):
    if os.getenv("YAWN_RUNTIME") != "stage-test" or os.getenv("YAWN_ENV", "local") != "local":
        raise RuntimeError("Stage rehearsal only")
    from . import managed, shared
    shared.configure(settings)
    managed.configure(settings)
    settings.STAGE_REHEARSAL = True


def setup():
    import django
    from django.conf import settings

    os.environ["DJANGO_SETTINGS_MODULE"] = "enterprise.settings"
    configure(settings)
    django.setup()
