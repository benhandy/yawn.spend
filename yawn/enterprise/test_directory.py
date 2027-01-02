"""Explicit one-subject delegation and SCIM state transitions against isolated PostgreSQL."""
import json
import time
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import Client, override_settings

from . import directory, issuer, stage_factors, urls
from .models import Audit, ManagedIdentity, Membership
from .test_ops import Rehearsal

urlpatterns = directory.urlpatterns + urls.urlpatterns
BASE = "/scim/v2/Users"
ORIGIN = "http://localhost:8989"


@override_settings(ROOT_URLCONF=__name__, MANAGED_IDENTITY=True, STAGE_REHEARSAL=True,
                   OIDC_ACR=stage_factors.CLASS, OIDC_REQUIRE_MFA=True,
                   OIDC_CALLBACK="http://testserver/oidc/callback/", OIDC_ISSUER=ORIGIN)
class Directory(Rehearsal):
    def setUp(self):
        super().setUp()
        self.owner_seat = self.owner("Fictional")
        self.ws = self.owner_seat.workspace
        user = self.owner_seat.user
        user.username = user.email = issuer.DIRECTORY["person-001"]
        user.set_unusable_password()
        user.save()
        self.reviewer = User.objects.create_user(issuer.DIRECTORY["person-002"], issuer.DIRECTORY["person-002"])
        for account, sub in ((user, "person-001"), (self.reviewer, "person-002")):
            ManagedIdentity.objects.create(issuer=ORIGIN, user=account, subject=sub)
        self.c = self.signed_in(self.owner_seat)
        self.record = dict(schemas=[directory.USER], externalId="person-002",
                           userName=self.reviewer.username, active=True)
        self.token = self.delegate()
        self.api = Client()

    def delegate(self):
        session = self.c.session
        session["proof"] = dict(until=time.time()+80, intent="directory", workspace=self.ws.pk,
                                seat=self.owner_seat.pk)
        session.save()
        page = self.c.get("/directory/")
        response = self.c.post("/directory/", dict(token=page.context["token"], confirm="yes",
                                                    action="authorize", subject="person-002"))
        self.assertEqual(response.status_code, 200)
        return response.json()["credential"]

    def call(self, method="POST", suffix="", data=None, **extra):
        return self.api.generic(method, BASE+suffix, json.dumps(self.record if data is None else data),
                                content_type=directory.MIME, HTTP_AUTHORIZATION="Bearer "+self.token, **extra)

    def test_duplicate_late_reactivation_and_blocked_invite(self):
        created = self.call()
        self.assertEqual(created.status_code, 201)
        suffix = "/"+created.json()["id"]
        self.assertEqual(created.headers["ETag"], 'W/"1"')
        self.assertEqual(self.call().status_code, 409)
        self.assertEqual(self.call("GET", suffix).json(), created.json())
        self.assertEqual(self.call("GET", "/"+str(uuid4())).status_code, 404)
        seat = Membership.objects.get(user=self.reviewer)
        self.assertFalse(seat.can_export)
        self.assertEqual(self.signed_in(seat).get("/directory/").status_code, 403)
        client = self.signed_in(seat)
        self.assertEqual(client.get("/cases/").status_code, 200)
        def update(rev, active, field="active"):
            patch = dict(schemas=[directory.PATCH],
                         Operations=[dict(op="replace", path=field, value=active)])
            return self.call("PATCH", suffix, patch, HTTP_IF_MATCH=f'W/"{rev}"')
        for item in ("true", 0, [], None):
            self.assertEqual(update(1, item).status_code, 400)
        self.assertEqual(update(1, True, "role").status_code, 400)
        self.assertEqual(update(1, True)["ETag"], 'W/"1"')
        self.assertFalse(update(1, False).json()["active"])
        self.assertEqual(client.get("/cases/").status_code, 403)
        self.assertEqual(update(1, False).status_code, 412)
        self.assertEqual(update(1, True).status_code, 412)
        blocked = self.c.post("/team/", dict(action="invite", email=self.reviewer.username, workspace=self.ws.pk))
        self.assertContains(blocked, "managed by the directory")
        self.assertTrue(update(2, True).json()["active"])
        self.assertEqual(client.get("/cases/").status_code, 403)
        new = Membership.objects.get(user=self.reviewer)
        self.assertNotEqual(seat.pk, new.pk)
        self.assertFalse(new.can_export)
        self.assertEqual(Audit.objects.filter(action="directory.provisioned").count(), 2)
        self.c.post("/team/", dict(action="remove", membership=new.pk, workspace=self.ws.pk))
        denied = self.call("GET", suffix)
        self.assertEqual(denied.status_code, 409)
        self.assertEqual(denied["ETag"], 'W/"3"')
        self.assertEqual(update(3, True).status_code, 409)
        self.assertFalse(update(3, False).json()["active"])

    def test_only_authorized_context_and_subject(self):
        for fields in (dict(externalId="person-001"), dict(userName="other@orbit.test"), dict(roles=["owner"])):
            self.assertEqual(self.call(data=self.record | fields).status_code, 400)
        for extra in (dict(HTTP_ORIGIN=ORIGIN), dict(HTTP_COOKIE="a=b"), dict(HTTP_REFERER=ORIGIN)):
            self.assertEqual(self.call(**extra).status_code, 401)
        self.assertEqual(self.call(REMOTE_ADDR="::1").status_code, 400)
        with self.settings(OIDC_REQUIRE_MFA=False):
            self.assertEqual(self.call().status_code, 404)
        with patch("django.core.signing.time.time", return_value=time.time()+360):
            self.assertEqual(self.call().status_code, 401)
        with self.settings(OIDC_ISSUER="https://other.test"):
            self.assertEqual(self.call().status_code, 403)
        self.assertEqual(self.c.post("/directory/", dict(token=self.c.get("/directory/").context["token"],
            action="authorize", subject="person-002", confirm="yes")).status_code, 403)
        self.token = self.token[1:]
        self.assertEqual(self.call().status_code, 401)
        self.assertFalse(Membership.objects.filter(user=self.reviewer).exists())

    def test_replacement_session_rotation_stop_and_other_scope(self):
        backup = self.delegate()
        self.assertEqual(self.call().status_code, 403)
        self.token = backup
        self.owner_seat.user.set_unusable_password()
        self.owner_seat.user.save()
        self.assertEqual(self.call().status_code, 403)
        self.c = self.signed_in(self.owner_seat)
        self.token = self.delegate()
        page = self.c.get("/directory/")
        self.assertEqual(self.c.post("/directory/", dict(action="stop", token=page.context["token"])).status_code, 302)
        self.assertEqual(self.call().status_code, 403)
        self.token = self.delegate()
        self.owner("Elsewhere")
        Membership.objects.filter(pk=self.owner_seat.pk).update(role="reviewer")
        self.assertEqual(self.call().status_code, 403)
        self.assertFalse(Membership.objects.filter(user=self.reviewer).exists())
