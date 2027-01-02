"""Backpressure without identity values."""
import os
from collections import deque
from threading import Lock
from time import monotonic

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse


def limit(name):
    value = os.environ.get("YAWN_FREE_" + name)
    if value is None:
        return None
    if not (value.isascii() and value.isdecimal() and 1 <= len(value) <= 6 and int(value)):
        raise ImproperlyConfigured(f"YAWN_FREE_{name} must be a positive integer up to 999999")
    return int(value)


def local_identity(get_response):
    recent = deque()
    lock = Lock()

    def respond(request):
        if request.method == "POST" and request.path_info.startswith(
                ("/login/", "/reset/", "/signup/", "/verify/", "/password/", "/closure/",
                 "/account/", "/workspace/close/")):
            if getattr(settings, "SHARED_REHEARSAL", False):
                from .shared import admit
                accepted = admit("identity", 1, 40)
            else:
                with lock:
                    now = monotonic()
                    while recent and now - recent[0] >= 60:
                        recent.popleft()
                    accepted = len(recent) < 40
                    if accepted:
                        recent.append(now)
            if not accepted:
                return HttpResponse("Local account requests paused. Try again in one minute.",
                                    content_type="text/plain", status=429, headers={"Retry-After": "60"})
        return get_response(request)
    return respond
