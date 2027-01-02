"""Independent controls for the fictional allowance and the authenticated planner."""
from datetime import date
from decimal import Decimal
from unittest import TestCase

from django.contrib.auth.models import User
from django.db import transaction

from pilot import store
from . import recovery, retention
from .agent_math import ASTER, aster_rows, calculate
from .models import AgentPlan, Membership
from .test_ops import Rehearsal


class Arithmetic(TestCase):
    def test_contract_and_log(self):
        rows = aster_rows()
        self.assertEqual([r[0] for r in rows], [date(2026, 4, i) for i in range(1, 19)])
        self.assertEqual(sum(r[1] for r in rows), 10800)
        self.assertEqual(sum(r[2] for r in rows), 648000)
        report = calculate(ASTER, 50)
        self.assertEqual(report["tasks_left"], "9,200")
        self.assertEqual(report["daily_limit"], "766")
        self.assertEqual(report["utilization"], "54")
        self.assertEqual(report["remaining"], "552,000")
        self.assertEqual(report["baseline"]["total"], "1,080,000")
        self.assertEqual(report["scenario"]["total"], "1,296,000")
        self.assertEqual(report["scenario"]["cost"], "2,400.00")
        self.assertEqual(report["scenario"]["first_over"], "29 Apr 2026")

    def test_every_slider_stop_against_daily_accumulation(self):
        for change in range(-100, 101, 5):
            # Independent daily ledger. Every 5 percentage points adds 30 tasks.
            balance = 552000
            breach = None
            for day in range(19, 31):
                balance -= 60 * (600 + 6 * change)
                if balance < 0 and breach is None:
                    breach = f"{day} Apr 2026"
            estimate = calculate(ASTER, change)["scenario"]
            self.assertEqual(estimate["fits"], balance >= 0)
            self.assertEqual(estimate["daily_exact"], f"{(600 + 6 * change) * 60:,}")
            self.assertEqual(estimate["future_exact"], f"{552000 - balance:,}")
            self.assertEqual(estimate["first_over"], breach or "Within allowance")
            self.assertEqual(estimate["total"], f"{1200000 - balance:,}")
            self.assertEqual(estimate["cost"], f"{max(0, -balance) * Decimal('0.025'):,.2f}")

    def test_exhaustion_equality_and_unknown_rate(self):
        exact = calculate(ASTER | dict(allowance="1080000"), 0)
        self.assertEqual(exact["scenario"]["first_over"], "Within allowance")
        self.assertTrue(exact["scenario"]["fits"])
        one_day = calculate(ASTER | dict(allowance="684000", price=""), 0)
        self.assertEqual(one_day["scenario"]["first_over"], "20 Apr 2026")
        self.assertIsNone(one_day["scenario"]["cost"])
        depleted = calculate(ASTER | dict(allowance="648000"), 0)
        self.assertEqual(depleted["scenario"]["first_over"], "19 Apr 2026")
        self.assertEqual(depleted["tasks_left"], "0")
        over = calculate(ASTER | dict(allowance="600000"), -100)
        self.assertEqual(over["scenario"]["first_over"], "Already over")
        self.assertEqual(over["scenario"]["cost"], "1,200.00")
        self.assertFalse(over["scenario"]["fits"])
        self.assertIn("48,000 credits over", over["scenario"]["balance_math"])
        self.assertEqual(over["remaining"], "0")

    def test_fractional_cost_and_nonterminating_rate(self):
        small = ASTER | dict(allowance="1.1", used="1", completed="17", price="0.000000001")
        view = calculate(small, 0)
        self.assertEqual(view["tasks_left"], "1")
        self.assertEqual(view["scenario"]["exact_total"], "5/3")
        self.assertEqual(view["scenario"]["exact_cost"], "17/30000000000")
        self.assertEqual(view["unit_exact"], "1/17")
        self.assertEqual(view["scenario"]["future_exact"], "2/3")
        self.assertEqual(view["scenario"]["charge_exact"], "17/30000000000")
        self.assertEqual(view["scenario"]["cost"], "<0.01")
        self.assertEqual(calculate(small | dict(price="0"), 0)["scenario"]["cost"], "0.00")


