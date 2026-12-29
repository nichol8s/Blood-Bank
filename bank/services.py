from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import MEMBERS, Movement, Stock, Submission, User


def require_admin(user):
    if not user.is_active or not user.is_superuser:
        raise PermissionDenied


@transaction.atomic
def submit(owner, kind, group, units, token):
    if (
        not owner.is_active
        or owner.role not in MEMBERS
        or (kind == "donation" and owner.role != "donor")
    ):
        raise PermissionDenied
    if kind == "donation" and group.pk != owner.group:
        raise ValidationError("Your blood group changed. Reload the form.")
    item = Submission(owner=owner, kind=kind, group=group, units=units, token=token)
    item.full_clean(validate_unique=False)
    saved, created = Submission.objects.get_or_create(
        token=token,
        defaults={"owner": owner, "kind": kind, "group": group, "units": units},
    )
    if not created:
        raise ValidationError("This form was already submitted. Check your history.")
    return saved


def _move(actor, group, delta, reason, **reference):
    if not Stock.objects.filter(pk=group, units__gte=max(0, -delta)).update(
        units=F("units") + delta
    ):
        raise ValidationError("Insufficient stock. No changes made.")
    balance = Stock.objects.get(pk=group).units
    Movement.objects.create(
        actor=actor,
        group_id=group,
        delta=delta,
        balance=balance,
        reason=reason,
        **reference,
    )


@transaction.atomic
def adjust(actor, group, delta, reason, token):
    require_admin(actor)
    if not 0 < abs(delta) <= 10000 or not reason.strip() or len(reason) > 200:
        raise ValidationError("Enter a nonzero change up to 10,000 and a reason.")
    if Movement.objects.filter(token=token).exists():
        raise ValidationError("Adjustment already recorded.")
    _move(actor, group, delta, reason.strip(), token=token)


@transaction.atomic
def decide(actor, pk, status, reason=""):
    pending = Submission.objects.filter(pk=pk, status="Pending")
    if status == "Cancelled":
        pending = pending.filter(owner=actor)
    elif status in ("Approved", "Rejected"):
        require_admin(actor)
        if status == "Rejected" and not reason.strip():
            raise ValidationError("Please explain the rejection.")
    else:
        raise ValidationError("Invalid decision.")
    if len(reason) > 200 or not actor.is_active:
        raise ValidationError("Invalid review.")
    if not pending.update(
        status=status, reviewer=actor, decided=timezone.now(), reason=reason.strip()
    ):
        raise ValidationError("Record unavailable or already processed.")
    if status == "Approved":
        item = Submission.objects.get(pk=pk)
        if not User.objects.select_for_update().get(pk=item.owner_id).is_active:
            raise ValidationError("Account disabled. Review the account first.")
        delta = item.units if item.kind == "donation" else -item.units
        _move(actor, item.group_id, delta, f"{item.kind.title()} #{pk}", source=item)
