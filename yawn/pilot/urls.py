"""No shared routing, operator files or API with the original dashboard."""

from django.conf import settings
from django.contrib.auth.views import LoginView, LogoutView
from django.http import FileResponse
from django.urls import path

from . import views


def asset(request, file):
    return FileResponse(file.open("rb"))


shared = [
    path("login/", LoginView.as_view(template_name="login.html", redirect_authenticated_user=True)),
    path("logout/", LogoutView.as_view()),
    path("example.csv", views.example, {"extension": "csv"}),
    path("example.xlsx", views.example, {"extension": "xlsx"}),
    path("mark.svg", asset, {"file": settings.ROOT / "web/mark.svg"}),
    path("inter.woff2", asset, {"file": settings.ROOT / "web/inter.woff2"}),
    path("pilot.css", asset, {"file": settings.ROOT / "pilot/pilot.css"}),
]

urlpatterns = shared + [
    path("", views.workspace),
    path("period/<int:pk>/", views.workspace),
    path("period/<int:pk>/brief/", views.brief),
    path("brief/", views.brief),
    path("preview/", views.preview),
    path("save/", views.save),
    path("delete/", views.delete),
]
