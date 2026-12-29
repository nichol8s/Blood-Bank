from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError, connections, transaction
from django.db.models import ProtectedError, Sum
from django.test import Client, TestCase, TransactionTestCase, override_settings

from .models import GROUPS, Movement, Stock, Submission, User
from .services import adjust, decide, submit

PASSWORD = "Local-test-52-Example"


def accounts():
    return (
        User.objects.create_superuser("test@example.invalid", PASSWORD),
        User.objects.create_user(
            "first@example.invalid", PASSWORD, role="donor", group="A+"
        ),
        User.objects.create_user("second@example.invalid", PASSWORD, role="patient"),
    )


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PortalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin, cls.donor, cls.patient = accounts()
        Stock.objects.bulk_create(
            [Stock(group=g) for g in GROUPS], ignore_conflicts=True
        )
        cls.group = Stock.objects.get(pk="A+")

    def setUp(self):
        cache.clear()

    def entry(self, kind="donation", units=3):
        owner = self.donor if kind == "donation" else self.patient
        submit(owner, kind, self.group, units, uuid4())
        return Submission.objects.first()

    def balance(self):
        self.group.refresh_from_db()
        return self.group.units

    def test_groups(self):
        self.assertCountEqual(Stock.objects.values_list("group", flat=True), GROUPS)
        self.assertEqual(self.balance(), 0)

    def test_signup(self):
        data = {
            "role": "donor",
            "first_name": "Sam",
            "group": "O-",
            "email": "NEW@example.invalid",
            "password1": PASSWORD,
            "password2": PASSWORD,
            "is_superuser": True,
        }
        self.assertRedirects(self.client.post("/signup/", data), "/login/")
        user = User.objects.get(email=data["email"].lower())
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertContains(self.client.post("/signup/", data), "unavailable")
        for role, group in [("admin", "A+"), ("donor", ""), ("donor", "C+")]:
            self.client.post(
                "/signup/",
                dict(data, role=role, group=group, email="another@example.invalid"),
            )
        self.assertEqual(User.objects.count(), 4)

    def test_login_logout(self):
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)
        result = self.client.post(
            "/login/?next=https://example.org/",
            {"username": self.donor.email.upper(), "password": PASSWORD},
        )
        self.assertRedirects(result, "/dashboard/")
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertRedirects(self.client.post("/logout/"), "/")
        self.assertEqual(self.client.get("/account/").status_code, 302)

    def test_reset_and_limit(self):
        for email in ("unknown@example.invalid", self.patient.email):
            self.assertRedirects(
                self.client.post("/recover/", {"email": email}), "/recover/sent/"
            )
        self.assertEqual(len(mail.outbox), 1)
        for _ in range(3):
            self.client.post("/recover/", {"email": "test@example.invalid"})
        self.assertEqual(
            self.client.post("/recover/", {"email": self.donor.email}).status_code, 429
        )

    def test_recovery_token_and_password_change(self):
        self.client.post("/recover/", {"email": self.donor.email})
        link = next(
            line.strip()
            for line in mail.outbox[0].body.splitlines()
            if "/recover/" in line
        )
        step = self.client.get(link)
        self.assertEqual(step.status_code, 302)
        password = "Example-replaced-9382"
        result = self.client.post(
            step.url, {"new_password1": password, "new_password2": password}
        )
        self.assertRedirects(result, "/reset-complete/")
        self.assertFalse(self.client.get(link).context["validlink"])
        self.assertFalse(self.client.login(email=self.donor.email, password=PASSWORD))
        self.assertTrue(self.client.login(email=self.donor.email, password=password))
        self.assertRedirects(
            self.client.post(
                "/account/password/",
                {
                    "old_password": password,
                    "new_password1": PASSWORD,
                    "new_password2": PASSWORD,
                },
            ),
            "/account/",
        )
        self.assertTrue(self.client.login(email=self.donor.email, password=PASSWORD))

    def test_private_response_and_no_get_mutation(self):
        self.client.force_login(self.admin)
        response = self.client.get("/dashboard/")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("frame-ancestors 'none'", response["Content-Security-Policy"])
        self.assertEqual(
            self.client.get(f"/person/{self.patient.pk}/access/").status_code, 405
        )
        self.assertEqual(
            self.client.post(
                f"/person/{self.patient.pk}/access/", {"access": "invalid"}
            ).status_code,
            403,
        )
        self.assertRedirects(
            self.client.post("/account/", {"first_name": "Alex", "is_superuser": "0"}),
            "/account/",
        )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_superuser)

    def test_scope_and_review_history(self):
        entry = self.entry()
        self.client.force_login(self.donor)
        location = f"/record/{entry.pk}/"
        self.client.post(location, {"status": "Approved"})
        entry.refresh_from_db()
        self.assertEqual(entry.status, "Pending")
        self.client.force_login(self.admin)
        self.client.post(location, {"status": "Rejected", "reason": "Duplicate row"})
        self.client.force_login(self.donor)
        self.assertContains(self.client.get(location), "Duplicate row")
        self.assertEqual(
            self.client.get("/history/donation/?status=Rejected")
            .context["entries"]
            .paginator.count,
            1,
        )
        self.assertEqual(self.balance(), 0)

    def test_logged_out_and_disabled_access(self):
        for path in ("/inventory/", "/history/request/", "/account/", "/new/request/"):
            self.assertEqual(self.client.get(path).status_code, 302)
        self.client.force_login(self.patient)
        User.objects.filter(pk=self.patient.pk).update(is_active=False)
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)
        self.assertFalse(self.client.login(email=self.patient.email, password=PASSWORD))

    def test_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(client.post("/inventory/change/", {}).status_code, 403)

    def test_permissions(self):
        other = self.entry()
        self.client.force_login(self.patient)
        for path in (
            "/inventory/",
            "/inventory/change/",
            "/people/donor/",
            "/new/donation/",
            "/history/donation/",
            f"/person/{self.donor.pk}/",
        ):
            self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(
            self.client.post(f"/person/{self.donor.pk}/access/").status_code, 403
        )
        self.assertEqual(
            self.client.post(
                f"/record/{other.pk}/", {"status": "Approved"}
            ).status_code,
            404,
        )
        self.assertNotContains(self.client.get("/dashboard/"), f"/record/{other.pk}/")
        self.assertRaises(PermissionDenied, decide, self.patient, other.pk, "Approved")
        self.assertRaises(
            PermissionDenied, adjust, self.patient, self.group, 2, "No", uuid4()
        )
        self.assertRaises(
            PermissionDenied, submit, self.patient, "donation", self.group, 1, uuid4()
        )

    def test_profile_and_archiving(self):
        item = self.entry()
        self.client.force_login(self.donor)
        self.client.post(
            "/account/",
            {
                "first_name": "Changed",
                "group": "O-",
                "role": "patient",
                "is_superuser": "1",
            },
        )
        self.donor.refresh_from_db()
        self.assertEqual(
            (
                self.donor.first_name,
                self.donor.group,
                self.donor.role,
                self.donor.is_superuser,
            ),
            ("Changed", "O-", "donor", False),
        )
        item.refresh_from_db()
        self.assertEqual(item.group_id, "A+")
        self.client.force_login(self.admin)
        self.client.post(f"/person/{self.donor.pk}/access/", {"access": "disable"})
        self.assertRaises(ValidationError, decide, self.admin, item.pk, "Approved")
        self.donor.refresh_from_db()
        self.assertFalse(self.donor.is_active)
        self.assertRaises(ProtectedError, self.donor.delete)
        self.assertEqual(self.client.get(f"/person/{self.admin.pk}/").status_code, 404)

    def test_submission_replay_and_spoofing(self):
        self.client.force_login(self.donor)
        data = {
            "group": "B+",
            "units": 2,
            "owner": self.patient.pk,
            "status": "Approved",
            "token": uuid4(),
        }
        self.assertRedirects(
            self.client.post("/new/donation/", data), "/history/donation/"
        )
        self.assertEqual(self.client.post("/new/donation/", data).status_code, 200)
        entry = Submission.objects.get()
        self.assertEqual(
            (entry.owner, entry.status, entry.group_id), (self.donor, "Pending", "A+")
        )
        self.assertEqual(self.balance(), 0)
        self.client.post("/new/request/", dict(data, token=uuid4()))
        self.assertEqual(Submission.objects.get(kind="request").owner, self.donor)

    def test_validation(self):
        self.client.force_login(self.patient)
        for units, group in [
            (0, "A+"),
            (-1, "A+"),
            (101, "A+"),
            (1, "ZZ"),
            ("1.2", "A+"),
        ]:
            self.client.post(
                "/new/request/", {"units": units, "group": group, "token": uuid4()}
            )
        self.assertFalse(Submission.objects.exists())
        self.assertRedirects(
            self.client.post(
                "/new/request/", {"units": 2, "group": "A+", "token": uuid4()}
            ),
            "/history/request/",
        )

    def test_approval_once(self):
        for kind, expected in [("donation", 3), ("request", 0)]:
            item = self.entry(kind)
            self.client.force_login(self.admin)
            url = f"/record/{item.pk}/"
            self.assertRedirects(self.client.post(url, {"status": "Approved"}), url)
            self.client.post(url, {"status": "Approved"})
            self.client.get(url)
            self.assertEqual(self.balance(), expected)
            self.assertEqual(Movement.objects.get(source=item).balance, expected)
            self.assertRaises(
                ValidationError, decide, self.admin, item.pk, "Rejected", "Late"
            )
        self.assertEqual(Movement.objects.count(), 2)

    def test_rejection_and_cancellation(self):
        for kind in ["donation", "request"]:
            item = self.entry(kind)
            self.assertRaises(ValidationError, decide, self.admin, item.pk, "Rejected")
            self.assertRaises(ValidationError, decide, self.admin, item.pk, "MadeUp")
            decide(self.admin, item.pk, "Rejected", "Duplicate")
            self.assertRaises(ValidationError, decide, self.admin, item.pk, "Approved")
            item = self.entry(kind)
            self.client.force_login(item.owner)
            self.client.post(f"/record/{item.pk}/")
            item.refresh_from_db()
            self.assertEqual(item.status, "Cancelled")
        self.assertEqual(self.balance(), 0)
        self.assertFalse(Movement.objects.exists())

    def test_insufficient_rolls_back(self):
        item = self.entry("request")
        self.assertRaises(ValidationError, decide, self.admin, item.pk, "Approved")
        item.refresh_from_db()
        self.assertEqual(
            (item.status, item.reviewer, item.decided), ("Pending", None, None)
        )
        self.assertEqual(self.balance(), 0)
        self.assertFalse(Movement.objects.exists())

    def test_manual_changes(self):
        token = uuid4()
        adjust(self.admin, self.group, 10, "Count", token)
        for delta, reason, key in [
            (10, "Again", token),
            (0, "Empty", uuid4()),
            (-11, "Excess", uuid4()),
            (2, " ", uuid4()),
        ]:
            self.assertRaises(
                ValidationError, adjust, self.admin, self.group, delta, reason, key
            )
        adjust(self.admin, self.group, -6, "Correction", uuid4())
        self.assertEqual(self.balance(), 4)
        self.assertEqual(Movement.objects.aggregate(Sum("delta"))["delta__sum"], 4)

    def test_archived_session_stays_revoked(self):
        self.client.force_login(self.patient)
        manager = Client()
        manager.force_login(self.admin)
        path = f"/person/{self.patient.pk}/access/"
        for change in ("disable", "enable"):
            self.assertEqual(manager.post(path, {"access": change}).status_code, 302)
        self.assertEqual(self.client.get("/dashboard/").status_code, 302)
        self.assertTrue(self.client.login(email=self.patient.email, password=PASSWORD))

    def test_admin_metrics_and_query_budget(self):
        self.client.force_login(self.admin)
        for _ in range(12):
            self.entry()
        with self.assertNumQueries(8):
            result = self.client.get("/dashboard/")
        self.assertEqual(result.context["counts"]["donationPending"], 12)
        self.assertContains(result, "/history/donation/?status=Pending")
        self.assertContains(result, "/people/patient/")

    def test_constraints(self):
        for invalid in ({"units": 0}, {"status": "Approved"}, {"kind": "unknown"}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Submission.objects.create(
                    **(
                        {
                            "owner": self.donor,
                            "group": self.group,
                            "kind": "donation",
                            "units": 1,
                        }
                        | invalid
                    )
                )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Stock.objects.update(units=-1)

    def test_filters_and_paging(self):
        self.client.force_login(self.admin)
        for _ in range(12):
            self.entry()
        result = self.client.get(
            "/history/donation/?group=A%2B&status=Pending&page=2&sort=old"
        )
        self.assertEqual(len(result.context["entries"]), 2)
        self.assertEqual(
            len(
                self.client.get("/history/donation/?status=Approved").context["entries"]
            ),
            0,
        )
        self.assertContains(self.client.get("/people/donor/?q=first"), self.donor.email)


class RaceTests(TransactionTestCase):
    def test_racing_reviews(self):
        Stock.objects.bulk_create(
            [Stock(group=g) for g in GROUPS], ignore_conflicts=True
        )
        admin, donor, patient = accounts()
        stock = Stock.objects.get(pk="O-")
        adjust(admin, stock, 2, "Test count", uuid4())
        for owner in (donor, patient):
            submit(owner, "request", stock, 2, uuid4())
        ids = list(Submission.objects.values_list("pk", flat=True))
        gate = Barrier(3, timeout=10)

        def worker(pk):
            try:
                gate.wait()
                decide(admin, pk, "Approved")
                return "approved"
            except ValidationError:
                return "declined"
            except OperationalError as exc:
                if "locked" not in str(exc):
                    raise
                return "busy"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=3) as pool:
            outcomes = list(pool.map(worker, [ids[0], ids[0], ids[1]]))
        self.assertEqual(outcomes.count("approved"), 1)
        stock.refresh_from_db()
        self.assertEqual(stock.units, 0)
        self.assertEqual(Movement.objects.filter(source__isnull=False).count(), 1)
        self.assertEqual(Submission.objects.filter(status="Pending").count(), 1)
