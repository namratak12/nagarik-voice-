from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.utils.translation import gettext_lazy as _

from accounts.models import User
from accounts.permissions import role_required

from notifications.services import admins, notify

from . import workflow
from .forms import ComplaintForm, FeedbackForm
from .maps import map_points
from .models import Complaint, ComplaintImage, Location, StatusHistory

PUBLIC_STATUSES = [s for s in Complaint.Status if s != Complaint.Status.REJECTED]


def _public_filtered(request):
    """Public complaints with the category / status / search / ward filters applied."""
    complaints = Complaint.public_cards()
    filters = {key: request.GET.get(key, "").strip() for key in ("category", "status", "q", "ward")}
    if filters["category"] in Complaint.Category.values:
        complaints = complaints.filter(category=filters["category"])
    else:
        filters["category"] = ""
    if filters["status"] in [s.value for s in PUBLIC_STATUSES]:
        complaints = complaints.filter(status=filters["status"])
    else:
        filters["status"] = ""
    if filters["ward"].isdigit():
        complaints = complaints.filter(location__ward_number=int(filters["ward"]))
    else:
        filters["ward"] = ""
    if filters["q"]:
        q = filters["q"]
        complaints = complaints.filter(
            Q(reference_number__icontains=q) | Q(title__icontains=q) | Q(location__address__icontains=q)
        )
    query = request.GET.copy()
    query.pop("page", None)
    return complaints, {
        "filters": filters,
        "querystring": query.urlencode(),
        "categories": Complaint.Category.choices,
        "statuses": [(s.value, s.label) for s in PUBLIC_STATUSES],
    }


def public_list(request):
    """Public complaints page: issue summaries only. Reporter details are never shown."""
    complaints, context = _public_filtered(request)
    context["page"] = Paginator(complaints, 12).get_page(request.GET.get("page"))
    return render(request, "complaints/public_list.html", context)


PUBLIC_MAP_LIMIT = 1000  # most markers on the public map


def public_map(request):
    """Public issue map. Only non-personal fields are sent to the browser."""
    complaints, context = _public_filtered(request)
    context["points"] = map_points(complaints, PUBLIC_MAP_LIMIT)
    return render(request, "complaints/public_map.html", context)


@role_required(User.Role.CITIZEN)
def submit(request):
    form = ComplaintForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        # Everything is saved together: if one part fails, nothing is saved.
        with transaction.atomic():
            complaint = Complaint.objects.create(
                reporter=request.user,
                title=data["title"],
                description=data["description"],
                category=data["category"],
            )
            Location.objects.create(
                complaint=complaint,
                address=data["address"],
                ward_number=data["ward_number"],
                latitude=data["latitude"],
                longitude=data["longitude"],
            )
            for photo in data["photos"]:
                ComplaintImage.objects.create(
                    complaint=complaint, image=photo, uploaded_by=request.user,
                    image_type=ComplaintImage.ImageType.INITIAL,
                )
            StatusHistory.objects.create(
                complaint=complaint, new_status=Complaint.Status.SUBMITTED,
                changed_by=request.user, remarks="Complaint submitted by the citizen.",
            )
            notify([request.user], f"{complaint.reference_number}: your complaint was submitted.", complaint)
            notify(admins(), f"New complaint {complaint.reference_number}: {complaint.title}", complaint)
        messages.success(
            request, _("Your complaint has been submitted. Reference number: %(ref)s") % {"ref": complaint.reference_number}
        )
        return redirect("complaints:my_detail", reference=complaint.reference_number)
    return render(request, "complaints/submit.html", {"form": form})


@role_required(User.Role.CITIZEN)
def my_list(request):
    return citizen_home(request)


OPEN_STATUSES = [
    Complaint.Status.SUBMITTED, Complaint.Status.UNDER_REVIEW, Complaint.Status.ASSIGNED,
    Complaint.Status.IN_PROGRESS, Complaint.Status.REOPENED,
]


def citizen_home(request):
    """The citizen's one page: a few counts and their complaints, with simple All / Open / Resolved tabs.

    Used by both the citizen dashboard and "My complaints". The caller checks that the user is a citizen.
    """
    mine = request.user.complaints.all()
    stats = mine.aggregate(
        total=Count("id"),
        open=Count("id", filter=Q(status__in=OPEN_STATUSES)),
        resolved=Count("id", filter=Q(status=Complaint.Status.RESOLVED)),
        rejected=Count("id", filter=Q(status=Complaint.Status.REJECTED)),
    )
    complaints = mine.select_related("location")
    status = request.GET.get("status", "")
    if status == "open":
        complaints = complaints.filter(status__in=OPEN_STATUSES)
    elif status in Complaint.Status.values:
        complaints = complaints.filter(status=status)
    else:
        status = ""
    page = Paginator(complaints, 10).get_page(request.GET.get("page"))
    tabs = [("", _("All"), stats["total"]), ("open", _("Open"), stats["open"]), ("resolved", _("Resolved"), stats["resolved"])]
    return render(
        request,
        "dashboards/citizen.html",
        {"stats": stats, "page": page, "tabs": tabs, "selected_status": status},
    )


def _my_complaint(request, reference):
    # Filtering by reporter means a citizen can never open someone else's complaint (404).
    return get_object_or_404(
        Complaint.objects.select_related("location", "department"), reference_number=reference, reporter=request.user
    )


def _render_my_detail(request, complaint, feedback_form=None, status=200):
    can_feedback = workflow.can_give_feedback(complaint, request.user)
    return render(
        request,
        "complaints/my_detail.html",
        {
            "complaint": complaint,
            "images": complaint.images.all(),
            "history": complaint.history.select_related("changed_by"),
            "updates": complaint.progress_updates.select_related("author"),
            "feedback_list": complaint.feedback.all(),
            "feedback_form": (feedback_form or FeedbackForm()) if can_feedback else None,
        },
        status=status,
    )


@role_required(User.Role.CITIZEN)
def my_detail(request, reference):
    return _render_my_detail(request, _my_complaint(request, reference))


@role_required(User.Role.CITIZEN)
@require_POST
def feedback(request, reference):
    complaint = _my_complaint(request, reference)
    form = FeedbackForm(request.POST)
    if form.is_valid():
        data = form.cleaned_data
        try:
            workflow.give_feedback(complaint, request.user, data["is_resolved"], data["rating"], data["comment"])
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
            return redirect("complaints:my_detail", reference=reference)
        if data["is_resolved"]:
            messages.success(request, _("Thank you for confirming the fix."))
        else:
            messages.success(request, _("Thank you. The complaint has been reopened for review."))
        return redirect("complaints:my_detail", reference=reference)
    return _render_my_detail(request, complaint, feedback_form=form, status=400)
