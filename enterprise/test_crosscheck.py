from django.conf import settings
from django.contrib.auth.models import User

from pilot import finance, store
from .models import Membership
from .test_ops import Rehearsal


class Check(Rehearsal):
    def setUp(self):
        super().setUp()
        self.owner_seat = self.owner("Elm")
        reviewer = Membership.objects.create(workspace=self.owner_seat.workspace,
                                            user=User.objects.create_user("reader"), role="reviewer")
        self.client = self.signed_in(reviewer)
        self.data = [finance.parse((settings.ROOT / f"evaluation/cycles/elm-{n}.csv").read_bytes(), "csv")
                     for n in (1, 2)]
        first, second = [store.save(self.owner_seat, i, period) for i, period in enumerate(self.data)]
        self.url = f"/check/{first.pk}/{second.pk}/"
        self.answer = dict(provider="Cinder", amount="+70.50", earlier="13", later="13")

    def test_exact_and_scoped(self):
        for field, value in (("earlier", "12"), ("later", "1"), ("provider", "Other"),
                             ("amount", "-70.50"), ("amount", "70.500000000001"), ("amount", "NaN")):
            self.assertEqual(self.client.post(self.url, self.answer | {field: value}).status_code, 422)
        self.assertContains(self.client.post(self.url, self.answer), "Figures match.")
        other = self.signed_in(self.owner("Elsewhere"))
        self.assertEqual(other.post(self.url, self.answer).status_code, 409)
        self.assertEqual(self.client.get("/delete/").status_code, 403)
        store.save(self.owner_seat, 2, self.data[1] | {"checked": False, "control": None})
        self.assertEqual(self.client.post(self.url, self.answer).status_code, 409)
