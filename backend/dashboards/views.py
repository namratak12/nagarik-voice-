from django.contrib.auth.decorators import login_required
from datetime import date

from django.db.models import Avg, Count, OuterRef, Q, Subquery
from django.db.models.functions import TruncMonth
from django.utils import timezone
from django.shortcuts import redirect, render

from accounts.models import User
from accounts.permissions import role_required
from complaints.models import Complaint, Feedback, StatusHistory
from complaints.maps import map_points
from complaints.views import citizen_home
from departments.models import Department

S = Complaint.Status
OVERVIEW_MAP_LIMIT = 500  # open complaints shown on the overview map


@login_required
def home(request):
    """Sends each user to the dashboard for their role (used after login)."""
    if request.user.is_citizen:
        return redirect("dashboards:citizen")
    if request.user.is_government_admin:
        return redirect("dashboards:admin")
    return redirect("work:list")


@role_required(User.Role.CITIZEN)
def citizen(request):
    return citizen_home(request)


@role_required(User.Role.ADMIN)
def admin(request):
    counts = dict(Complaint.objects.values_list("status").annotate(n=Count("id")))
    total = sum(counts.values())
    # "percent" sets the length of each coloured bar on the overview.
    statuses = [
        {"value": value, "label": label, "count": counts.get(value, 0),
         "percent": round(100 * counts.get(value, 0) / total) if total else 0}
        for value, label in S.choices
    ]
    departments = list(Department.objects.filter(is_active=True).annotate(
        open_count=Count("complaints", filter=Q(complaints__status__in=[S.ASSIGNED, S.IN_PROGRESS]))
    ))
    busiest = max((d.open_count for d in departments), default=0)
    for d in departments:
        d.percent = round(100 * d.open_count / busiest) if busiest else 0
    open_complaints = Complaint.objects.exclude(status__in=[S.RESOLVED, S.REJECTED])
    return render(
        request,
        "dashboards/admin.html",
        {
            "total": total,
            "open_total": open_complaints.count(),
            "points": map_points(open_complaints, OVERVIEW_MAP_LIMIT, detail_url="manage:detail"),
            "statuses": statuses,
            "needs_review": counts.get(S.SUBMITTED, 0) + counts.get(S.REOPENED, 0),
            "unassigned": Complaint.objects.filter(status=S.UNDER_REVIEW, department__isnull=True).count(),
            "high_priority": Complaint.objects.filter(
                priority=Complaint.Priority.HIGH
            ).exclude(status__in=[S.RESOLVED, S.REJECTED]).count(),
            "departments": departments,
            "latest": Complaint.public_cards().filter(status__in=[S.SUBMITTED, S.REOPENED])[:6],
        },
    )


def _last_months(count=12):
    today = timezone.localdate()
    months = []
    year, month = today.year, today.month
    for _ in range(count):
        months.append(date(year, month, 1))
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return months[::-1]


@role_required(User.Role.ADMIN)
def analytics(request):
    complaints = Complaint.objects.all()
    total = complaints.count()
    resolved_at = Subquery(
        StatusHistory.objects.filter(complaint=OuterRef("pk"), new_status=S.RESOLVED)
        .order_by("-created_at").values("created_at")[:1]
    )
    resolved = list(complaints.filter(status=S.RESOLVED).annotate(resolved_at=resolved_at)
                    .values("department_id", "created_at", "resolved_at"))

    def avg_days(rows):
        days = [(r["resolved_at"] - r["created_at"]).total_seconds() / 86400 for r in rows if r["resolved_at"]]
        return round(sum(days) / len(days), 1) if days else None

    # Complaints per month, last 12 months (months with none show 0).
    months = _last_months()
    per_month = dict(
        complaints.filter(created_at__date__gte=months[0])
        .annotate(month=TruncMonth("created_at")).values_list("month").annotate(n=Count("id"))
    )
    per_month = {(m.date() if hasattr(m, "date") else m): n for m, n in per_month.items()}
    monthly = [{"label": m.strftime("%b %Y"), "count": per_month.get(m, 0)} for m in months]

    by_category = dict(complaints.values_list("category").annotate(n=Count("id")))
    by_status = dict(complaints.values_list("status").annotate(n=Count("id")))
    not_rejected = total - by_status.get(S.REJECTED, 0)

    departments = []
    for d in Department.objects.annotate(
        handled=Count("complaints"),
        open=Count("complaints", filter=Q(complaints__status__in=[S.ASSIGNED, S.IN_PROGRESS, S.REOPENED])),
        done=Count("complaints", filter=Q(complaints__status=S.RESOLVED)),
    ).order_by("name"):
        departments.append({
            "name": d.name, "handled": d.handled, "open": d.open, "resolved": d.done,
            "avg_days": avg_days([r for r in resolved if r["department_id"] == d.pk]),
        })

    return render(request, "dashboards/analytics.html", {
        "total": total,
        "resolution_rate": round(100 * by_status.get(S.RESOLVED, 0) / not_rejected) if not_rejected else None,
        "avg_days": avg_days(resolved),
        "avg_rating": Feedback.objects.aggregate(r=Avg("rating"))["r"],
        "monthly": monthly,
        "by_category": [{"label": label, "count": by_category.get(v, 0)} for v, label in Complaint.Category.choices],
        "by_status": [{"label": label, "count": by_status.get(v, 0)} for v, label in S.choices],
        "departments": departments,
    })
