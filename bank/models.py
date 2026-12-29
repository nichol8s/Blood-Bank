import uuid

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")
GROUP_CHOICES = [(g, g) for g in GROUPS]
MEMBERS = ("donor", "patient")
KINDS = ("donation", "request")
STATES = ("Pending", "Approved", "Rejected", "Cancelled")


class Accounts(BaseUserManager):
    def create_user(self, email, password=None, **fields):
        account = self.model(email=email, **fields)
        account.set_password(password)
        account.save(using=self._db)
        return account

    def create_superuser(self, email, password, **fields):
        return self.create_user(
            email, password, is_superuser=True, is_staff=True, **fields
        )


class User(AbstractUser):
    username = None
    session_epoch = models.PositiveIntegerField(default=0)

    def _get_session_auth_hash(self, secret=None):
        # Re-enabling access must not revive sessions issued before a suspension.
        base = super()._get_session_auth_hash(secret)
        return f"{base}.{self.session_epoch}"

    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=10,
        choices=[(v, v.title()) for v in MEMBERS],
        blank=True,
        db_index=True,
    )
    group = models.CharField(
        "blood group", max_length=3, choices=GROUP_CHOICES, blank=True
    )
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = Accounts()

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="canonical_email"),
            models.CheckConstraint(
                condition=Q(is_superuser=True, role="")
                | Q(is_superuser=False, role__in=MEMBERS),
                name="valid_role",
            ),
            models.CheckConstraint(
                condition=Q(group__in=GROUPS)
                | Q(group="", is_superuser=True)
                | Q(group="", role="patient"),
                name="profile_group",
            ),
        ]

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    @property
    def label(self):
        return self.first_name or (
            "Administrator" if self.is_superuser else self.role.title()
        )

    @property
    def portal(self):
        return "Administrator" if self.is_superuser else self.role.title()


class Stock(models.Model):
    group = models.CharField(primary_key=True, max_length=3, choices=GROUP_CHOICES)
    units = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(group__in=GROUPS), name="stock_group")
        ]

    def __str__(self):
        return self.group

    @property
    def level(self):
        if not self.units:
            return "Empty"
        return "Low stock" if self.units < 5 else "Available"


class Submission(models.Model):
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(
        User, on_delete=models.PROTECT, related_name="submissions"
    )
    kind = models.CharField(max_length=10, choices=[(k, k.title()) for k in KINDS])
    group = models.ForeignKey(
        Stock, on_delete=models.PROTECT, verbose_name="blood group"
    )
    units = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(100)]
    )
    status = models.CharField(
        max_length=10, choices=[(s, s) for s in STATES], default="Pending"
    )
    created = models.DateTimeField(auto_now_add=True)
    decided = models.DateTimeField(null=True, blank=True)
    reviewer = models.ForeignKey(
        User, on_delete=models.PROTECT, null=True, blank=True, related_name="reviews"
    )
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created", "-pk"]
        indexes = [
            models.Index(fields=["kind", "status", "-created"]),
            models.Index(fields=["owner", "-created"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=KINDS, units__range=(1, 100)),
                name="valid_submission",
            ),
            models.CheckConstraint(
                condition=Q(status="Pending", reviewer=None, decided=None)
                | Q(
                    status__in=STATES[1:], reviewer__isnull=False, decided__isnull=False
                ),
                name="decision_complete",
            ),
        ]


class Movement(models.Model):
    group = models.ForeignKey(Stock, on_delete=models.PROTECT)
    delta = models.BigIntegerField()
    balance = models.PositiveBigIntegerField()
    source = models.OneToOneField(Submission, null=True, on_delete=models.PROTECT)
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    reason = models.CharField(max_length=200)
    created = models.DateTimeField(auto_now_add=True)
    token = models.UUIDField(default=uuid.uuid4, unique=True)

    class Meta:
        ordering = ["-created", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(delta=0) & ~Q(reason=""), name="explained_change"
            )
        ]
