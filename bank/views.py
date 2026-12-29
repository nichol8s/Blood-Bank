from datetime import datetime, time, timedelta
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordResetView
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import forms, services
from .models import GROUPS, KINDS, MEMBERS, STATES, Movement, Stock, Submission, User


def shell(request):
    context = {"demo": settings.DEMO, "groups": GROUPS}
    if (
        hasattr(request, "user")
        and request.user.is_authenticated
        and request.path not in ("/", "/dashboard/")
    ):
        context["alerts"] = activity(visible(request.user), request.user)
    return context


def activity(items, user):
    if user.is_superuser:
        return items.filter(status="Pending").order_by("created", "pk")[:5]
    return items.exclude(status__in=("Pending", "Cancelled")).order_by(
        "-decided", "-pk"
    )[:5]


def error(request, exception=None, reason=None):
    status = (
        403
        if reason is not None or isinstance(exception, PermissionDenied)
        else 404
        if isinstance(exception, Http404)
        else 400
        if exception
        else 500
    )
    return render(request, "error.html", {"status": status}, status=status)


def admin_only(view):
    @login_required
    @wraps(view)
    def guarded(request, **kwargs):
        services.require_admin(request.user)
        return view(request, **kwargs)

    return guarded


def limited(request, limit):
    key = f"attempt:{request.path}:{request.META.get('REMOTE_ADDR')}"
    cache.add(key, 0, 300)
    return cache.incr(key) > limit


class Throttle:
    limit = 15

    def post(self, request, *args, **kwargs):
        if limited(request, self.limit):
            return render(request, "error.html", {"status": 429}, status=429)
        return super().post(request, *args, **kwargs)


class LimitedLogin(Throttle, LoginView):
    pass


class LimitedReset(Throttle, PasswordResetView):
    limit = 5


def home(request):
    # The public explorer uses group nomenclature only.
    abo = {
        "A": "Red cells have the A antigen.",
        "B": "Red cells have the B antigen.",
        "AB": "Red cells have both A and B antigens.",
        "O": "Red cells have neither A nor B antigens.",
    }
    rh = {
        "+": "RhD positive means the D antigen is present.",
        "-": "RhD negative means the D antigen is absent.",
    }
    facts = {group: [abo[group[:-1]], rh[group[-1]]] for group in GROUPS}
    selected = request.GET.get("group")
    if selected not in GROUPS:
        selected = GROUPS[0]
    return render(
        request,
        "home.html",
        {
            "selected": selected,
            "education": facts,
            "abo": facts[selected][0],
            "rh": facts[selected][1],
        },
    )


