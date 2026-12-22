from django.contrib.auth.models import User
from pilot import store
from .models import Membership
from .test_followup import sample
from .test_ops import Rehearsal


class Programme(Rehearsal):
    def setUp(self):
        super().setUp()
        self.member = self.owner("Summit")
        self.client = self.signed_in(self.member)

    def page(self):
        return self.client.get("/pilot/").context

    def act(self, action, **fields):
        return self.client.post("/pilot/", dict(action=action, token=self.page()["token"]) | fields)

    def test_no_external_entitlement_or_stale_round(self):
        other = self.signed_in(self.owner("Elsewhere"))
        reviewer = self.signed_in(Membership.objects.create(user=User.objects.create_user("R"),
                                  workspace=self.member.workspace, role="reviewer"))
        self.assertEqual(reviewer.get("/pilot/").status_code, 403)
        self.assertEqual(self.act("start", plan="manual").status_code, 302)
        self.assertFalse(self.page()["next_file"])
        refresh = {"token": self.page()["refresh"], "consent": "yes"}
        for client, expected in [(reviewer, 403), (other, 409), (self.client, 409)]:
            self.assertEqual(client.post("/pilot/refresh/", refresh).status_code, expected)
        token = self.page()["token"]
        self.assertEqual(self.act("cancel").status_code, 302)
        self.assertEqual(self.act("restart", plan="fixture", token=token).status_code, 409)
        self.assertEqual(self.act("restart", plan="fixture").status_code, 302)
        self.assertTrue(self.page()["next_file"])
        refresh["token"] = self.page()["refresh"]
        self.assertEqual(self.client.post("/pilot/refresh/", {"token": refresh["token"]}).status_code, 409)
        self.assertEqual(self.client.post("/pilot/refresh/", refresh).status_code, 302)
        self.act("cancel")
        self.assertEqual(self.client.post("/pilot/refresh/", refresh).status_code, 409)

    def test_draft_exact_and_current_only(self):
        self.act("start", plan="fixture")
        self.assertEqual(self.act("review", confirmed="yes").status_code, 422)
        for i, name in enumerate(("first", "second")):
            store.save(self.member, i, sample(name))
        self.assertEqual(self.act("review").status_code, 422)
        self.assertEqual(self.act("review", confirmed="yes").status_code, 302)
        for invalid in ("1e5", "-2", "0.0000000000001"):
            self.assertEqual(self.act("draft", price=invalid).status_code, 422)
        self.assertContains(self.act("draft", price="1.000000000001"), "USD 2.000000000002")
        self.assertNotIn("price", self.page()["state"])
        self.assertEqual(self.act("renew", plan="manual").status_code, 302)
        self.assertEqual(self.act("review", confirmed="yes").status_code, 422)
        self.assertEqual(len(store.history(self.member)), 2)
        store.erase(self.member, 2)
        self.assertEqual(self.page()["state"]["stage"], "new")

    def test_correction_retires_proposal(self):
        self.act("start", plan="fixture")
        for i, name in enumerate(("first", "second")):
            store.save(self.member, i, sample(name))
        self.act("review", confirmed="yes")
        store.save(self.member, 2, sample("second") | {"checked": False, "control": None})
        self.assertEqual(self.act("draft", price="25").status_code, 409)
        self.assertEqual(self.act("renew", plan="manual").status_code, 422)
        self.assertEqual(self.act("close").status_code, 302)
        self.assertEqual(len(store.history(self.member)), 2)

    def test_old_delete_cannot_clear_new_round(self):
        from . import retention
        retention.initialize()
        token = self.client.get("/delete/").context["token"]
        self.act("start", plan="manual")
        self.assertEqual(self.client.post("/delete/", {"token": token, "confirm": "yes"}).status_code, 409)
        self.assertEqual(self.page()["state"]["stage"], "running")
