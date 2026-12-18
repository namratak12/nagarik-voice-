"""Complaint management pages for government administrators."""

import csv

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from accounts.models import User
from accounts.permissions import role_required
from departments.models import Department

from . import workflow
from .duplicates import possible_duplicates
from .forms import AssignForm, PriorityForm, StatusChangeForm
from .maps import map_points
from .models import Complaint

admin_only = role_required(User.Role.ADMIN)
S = Complaint.Status

# Quick tabs on the "All complaints" page.
QUEUES = {
    "needs_review": (_("Needs review"), [S.SUBMITTED, S.REOPENED]),
    "review": (_("Under review"), [S.UNDER_REVIEW]),
    "active": (_("Being worked on"), [S.ASSIGNED, S.IN_PROGRESS]),
}


def filter_complaints(params):
    """Apply the "All complaints" filters. Returns (queryset, cleaned filter values)."""
    complaints = Complaint.objects.select_related("location", "department", "assigned_to")
    filters = {key: params.get(key, "").strip() for key in
               ("queue", "status", "category", "priority", "department", "q", "date_from", "date_to")}
    if filters["queue"] in QUEUES:
        complaints = complaints.filter(status__in=QUEUES[filters["queue"]][1])
    else:
        filters["queue"] = ""
    for field, choices in (("status", S.values), ("category", Complaint.Category.values),
                           ("priority", Complaint.Priority.values)):
        if filters[field] in choices:
            complaints = complaints.filter(**{field: filters[field]})
        else:
            filters[field] = ""
    if filters["department"] == "none":
        complaints = complaints.filter(department__isnull=True)
    elif filters["department"].isdigit():
        complaints = complaints.filter(department_id=filters["department"])
    else:
        filters["department"] = ""
    for key, lookup in (("date_from", "created_at__date__gte"), ("date_to", "created_at__date__lte")):
        try:
            day = parse_date(filters[key]) if filters[key] else None
        except ValueError:  # e.g. 2026-13-40
            day = None
        if day:
            complaints = complaints.filter(**{lookup: day})
        else:
            filters[key] = ""
    if filters["q"]:
        q = filters["q"]
        complaints = complaints.filter(
            Q(reference_number__icontains=q) | Q(title__icontains=q) | Q(location__address__icontains=q)
        )
    return complaints, filters


def _filter_context(request, filters):
    """Context for the shared filter form (complaints/_manage_filters.html)."""
    query = request.GET.copy()
    query.pop("page", None)
    return {
        "filters": filters,
        "querystring": query.urlencode(),
        "statuses": S.choices,
        "categories": Complaint.Category.choices,
        "priorities": Complaint.Priority.choices,
        "departments": Department.objects.all(),
    }


@admin_only
def manage_list(request):
    complaints, filters = filter_complaints(request.GET)
    context = _filter_context(request, filters)
    context["page"] = Paginator(complaints, 20).get_page(request.GET.get("page"))
    context["queues"] = [
        (key, label, Complaint.objects.filter(status__in=st).count()) for key, (label, st) in QUEUES.items()
    ]
    return render(request, "complaints/manage_list.html", context)


MAP_LIMIT = 2000  # most markers drawn at once; filters narrow it down


@admin_only
def manage_map(request):
    """All complaints with a location on one map (rejected ones too), using the same filters as the list."""
    complaints, filters = filter_complaints(request.GET)
    located = complaints.filter(location__latitude__isnull=False)
    context = _filter_context(request, filters)
    context["total"] = located.count()
    context["points"] = map_points(located, MAP_LIMIT, detail_url="manage:detail")
    return render(request, "complaints/manage_map.html", context)


