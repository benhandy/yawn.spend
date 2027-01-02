"""This URL table is never included in the private or shared runtime."""
from django.conf import settings
from django.urls import include, path

from pilot.urls import asset
from . import demo

demo.require_demo()
urlpatterns = [
    path("demo/", demo.choose, name="demo"),
    path("login/demo/", demo.enter),
    path("demo/cost/<str:name>.csv", demo.cost_example),
    path("demo/invoice/<str:name>", demo.invoice_example),
    path("demo/held.csv", demo.practice, {"held": True}),
    path("demo/corrected.csv", demo.practice, {"held": False}),
    *[path(f"demo/{stage}.csv", demo.daily, {"stage": stage}) for stage in ("close", "delayed", "current")],
    path("demo.css", asset, {"file": settings.ROOT / "enterprise/demo.css"}),
    path("", include("enterprise.urls")),
]
