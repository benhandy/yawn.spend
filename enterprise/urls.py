from pilot.urls import urlpatterns as billing
from .accounts import urlpatterns as identity

urlpatterns = identity + billing