@admin_only
def export_csv(request):
    """Download the filtered complaints as a CSV file (opens in Excel)."""
    complaints, _ = filter_complaints(request.GET)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="nagarik-voice-complaints-{timezone.localdate()}.csv"'
    response.write("\ufeff")  # lets Excel read Nepali text correctly
    writer = csv.writer(response)
    writer.writerow(["Reference", "Title", "Category", "Status", "Priority", "Department", "Assigned to",
                     "Address", "Ward", "Latitude", "Longitude", "Submitted", "Last updated"])
    for c in complaints.iterator(chunk_size=500):
        loc = getattr(c, "location", None)
        writer.writerow([
            c.reference_number, _safe(c.title), c.get_category_display(), c.get_status_display(),
            c.get_priority_display(), c.department or "", c.assigned_to or "",
            _safe(loc.address) if loc else "", loc.ward_number or "" if loc else "",
            loc.latitude if loc else "", loc.longitude if loc else "",
            timezone.localtime(c.created_at).strftime("%Y-%m-%d %H:%M"),
            timezone.localtime(c.updated_at).strftime("%Y-%m-%d %H:%M"),
        ])
    return response


def _safe(text):
    """Stop spreadsheet programs from running text that starts like a formula."""
    return f"'{text}" if text and text[0] in "=+-@\t\r" else text


def _detail_context(complaint, **forms):
    context = {
        "complaint": complaint,
        "images": complaint.images.all(),
        "history": complaint.history.select_related("changed_by"),
        "updates": complaint.progress_updates.select_related("author"),
        "feedback_list": complaint.feedback.all(),
        "duplicates": possible_duplicates(complaint),
        "assignments": complaint.assignments.select_related("department", "staff", "assigned_by"),
        "can_assign": complaint.status in workflow.ASSIGNABLE,
        "status_form": StatusChangeForm(allowed=workflow.allowed_admin_statuses(complaint)),
        "priority_form": PriorityForm(initial={"priority": complaint.priority}),
        "assign_form": AssignForm(initial={
            "department": complaint.department_id,
            "staff": str(complaint.assigned_to_id) if complaint.assigned_to_id else "",
        }),
    }
    context.update(forms)
    return context


@admin_only
def manage_detail(request, reference):
    complaint = get_object_or_404(
        Complaint.objects.select_related("location", "reporter", "department", "assigned_to"),
        reference_number=reference,
    )
    return render(request, "complaints/manage_detail.html", _detail_context(complaint))


@admin_only
@require_POST
def manage_action(request, reference, action):
    complaint = get_object_or_404(Complaint, reference_number=reference)
    forms = {}

    if action == "status":
        form = StatusChangeForm(request.POST, allowed=workflow.allowed_admin_statuses(complaint))
        if form.is_valid():
            try:
                workflow.change_status(complaint, form.cleaned_data["new_status"], request.user, form.cleaned_data["remarks"])
                messages.success(request, _("Status changed to “%(status)s”.") % {"status": complaint.get_status_display()})
                return redirect("manage:detail", reference=reference)
            except ValidationError as error:
                form.add_error(None, error)
        forms["status_form"] = form

    elif action == "priority":
        form = PriorityForm(request.POST)
        if form.is_valid():
            complaint.priority = form.cleaned_data["priority"]
            complaint.save(update_fields=["priority", "updated_at"])
            messages.success(request, _("Priority set to %(priority)s.") % {"priority": complaint.get_priority_display()})
            return redirect("manage:detail", reference=reference)
        forms["priority_form"] = form

    elif action == "assign":
        form = AssignForm(request.POST)
        if form.is_valid():
            try:
                workflow.assign(
                    complaint, form.cleaned_data["department"], form.cleaned_data["staff"],
                    request.user, form.cleaned_data["note"],
                )
                messages.success(request, _("Assigned to %(department)s.") % {"department": complaint.department})
                return redirect("manage:detail", reference=reference)
            except ValidationError as error:
                form.add_error(None, error)
        forms["assign_form"] = form
    else:
        return redirect("manage:detail", reference=reference)

    messages.error(request, _("Please correct the errors below."))
    complaint.refresh_from_db()
    return render(request, "complaints/manage_detail.html", _detail_context(complaint, **forms), status=400)
