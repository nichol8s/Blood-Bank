"""Scope, filtering and decisions for the interactive role portals."""

from datetime import timedelta
from uuid import uuid4

from django.test import TestCase, override_settings
from django.utils import timezone

from .models import GROUPS, Movement, Stock, Submission, User
from .services import adjust, decide, submit


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class InteractionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Stock.objects.bulk_create(
            [Stock(group=g) for g in GROUPS], ignore_conflicts=True
        )
        cls.admin = User.objects.create_superuser(
            "super@example.invalid", "sample-test-only"
        )
        cls.donor = User.objects.create_user(
            "d@example.invalid", role="donor", group="B+", first_name="Lee"
        )
        cls.patient = User.objects.create_user(
            "p@example.invalid", role="patient", first_name="Ren"
        )
        cls.group = Stock.objects.get(pk="B+")
        adjust(cls.admin, "B+", 20, "Opening count", uuid4())
        adjust(cls.admin, "A-", 10, "Opening count", uuid4())
        for actor, kind, units in (
            (cls.donor, "donation", 3),
            (cls.patient, "request", 6),
        ):
            submit(actor, kind, cls.group, units, uuid4())
            decide(cls.admin, Submission.objects.first().pk, "Approved")
        submit(cls.donor, "request", cls.group, 2, uuid4())
        submit(cls.patient, "request", cls.group, 7, uuid4())

    def test_stock_and_signed_activity(self):
        self.client.force_login(self.admin)
        data = self.client.get("/dashboard/?days=14").context
        self.assertEqual(
            (len(data["points"]), data["added"], data["removed"]), (14, 33, 6)
        )
        self.assertEqual(data["points"][-1], (timezone.localdate(), 33, 6))
        self.assertEqual(data["total"], 27)
        detail = self.client.get("/inventory/", {"group": "B+", "days": 30})
        self.assertEqual(detail.context["added"], 23)
        self.assertEqual(detail.context["removed"], 6)
        self.assertEqual(detail.context["moves"].paginator.count, 3)
        self.assertContains(detail, "B%2B")
        self.assertContains(detail, "17 units")

    def test_period_boundaries_and_filter(self):
        self.client.force_login(self.admin)
        before = timezone.now() - timedelta(days=10)
        Movement.objects.filter(delta=10).update(created=before)
        self.assertEqual(self.client.get("/dashboard/?days=7").context["added"], 23)
        self.assertEqual(self.client.get("/dashboard/?days=30").context["added"], 33)
        data = self.client.get(
            "/inventory/",
            {"day": before.date().isoformat(), "sort": "low", "q": "Opening"},
        )
        self.assertEqual(data.context["moves"].paginator.count, 1)
        self.assertEqual(data.context["moves"][0].delta, 10)
        bad = self.client.get("/inventory/?day=invalid&days=bad&sort=__dict__")
        self.assertEqual(len(bad.context["points"]), 7)
        self.assertEqual(bad.status_code, 200)

    def test_scoped_history_search_and_alerts(self):
        self.client.force_login(self.patient)
        self.assertEqual(
            self.client.get("/history/request/?q=Lee")
            .context["entries"]
            .paginator.count,
            0,
        )
        overview = self.client.get("/dashboard/")
        self.assertEqual(overview.context["complete_fields"], 2)
        self.assertEqual(
            {e.owner_id for e in overview.context["alerts"]}, {self.patient.pk}
        )
        self.assertNotContains(overview, "Opening count")
        self.assertNotContains(overview, "Inventory activity")
        self.assertEqual(self.client.get("/inventory/?days=7").status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get("/history/request/?q=Lee")
            .context["entries"]
            .paginator.count,
            1,
        )
        items = self.client.get("/history/request/?sort=units").context["entries"]
        self.assertEqual([s.units for s in items], [7, 6, 2])
        self.assertEqual(
            [a.status for a in self.client.get("/dashboard/").context["alerts"]],
            ["Pending", "Pending"],
        )

    def test_explorer_handles_all_groups_without_scripts(self):
        for code in GROUPS:
            page = self.client.get("/", {"group": code})
            self.assertEqual(page.context["selected"], code)
            self.assertContains(page, 'aria-pressed="true"', count=1)
            self.assertContains(page, "positive" if code.endswith("+") else "negative")
            self.assertNotContains(page, "units in stock")
        self.assertIn(self.client.get("/?group=bad").context["selected"], GROUPS)

    def test_permissions_and_final_decision(self):
        row = Submission.objects.filter(status="Pending", owner=self.patient).get()
        self.client.force_login(self.donor)
        self.assertEqual(self.client.get(f"/record/{row.pk}/").status_code, 404)
        self.client.force_login(self.admin)
        path = f"/record/{row.pk}/"
        count = Movement.objects.count()
        response = self.client.post(path, {"status": "Rejected", "reason": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pending")
        self.assertEqual(Movement.objects.count(), count)
        self.client.post(path, {"status": "Approved"})
        self.client.post(path, {"status": "Approved"})
        self.assertEqual(Movement.objects.count(), count + 1)
        self.assertEqual(Stock.objects.get(pk="B+").units, 10)

    def test_history_and_inventory_still_work_without_javascript(self):
        self.client.force_login(self.patient)
        data = {"token": uuid4(), "group": "O+", "units": 4}
        self.assertEqual(self.client.post("/new/request/", data).status_code, 302)
        self.client.post("/new/request/", data)
        self.assertEqual(Submission.objects.filter(token=data["token"]).count(), 1)
        entry = Submission.objects.get(token=data["token"])
        self.assertContains(
            self.client.get("/history/request/"), f"/record/{entry.pk}/"
        )
        self.assertContains(self.client.get(f"/record/{entry.pk}/"), "Awaiting review")
