"""Single-process local backpressure. No identity values are collected."""
from collections import deque
from threading import Lock
from time import monotonic

from django.http import HttpResponse


def local_identity(get_response):
    recent = deque()
    lock = Lock()

    def respond(request):
        if request.method == "POST" and request.path_info.startswith(
                ("/login/", "/reset/", "/signup/", "/verify/", "/password/", "/closure/",
                 "/account/", "/workspace/close/")):
            with lock:
                now = monotonic()
                while recent and now - recent[0] >= 60:
                    recent.popleft()
                if len(recent) >= 40:
                    return HttpResponse("Local account requests paused. Try again in one minute.",
                                        content_type="text/plain", status=429, headers={"Retry-After": "60"})
                recent.append(now)
        return get_response(request)
    return respond
