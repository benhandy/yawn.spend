"""Reject large envelopes before parsing multipart forms."""

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.cache import add_never_cache_headers


def local(get_response):
    def respond(request):
        try:
            size = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            size = -1
        if request.META.get("REMOTE_ADDR") != "127.0.0.1" or size < 0:
            response = HttpResponse(status=400)
        elif size > getattr(request, "local_envelope_limit", settings.DATA_UPLOAD_MAX_MEMORY_SIZE):
            response = render(request, "too_large.html", status=413)
        else:
            response = get_response(request)
        add_never_cache_headers(response)
        nonce = getattr(response, "progress_nonce", None)
        script = f"'nonce-{nonce}'" if nonce else "'none'"
        response["Content-Security-Policy"] = (
            f"default-src 'self'; script-src {script}; object-src 'none'; "
            "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
        )
        return response

    return respond
