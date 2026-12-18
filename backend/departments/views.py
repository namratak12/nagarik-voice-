"""Department and staff management pages (government administrators only)."""

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _

from accounts.models import User
from accounts.permissions import role_required
from complaints.models import Complaint

from .forms import DepartmentForm, StaffCreateForm, StaffEditForm
from .models import Department

admin_only = role_required(User.Role.ADMIN)
OPEN = [Complaint.Status.ASSIGNED, Complaint.Status.IN_PROGRESS]


@admin_only
def department_list(request):
    departments = Department.objects.select_related("municipality").annotate(
        staff_count=Count("staff", filter=Q(staff__is_active=True), distinct=True),
        open_count=Count("complaints", filter=Q(complaints__status__in=OPEN), distinct=True),
    )
    return render(request, "departments/department_list.html", {"departments": departments})


@admin_only
def department_form(request, pk=None):
    department = get_object_or_404(Department, pk=pk) if pk else None
    form = DepartmentForm(request.POST or None, instance=department)
    if request.method == "POST" and form.is_valid():
        department = form.save()
        messages.success(request, _("Department “%(name)s” saved.") % {"name": department.name})
        return redirect("departments:list")
    return render(request, "departments/department_form.html", {"form": form, "department": department})


@admin_only
def staff_list(request):
    staff = User.objects.filter(role=User.Role.STAFF).select_related("department").annotate(
        open_count=Count("assigned_complaints", filter=Q(assigned_complaints__status__in=OPEN))
    ).order_by("department__name", "first_name")
    department_id = request.GET.get("department", "")
    if department_id.isdigit():
        staff = staff.filter(department_id=department_id)
    return render(
        request,
        "departments/staff_list.html",
        {"staff": staff, "departments": Department.objects.all(), "selected_department": department_id},
    )


@admin_only
def staff_create(request):
    form = StaffCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        messages.success(
            request, _("Staff account created for %(name)s. Share the password with them privately.") % {"name": user.get_full_name()}
        )
        return redirect("departments:staff_list")
    return render(request, "departments/staff_form.html", {"form": form, "creating": True})


@admin_only
def staff_edit(request, pk):
    member = get_object_or_404(User, pk=pk, role=User.Role.STAFF)
    form = StaffEditForm(request.POST or None, instance=member)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("%(name)s updated.") % {"name": member.get_full_name()})
        return redirect("departments:staff_list")
    return render(request, "departments/staff_form.html", {"form": form, "member": member})