class Planner(Rehearsal):
    url = "/capacity/"

    def setUp(self):
        super().setUp()
        self.owner_seat = self.owner("Spruce")
        self.session = self.signed_in(self.owner_seat)
        self.sample = self.url + "?example=aster"
        self.save = dict(token=self.session.get(self.sample).context["token"], action="save", growth="50")
        self.manual = dict(ASTER, token=self.session.get(self.url).context["token"],
                           action="preview", matched="on", pool="Oak triage", source="Log Q", price="")

    def test_highest_fitting_control_and_calculation_trail(self):
        preview = self.session.get(self.sample)
        self.assertContains(preview, 'data-growth="25"')
        self.assertEqual(preview.context["fit"]["tasks_day"], "750")
        self.assertEqual(preview.context["fit"]["balance"], "12,000")
        self.assertEqual(preview.context["projections"]["30"]["first_over"], "30 Apr 2026")
        self.session.post(self.url, self.save)
        plan = self.session.get(self.url)
        self.assertContains(plan, "Saved at +50%")
        self.assertContains(plan, "648,000 needed − 552,000 remaining = 96,000 credits over.")
        self.assertContains(plan, "After 10 full forecast days the balance is 12,000 credits.")
        self.assertContains(plan, "96,000</span> excess credits × USD 0.025")
        token = plan.context["token"]
        for allowance, highest in [("600000", None), ("648000", "-100"), ("1080000", "0"),
                                   ("1188000", "25"), ("1187999.999999", "20"), ("1512000", "100")]:
            page = self.session.post(self.url, self.manual | dict(token=token, allowance=allowance))
            self.assertEqual(page.context["highest"], highest)
            self.assertContains(page, "Overage cost unknown")

    def test_higher_usage_is_separate_from_the_shared_scenario(self):
        response = self.session.post(self.url, self.save, follow=True)
        self.assertContains(response, "Fictional replay")
        self.assertContains(response, "7,360")
        self.assertContains(response, 'data-value="stress_cost">6,450.00')
        self.assertContains(response, 'data-value="cost">2,400.00')
        self.assertEqual(response.context["stress_fit"]["growth"], "0%")
        self.assertEqual(response.context["saved"].growth, 50)
        manual = self.manual | {"token": response.context["token"]}
        preview = self.session.post(self.url, manual)
        self.assertNotContains(preview, 'data-value="stress_cost"')
        self.assertContains(preview, "Separate from saved bills")
        self.assertEqual(preview.context["saved"].growth, 50)

    def test_review_preview_save_reopen(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertNotContains(self.session.get(self.url), "9,200")
        preview = self.session.post(self.url, self.manual)
        self.assertContains(preview, "Overage cost unknown")
        self.assertNotContains(self.session.get(self.url), "Oak triage")
        candidate = self.save | dict(token=preview.context["token"], pool="Stale", price="9")
        self.assertEqual(self.session.post(self.url, candidate | dict(action="compare")).status_code, 200)
        self.assertEqual(self.session.post(self.url, candidate).status_code, 302)
        self.assertEqual(self.session.post(self.url, self.save).status_code, 409)
        self.session.logout()
        page = self.signed_in(self.owner_seat).get(self.url)
        self.assertContains(page, "Oak triage")
        self.assertContains(page, "96,000")
        self.assertContains(page, "Overage cost unknown")
        self.assertNotContains(page, "Stale")
        self.assertIn("no-store", page["Cache-Control"])
        self.assertFalse(store.history(self.owner_seat))

    def test_invalid_or_missing_evidence_preserves_plan(self):
        self.session.post(self.url, self.save)
        token = self.session.get(self.url).context["token"]
        for changes in [
            dict(matched=""), dict(completed="0"), dict(through="2026-04-30"), dict(allowance="0"),
            dict(start="2026-04-20"), dict(start="2022-04-01"), dict(price="-1"), dict(price="1e7"),
            dict(used="NaN"), dict(used="0"), dict(completed="1.25"), dict(used=["1", "2"]),
            dict(source=""), dict(pool=""), dict(used="0.0000001"),
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(self.session.post(self.url, self.manual | changes | dict(token=token)).status_code, 422)
        for growth in ("3", "105", "-105", "2000", ["10", "20"]):
            self.assertEqual(self.session.post(self.url, self.save | dict(token=token, growth=growth)).status_code, 409)
        self.assertContains(self.session.get(self.url), "2,400.00")

    def test_tenant_ownership_reviewer_and_revocation(self):
        self.session.post(self.url, self.save)
        reader = Membership.objects.create(workspace=self.owner_seat.workspace, role="reviewer",
                                           user=User.objects.create_user("Reader"))
        viewer = self.signed_in(reader)
        self.assertContains(viewer.get(self.url), "Saved at +50%")
        self.assertContains(viewer.get(self.url), "Reload saved plan")
        self.assertContains(viewer.get(self.url), "2,400.00")
        self.assertNotContains(viewer.get(self.url), "Replace saved plan")
        self.assertEqual(viewer.post(self.url, self.save).status_code, 403)
        other = self.owner("Other")
        separate = self.signed_in(other)
        self.assertNotContains(separate.get(self.url), "2,400.00")
        self.assertEqual(separate.post(self.url, self.save).status_code, 409)
        self.assertFalse(AgentPlan.objects.exists())
        with transaction.atomic():
            store._workspace(other)
            self.assertFalse(AgentPlan.objects.exists())
            store._workspace(reader)
            self.assertEqual(AgentPlan.objects.count(), 1)
            self.assertEqual(AgentPlan.objects.all().update(growth=0), 0)
            self.assertEqual(AgentPlan.objects.all().delete()[0], 0)
        reader.delete()
        self.assertEqual(viewer.get(self.url).status_code, 403)

    def test_deletion_and_recovery_fence(self):
        retention.initialize()
        before = recovery.inventory()
        self.session.post(self.url, self.save)
        self.assertNotEqual(recovery.inventory(), before)
        stale = self.session.get(self.url).context["token"]
        token = self.session.get("/delete/").context["token"]
        result = self.session.post("/delete/", {"token": token, "confirm": "yes"})
        self.assertEqual(result.status_code, 302)
        self.assertEqual(recovery.inventory(), before)
        self.assertEqual(self.session.post(self.url, self.save | dict(token=stale)).status_code, 409)
        self.assertNotContains(self.session.get(self.url), "9,200")