def signup(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST" and limited(request, 10):
        return render(request, "error.html", {"status": 429}, status=429)
    form = forms.Signup(
        request.POST if request.method == "POST" else None,
        initial={"role": request.GET.get("role", "donor")},
    )
    if form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error("email", "Email unavailable.")
        else:
            messages.success(request, "Account created. Sign in to continue.")
            return redirect("login")
    return render(
        request,
        "form.html",
        {"title": "Create account", "form": form, "button": "Create account"},
    )


@login_required
def profile(request):
    form = forms.Profile(
        request.POST if request.method == "POST" else None, instance=request.user
    )
    if form.is_valid():
        form.save(commit=False).save(update_fields=list(form.fields))
        messages.success(request, "Profile saved.")
        return redirect("profile")
    return render(
        request,
        "form.html",
        {
            "title": "Account settings",
            "description": request.user.email,
            "form": form,
            "button": "Save changes",
        },
    )


def visible(user):
    items = Submission.objects.select_related("owner", "group", "reviewer").defer(
        "owner__password", "reviewer__password"
    )
    return items if user.is_superuser else items.filter(owner=user)


@login_required
def dashboard(request):
    user = request.user
    items = visible(user)
    counts = items.aggregate(
        **{
            kind + state: Count("id", filter=Q(kind=kind, status=state))
            for kind in KINDS
            for state in STATES
        },
        total=Count("id"),
        requests=Count("id", filter=Q(kind="request")),
    )
    context = {"title": "Overview", "entries": items[:5], "counts": counts}
    context["alerts"] = activity(items, user)
    if user.is_superuser:
        members = User.objects.aggregate(
            **{role: Count("pk", filter=Q(role=role)) for role in MEMBERS}
        )
        context.update(inventory_data())
        context.update(activity_chart(request))
        context["metrics"] = [
            ("Donors", members["donor"], "/people/donor/"),
            ("Patients", members["patient"], "/people/patient/"),
            *[
                (
                    f"{state} {kind}s",
                    counts[kind + state],
                    f"/history/{kind}/?status={state}",
                )
                for kind in KINDS
                for state in ("Pending", "Approved")
            ],
        ]
    else:
        context["complete_fields"] = sum(
            bool(v) for v in [user.first_name, user.email, user.group]
        )
        context["metrics"] = [
            ("Total requests", counts["requests"], "/history/request/"),
            *[
                (state, counts["request" + state], f"/history/request/?status={state}")
                for state in ("Pending", "Approved", "Rejected")
            ],
        ]
    return render(request, "dashboard.html", context)


def page(request, query):
    return Paginator(query, 10).get_page(request.GET.get("page"))


@login_required
def history(request, kind):
    if kind not in KINDS:
        raise Http404
    if kind == "donation" and request.user.role == "patient":
        raise PermissionDenied
    items = visible(request.user).filter(kind=kind)
    state = request.GET.get("status")
    group = request.GET.get("group")
    if state in STATES:
        items = items.filter(status=state)
    if group in GROUPS:
        items = items.filter(group_id=group)
    term = request.GET.get("q", "").strip()[:80]
    if term:
        match = Q(group_id=term.upper()) | Q(status__icontains=term)
        if term.lstrip("#").isascii() and term.lstrip("#").isdigit() and len(term) < 18:
            match |= Q(pk=int(term.lstrip("#")))
        if request.user.is_superuser:
            match |= Q(owner__first_name__icontains=term)
        items = items.filter(match)
    items = ordered(
        request,
        items,
        {
            "new": "-created",
            "old": "created",
            "units": "-units",
            "small": "units",
            "group": "group_id",
            "status": "status",
        },
        "new",
    )
    return render(
        request,
        "list.html",
        {
            "title": kind.title() + "s",
            "entries": page(request, items),
            "states": STATES,
            "kind": kind,
        },
    )


def action(request, form, operation, success, destination):
    if form.is_valid():
        try:
            result = operation(request.user, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        except (OperationalError, IntegrityError):
            form.add_error(None, "Storage unavailable. Check history before retrying.")
        else:
            if isinstance(result, Submission):
                messages.success(request, success, extra_tags=f"receipt-{result.pk}")
            else:
                messages.success(request, success)
            return destination


@login_required
def create(request, kind):
    if kind not in KINDS:
        raise Http404
    donor = kind == "donation"
    if request.user.is_superuser or (donor and request.user.role != "donor"):
        raise PermissionDenied
    form = forms.Entry(
        request.POST if request.method == "POST" else None,
        donor=request.user if donor else None,
    )
    return action(
        request,
        form,
        lambda actor, **data: services.submit(actor, kind, **data),
        "Submitted for review.",
        redirect("history", kind=kind),
    ) or render(
        request,
        "form.html",
        {
            "title": "Submit donation" if donor else "Request blood",
            "form": form,
            "button": "Submit " + kind,
            "description": "Approval records an inventory change only. Medical screening requires a qualified professional."
            if donor
            else "For urgent care, contact local emergency services. This portal cannot arrange emergency delivery.",
        },
    )


@login_required
def record(request, pk):
    item = get_object_or_404(visible(request.user), pk=pk)
    admin = request.user.is_superuser
    form = (
        forms.Review(request.POST if request.method == "POST" else None)
        if admin
        else forms.Cancel(request.POST if request.method == "POST" else None)
    )
    if request.method == "POST":
        result = action(
            request,
            form,
            lambda actor, **data: (
                services.decide(actor, pk, **data)
                if admin
                else services.decide(actor, pk, "Cancelled")
            ),
            "Decision recorded." if admin else "Submission cancelled.",
            redirect("record", pk=pk),
        )
        if result:
            return result
        item.refresh_from_db()
    return render(
        request,
        "record.html",
        {"title": f"{item.kind.title()} #{pk}", "item": item, "form": form},
    )


def activity_chart(request, group=None):
    days = {"7": 7, "14": 14, "30": 30}.get(request.GET.get("days"), 7)
    start = timezone.localdate() - timedelta(days=days - 1)
    moves = Movement.objects.filter(
        created__gte=timezone.make_aware(datetime.combine(start, time.min))
    )
    if group:
        moves = moves.filter(group_id=group)
    by_day = (
        moves.annotate(day=TruncDate("created"))
        .values("day")
        .annotate(
            added=Sum("delta", filter=Q(delta__gt=0)),
            removed=Sum("delta", filter=Q(delta__lt=0)),
        )
        .order_by("day")
    )
    totals = {point["day"]: point for point in by_day}
    points = []
    for i in range(days):
        day = start + timedelta(days=i)
        data = totals.get(day, {})
        points.append((day, data.get("added") or 0, abs(data.get("removed") or 0)))
    return {
        "points": points,
        "period": days,
        "scale": max([max(a, b) for _, a, b in points] + [1]),
        "added": sum(a for _, a, b in points),
        "removed": sum(b for _, a, b in points),
    }


def ordered(request, query, fields, default):
    key = request.GET.get("sort", default)
    order = fields.get(key, fields[default])
    return query.order_by(order, "-pk" if order.startswith("-") else "pk")


def inventory_data():
    stocks = list(Stock.objects.order_by("group"))
    return {
        "stocks": stocks,
        "total": sum(s.units for s in stocks),
        "peak": max([s.units for s in stocks] + [1]),
    }


@admin_only
def inventory(request):
    movements = Movement.objects.select_related("actor").defer("actor__password")
    group = request.GET.get("group")
    if group in GROUPS:
        movements = movements.filter(group_id=group)
    term = request.GET.get("q", "").strip()[:100]
    if term:
        movements = movements.filter(
            Q(reason__icontains=term) | Q(actor__email__icontains=term)
        )
    try:
        day = datetime.strptime(request.GET.get("day", ""), "%Y-%m-%d").date()
    except ValueError:
        day = None
    if day:
        movements = movements.filter(created__date=day)
    movements = ordered(
        request,
        movements,
        {"new": "-created", "old": "created", "high": "-delta", "low": "delta"},
        "new",
    )
    return render(
        request,
        "inventory.html",
        dict(
            title="Inventory",
            moves=page(request, movements),
            day=day,
            selected_group=group if group in GROUPS else None,
            **inventory_data(),
            **activity_chart(request, group if group in GROUPS else None),
        ),
    )


@admin_only
def adjust(request):
    form = forms.Change(
        request.POST if request.method == "POST" else None,
        initial={"group": request.GET.get("group")},
    )
    return action(
        request, form, services.adjust, "Inventory adjusted.", redirect("inventory")
    ) or render(
        request,
        "form.html",
        {
            "title": "Adjust inventory",
            "button": "Apply adjustment",
            "description": "Record a signed change. Include a reason without personal information.",
            "form": form,
            "confirm": "Apply this inventory change?",
        },
    )


@admin_only
def people(request, role):
    if role not in MEMBERS:
        raise Http404
    users = ordered(
        request,
        User.objects.filter(role=role),
        {
            "name": "first_name",
            "desc": "-first_name",
            "group": "group",
            "access": "is_active",
        },
        "name",
    )
    term = request.GET.get("q", "").strip()[:100]
    if term:
        users = users.filter(Q(first_name__icontains=term) | Q(email__icontains=term))
    return render(
        request,
        "people.html",
        {"title": role.title() + "s", "members": page(request, users)},
    )


@admin_only
def member(request, pk):
    person = get_object_or_404(User, pk=pk, role__in=MEMBERS)
    form = forms.Profile(
        request.POST if request.method == "POST" else None, instance=person
    )
    if form.is_valid():
        form.save(commit=False).save(update_fields=list(form.fields))
        messages.success(request, "Details updated.")
        return redirect("member", pk=pk)
    return render(
        request,
        "member.html",
        {
            "title": person.label,
            "person": person,
            "form": form,
            "entries": page(request, person.submissions.select_related("owner")),
        },
    )


@admin_only
@require_POST
def access(request, pk):
    person = get_object_or_404(User, pk=pk, role__in=MEMBERS)
    if request.POST.get("access") not in ("enable", "disable"):
        raise PermissionDenied
    User.objects.filter(pk=pk, role__in=MEMBERS).update(
        is_active=request.POST["access"] == "enable",
        session_epoch=F("session_epoch") + 1,
    )
    messages.success(request, "Account access updated.")
    return redirect("member", pk=person.pk)
