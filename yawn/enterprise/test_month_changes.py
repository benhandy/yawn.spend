"""Trace a same-total reallocation and its effect on the next issued month."""
from datetime import timedelta

from django.contrib.auth.models import User
from django.utils import timezone

from evaluation.files97.verify import pack
from .models import Membership
from .test_briefs import MATCH
from .test_full import AZ, MAY, save
from .test_ops import Rehearsal


def pair(costs, month, days, total):
    control = MATCH.replace(b"04-30", f"{month:02}-{days}".encode()).replace(b"04-01", f"{month:02}-01".encode())
    control = control.replace(b"G95000425", f"G9500{month:02}25".encode())
    for old, amount in [(189000, total), (15120, total * 8 // 100), (204120, total * 108 // 100)]:
        control = control.replace(str(old).encode(), str(amount).encode())
    return pack({"cost.csv": costs, "invoice.json": control})


class MonthChanges(Rehearsal):
    def test_target_reallocation_and_dependent_detail(self):
        seat = self.owner("Example")
        owner = self.signed_in(seat)
        peer = Membership.objects.create(workspace=seat.workspace, role="reviewer",
                                         user=User.objects.create_user("Peer"), can_export=False)
        reader = self.signed_in(peer)

        def action(path, operation, who=owner, **values):
            page = who.get(path)
            response = who.post(path, dict(action=operation, token=page.context["token"], **values))
            self.assertEqual(response.status_code, 302)

        def close(source):
            location = save(owner, source).url
            url = f"/desk/{owner.get(location).context['selected'].pk}/"
            action(url, "target", amount="178000")
            action(url, "request", assignee=peer.pk, due=timezone.now().date()+timedelta(days=2))
            case = owner.get(url).context["row"].check
            action(f"/cases/{case.pk}/", "respond", reader, finding="verified", confirm="yes", note="Checked.")
            action(f"/cases/{case.pk}/", "resolve", confirm="yes", note="Confirmed.")
            action(url, "close", confirm="yes")
            return owner.get(url).context["row"]

        march = MAY.replace(b"2025-05", b"2025-03").replace(b"G95000525", b"G95000325")
        march = march.replace(b",5500,", b",5000,").replace(b",6500,", b",5000,")
        close(pair(march, 3, 31, 164300))
        april = close(pair(AZ, 4, 30, 189000))
        may = MAY.replace(b",5500,", b",5900,").replace(b",6500,", b",5900,")
        current = close(pair(may, 5, 31, 192200))
        old_text = owner.get(current.issue.url + "?download=1").content
        revised = AZ.replace(b",5500,", b",5450,").replace(b",6500,", b",6450,").replace(b",200,", b",250,")
        link = save(owner, pair(revised, 4, 30, 189000), corrected="yes").url
        for who in (reader, owner):
            page = who.get(link)
            self.assertContains(page, "<td>180,000</td><td>178,500</td>")
            self.assertContains(page, "<td>+25,000</td><td>+23,500</td>")
            self.assertContains(page, "<td>+2,000</td><td>+500</td>")
            self.assertContains(page, "April invoice totals unchanged · $0 pretax difference")
            self.assertContains(page, "Review April close →")
            step = page.context["close_step"]
            self.assertNotEqual(step.pk, april.pk)
            later = who.get(current.source_url)
            self.assertContains(later, "<td>+2,900</td><td>+4,400</td>")
            self.assertContains(later, "May amounts are unchanged")
            self.assertContains(later, "Largest monthly move")
            self.assertNotContains(later, "Daily shift")
            self.assertContains(later, f'class="primary" href="{step.url}">Check April first →')
            self.assertNotContains(later, "Review cases →")
            self.assertContains(later, 'value="issue"', count=int(who == owner))
            if who == owner:
                self.assertContains(later, "Issue a brief separately")
        self.assertNotContains(owner.get(april.source_url), "Direct AI changes")
        self.assertEqual(owner.get(current.issue.url + "?download=1").content, old_text)
