"""Deterministic interleavings at the commit boundary, using synthetic projections."""

from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser, User
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.test import TestCase

from . import store
from .models import Membership, Revision, Workspace


def period(day=1, amount="1.00"):
    when = f"2025-01-{day:02}"
    return dict(start=when, end=when, currency="USD", total=amount)


def seat(workspace, role):
    user = User.objects.create_user(username=f"{workspace.pk}-{role}")
    Membership.objects.create(user=user, workspace=workspace, role=role)
    return store.member(user)


class WorkspaceTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        a = Workspace.objects.create(name="One")
        b = Workspace.objects.create(name="Two")
        cls.owner = seat(a, "owner")
        cls.reader = seat(a, "reviewer")
        cls.other = seat(b, "owner")

    def test_no_ambient_access(self):
        for visitor in (AnonymousUser(), User.objects.create_user(username="outsider")):
            with self.assertRaises(PermissionDenied):
                store.member(visitor)
        row = store.save(self.owner, 0, period())
        self.assertEqual(store.get(self.reader, row.pk), row)
        self.assertEqual(store.history(self.reader), [row])
        self.assertEqual(store.history(self.other), [])
        for pk in (row.pk, 2**63, -1):
            with self.assertRaises(Http404):
                store.get(self.other, pk)
        with self.assertRaises(PermissionDenied):
            store.save(self.reader, 1, period())
        with self.assertRaises(PermissionDenied):
            store.erase(self.reader, 1)

    def test_membership_is_rechecked_after_preview(self):
        Membership.objects.filter(pk=self.owner.pk).update(role="reviewer")
        with self.assertRaises(PermissionDenied):
            store.save(self.owner, 0, period())
        Membership.objects.filter(pk=self.owner.pk).update(workspace=self.other.workspace)
        with self.assertRaises(PermissionDenied):
            store.history(self.owner)
        User.objects.filter(pk=self.other.user_id).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            store.erase(self.other, 0)

    def test_retry_and_replacement(self):
        first = store.save(self.owner, 0, period())
        self.assertEqual(store.save(self.owner, 0, period()), first)
        later = store.save(self.owner, 1, period(2))
        self.assertEqual(store.history(self.reader), [later, first])
        correction = store.save(self.owner, 2, period(amount="2.25"))
        self.assertEqual(correction.version, 2)
        self.assertEqual(store.history(self.reader), [correction, later])
        with self.assertRaises(Http404):
            store.get(self.reader, first.pk)
        # A competing replacement was prepared at the same generation.
        with self.assertRaises(store.Conflict):
            store.save(self.owner, 2, period(amount="7.00"))
        with self.assertRaises(store.Conflict):
            store.erase(self.owner, 2)
        self.assertEqual(store.history(self.reader), [correction, later])

    def test_interrupted_write_rolls_back_removal_and_generation(self):
        first = store.save(self.owner, 0, period())
        with patch.object(Revision.objects, "create", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                store.save(self.owner, 1, period(amount="2.25"))
        self.assertEqual(store.history(self.reader), [first])
        self.assertEqual(store.member(self.owner.user).workspace.generation, 1)

    def test_hold_third_period_or_incompatible_scope(self):
        row = store.save(self.owner, 0, period())
        for candidate in (dict(period(2), currency="CAD"), dict(period(1), end="2025-01-02")):
            with self.assertRaises(store.Conflict):
                store.save(self.owner, 1, candidate)
        second = store.save(self.owner, 1, period(2))
        with self.assertRaises(store.Conflict):
            store.save(self.owner, 2, period(3))
        self.assertEqual(store.history(self.reader), [second, row])

    def test_delete_invalidates_pending_work_even_before_first_save(self):
        independent = store.save(self.other, 0, period())
        store.erase(self.owner, 0)
        with self.assertRaises(store.Conflict):
            store.save(self.owner, 0, period())
        old = store.save(self.owner, 1, period())
        store.erase(self.owner, 2)
        with self.assertRaises(store.Conflict):
            store.save(self.owner, 2, period(amount="9.00"))
        self.assertEqual(store.history(self.reader), [])
        with self.assertRaises(Http404):
            store.get(self.owner, old.pk)
        self.assertEqual(store.history(self.other), [independent])


class LocalBoundaryTest(TestCase):
    def test_host_origin_and_browser_policy(self):
        from django.test import Client

        browser = Client(enforce_csrf_checks=True)
        self.assertEqual(browser.get("/login/", HTTP_HOST="example.org").status_code, 400)
        page = browser.get("/login/", HTTP_HOST="127.0.0.1:8766")
        self.assertEqual(page.status_code, 200)
        self.assertIn("script-src 'none'", page["Content-Security-Policy"])
        self.assertIn("no-store", page["Cache-Control"])
        cross_origin = browser.post(
            "/login/", {"csrfmiddlewaretoken": str(page.context["csrf_token"])},
            HTTP_HOST="127.0.0.1:8766", HTTP_ORIGIN="http://127.0.0.1:8765",
        )
        self.assertEqual(cross_origin.status_code, 403)
