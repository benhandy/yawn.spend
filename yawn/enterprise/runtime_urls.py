from django.conf import settings
from django.contrib.auth.views import LoginView
from django.urls import path

from . import health, urls

identity = []
if getattr(settings, "MANAGED_IDENTITY", False):
    from . import managed
    identity = managed.urlpatterns
    if getattr(settings, "STAGE_REHEARSAL", False) and getattr(settings, "OIDC_ACR", None):
        from . import directory
        identity = identity + directory.urlpatterns

urlpatterns = [
    *identity,
    path("health/live/", health.live),
    path("health/ready/", health.ready),
    path("login/", LoginView.as_view(template_name="login.html", redirect_authenticated_user=True,
                                     extra_context={"policy": getattr(settings, "ENROLLMENT", "open")})),
    *urls.urlpatterns,
]
