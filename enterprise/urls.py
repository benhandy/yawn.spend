from django.conf import settings
from django.urls import include, path
from pilot.urls import shared, asset
from .accounts import urlpatterns as identity
from . import year, briefs, close_desk, monthly_records, full_review, agent, close_review, invoice_review, provider_review, monitor, native_review
from . import programme, followup, duration, governance, access_review, crosscheck, intake, reviews

urlpatterns = identity + governance.urlpatterns + shared + [
    path("", reviews.workspace),
    path("practice/", reviews.practice),
    path("practice/original/", reviews.practice, {"original": True}),
    path("sample/<str:name>", reviews.sample),
    path("pilot/", programme.programme),
    path("pilot/refresh/", programme.refresh),
    path("access/", access_review.review),
    path("access/export/", access_review.export),
    path("investigate/<int:earlier>/<int:later>/", followup.investigate),
    path("check/<int:earlier>/<int:later>/", crosscheck.check),
    path("period/<int:pk>/", reviews.workspace),
    path("period/<int:pk>/brief/", reviews.brief),
    path("brief/", reviews.brief),
    path("report/", reviews.brief, {"printable": True}),
    path("preview/", intake.preview),
    path("imports/<uuid:pk>/", intake.status),
    path("imports/<uuid:pk>/duration/", duration.worksheet),
    path("imports/<uuid:pk>/cancel/", intake.cancel),
    path("save/", intake.save),
    path("delete/", reviews.delete),
    path("third.csv", reviews.third),
    path("history.css", asset, {"file": settings.ROOT / "enterprise/history.css"}),
    path("budget/", monitor.budget),
    path("budget/native/", native_review.review),
    path("budget/invoice/", invoice_review.review),
    path("budget/providers/", provider_review.review),
    path("desk/", briefs.desk),
    path("desk/year/<int:pk>/", year.year),
    path("year.css", asset, {"file": settings.ROOT / "enterprise/year.css"}),
    path("desk/<int:pk>/", close_desk.period),
    path("desk/records/", monthly_records.records),
    path("administration/", include("enterprise.administration")),
    path("issued.css", asset, {"file": settings.ROOT / "enterprise/issued.css"}),
    path("budget/full/issues/<int:pk>/", briefs.archive),
    path("cases/", include("enterprise.cases")),
    path("budget/full/", full_review.review),
    path("budget/close/", close_review.review),
    path("budget.css", asset, {"file": settings.ROOT / "enterprise/budget.css"}),
    path("capacity/", agent.planner),
    path("agent.css", asset, {"file": settings.ROOT / "enterprise/agent.css"}),
]
