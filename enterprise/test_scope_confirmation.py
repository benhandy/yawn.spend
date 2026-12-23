from django.conf import settings

from pilot import store
from . import jobs
from .test_ops import Rehearsal


class ScopeConfirmation(Rehearsal):
    def test_conflicting_confirmation_cannot_authorize_a_save(self):
        owner = self.owner("Scope")
        client = self.signed_in(owner)
        bill = (settings.ROOT / "examples/pilot/aster.csv").read_bytes()
        response = self.submit(client, client.get("/").context["token"], bill)
        jobs.work_once()
        token = client.get(response.url).context["token"]
        for values in [["no", "yes"], ["yes", "no"], ["yes", "yes"]]:
            reply = client.post("/save/", {"token": token, "scope": values})
            self.assertEqual(reply.status_code, 422)
            self.assertFalse(store.history(owner))
        self.assertEqual(client.post("/save/", {"token": token, "scope": "yes"}).status_code, 302)
        self.assertEqual(len(store.history(owner)), 1)
