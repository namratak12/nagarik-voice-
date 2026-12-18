"""Department staff pages: assigned work, progress updates and resolution."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Case, IntegerField, Value, When
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.utils.translation import gettext_lazy as _

from accounts.models import User
from accounts.permissions import role_required

from . import workflow
from .forms import ProgressForm, ResolveForm
from .models import Complaint

staff_only = role_required(User.Role.STAFF)
S = Complaint.Status
# High priority first, then oldest first.
PRIORITY_ORDER = Case(
    When(priority=Complaint.Priority.HIGH, then=Value(0)),
    When(priority=Complaint.Priority.MEDIUM, then=Value(1)),
    default=Value(2), output_field=IntegerField(),
)
TABS = {
    "open": (_("Open work"), workflow.STAFF_WORK_STATUSES),
    "resolved": (_("Resolved"), [S.RESOLVED]),
}


@staff_only
def work_list(request):
    tab = request.GET.get("tab", "open")
    if tab not in TABS:
        tab = "open"
    mine = request.GET.get("mine") == "1"
    complaints = Complaint.objects.filter(
        department_id=request.user.department_id, status__in=TABS[tab][1]
    ).select_related("location", "assigned_to").order_by(PRIORITY_ORDER, "created_at")
    if mine:
        complaints = complaints.filter(assigned_to=request.user)
    page = Paginator(complaints, 20).get_page(request.GET.get("page"))
    counts = {
        key: Complaint.objects.filter(department_id=request.user.department_id, status__in=statuses).count()
        for key, (_label, statuses) in TABS.items()
    }
    tabs = [(key, label, counts[key]) for key, (label, _statuses) in TABS.items()]
    return render(request, "complaints/work_list.html", {"page": page, "tab": tab, "tabs": tabs, "mine": mine})


def _get_complaint(request, reference):
    complaint = get_object_or_404(
        Complaint.objects.select_related("location", "department", "assigned_to"), reference_number=reference
    )
    try:
        workflow.check_staff_access(complaint, request.user)
    except ValidationError:
        raise Http404
    return complaint


def _render_detail(request, complaint, status=200, **forms):
    context = {
        "complaint": complaint,
        "images": complaint.images.all(),
        "history": complaint.history.all(),
        "updates": complaint.progress_updates.select_related("author"),
        "is_open": complaint.status in workflow.STAFF_WORK_STATUSES,
        "progress_form": forms.get("progress_form") or ProgressForm(),
        "resolve_form": forms.get("resolve_form") or ResolveForm(),
    }
    return render(request, "complaints/work_detail.html", context, status=status)


@staff_only
def work_detail(request, reference):
    return _render_detail(request, _get_complaint(request, reference))


@staff_only
@require_POST
def work_action(request, reference, action):
    complaint = _get_complaint(request, reference)

    if action == "start":
        try:
            workflow.start_work(complaint, request.user)
            messages.success(request, _("Work started."))
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        return redirect("work:detail", reference=reference)

    forms = {"progress": ("progress_form", ProgressForm), "resolve": ("resolve_form", ResolveForm)}
    if action not in forms:
        raise Http404
    form_name, form_class = forms[action]
    form = form_class(request.POST, request.FILES)
    if form.is_valid():
        data = form.cleaned_data
        try:
            if action == "progress":
                workflow.add_progress(complaint, request.user, data["note"], data["photos"])
                messages.success(request, _("Progress update added."))
            else:
                workflow.resolve(complaint, request.user, data["remarks"], data["photos"])
                messages.success(request, _("Marked as resolved. The citizen can now confirm the fix."))
            return redirect("work:detail", reference=reference)
        except ValidationError as error:
            form.add_error(None, error)
    complaint.refresh_from_db()
    return _render_detail(request, complaint, status=400, **{form_name: form})
