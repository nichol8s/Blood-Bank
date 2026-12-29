import ctypes
import secrets
from ctypes import wintypes
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from bank.models import Movement, Stock, Submission, User
from bank.services import adjust, decide, submit


def protect(text):
    """Produce a Windows PowerShell SecureString using current-user DPAPI."""

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]

    raw = text.encode("utf-16-le")
    buffer = ctypes.create_string_buffer(raw)
    source = Blob(len(raw), ctypes.addressof(buffer))
    encrypted = Blob()
    if not ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(source), None, None, None, None, 1, ctypes.byref(encrypted)
    ):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(encrypted.data, encrypted.size).hex()
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(encrypted.data))


class Command(BaseCommand):
    help = "Populate the empty local demo database once."

    @transaction.atomic
    def handle(self, **options):
        folder = settings.BASE_DIR / ".local"
        if (
            not settings.DEMO
            or Path(connection.settings_dict["NAME"]).resolve()
            != (folder / "demo.sqlite3").resolve()
        ):
            raise CommandError("Use local.ps1 with its dedicated demo database.")
        credentials = folder / "demo-accounts.dpapi"
        if User.objects.filter(email="admin@example.invalid").exists():
            self.stdout.write(
                "Existing demo. Use local.ps1 accounts to view local sign-ins."
            )
            return
        if (
            User.objects.exists()
            or Movement.objects.exists()
            or Stock.objects.exclude(units=0).exists()
        ):
            raise CommandError("Demo requires an empty database.")
        lines = []
        for role, name, group in [
            ("admin", "Alex Rivera", ""),
            ("donor", "Jamie Chen", "O+"),
            ("patient", "Sam Reed", "A-"),
        ]:
            email = role + "@example.invalid"
            password = secrets.token_urlsafe(18)
            lines.append(f"{email}  {password}")
            fields = {"first_name": name, "group": group}
            if role == "admin":
                admin = User.objects.create_superuser(email, password, **fields)
            else:
                User.objects.create_user(email, password, role=role, **fields)
        for stock, units in zip(
            Stock.objects.order_by("group"), [18, 4, 12, 2, 24, 8, 32, 6], strict=True
        ):
            adjust(admin, stock.pk, units, "Simulated opening balance", uuid4())
        for role, kind, group, units, status in [
            ("donor", "donation", "O+", 1, "Approved"),
            ("patient", "request", "A-", 2, "Approved"),
            ("donor", "request", "B+", 3, "Rejected"),
            ("donor", "donation", "O+", 2, "Pending"),
            ("patient", "request", "AB+", 2, "Pending"),
            ("donor", "request", "A+", 1, "Pending"),
        ]:
            token = uuid4()
            submit(
                User.objects.get(role=role),
                kind,
                Stock.objects.get(pk=group),
                units,
                token,
            )
            if status != "Pending":
                decide(
                    admin,
                    Submission.objects.get(token=token).pk,
                    status,
                    "Duplicate entry" if status == "Rejected" else "",
                )
        protected = protect("\n".join(lines))
        with credentials.open("x") as stream:
            stream.write(protected)
        self.stdout.write("Use local.ps1 accounts to view local sign-ins.")
