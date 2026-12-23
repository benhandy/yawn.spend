from django.conf import settings
from django.contrib.auth.views import LoginView
from django.urls import path

from . import health, urls

urlpatterns = [
    path("health/live/", health.live),
    path("health/ready/", health.ready),
    path("login/", LoginView.as_view(template_name="login.html", redirect_authenticated_user=True,
                                     extra_context={"policy": getattr(settings, "ENROLLMENT", "open")})),
    *urls.urlpatterns,
]
