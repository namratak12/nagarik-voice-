"""
The complaint workflow: who may move a complaint from which status to which.

All status changes go through `change_status` so that every change is checked
and recorded in StatusHistory (the citizen's tracking timeline).
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from notifications.services import admins, department_staff, notify

from .models import Assignment, Complaint, ComplaintImage, Feedback, ProgressUpdate, StatusHistory

S = Complaint.Status

# Status changes an administrator may make from the "Change status" form.
# "Assigned" is reached through the Assign form, and "Resolved" only by
# department staff with completion evidence (Phase 6).
ADMIN_TRANSITIONS = {
    S.SUBMITTED: [S.UNDER_REVIEW, S.REJECTED],
    S.UNDER_REVIEW: [S.REJECTED],
    S.ASSIGNED: [S.IN_PROGRESS, S.UNDER_REVIEW],
    S.IN_PROGRESS: [S.UNDER_REVIEW],
    S.RESOLVED: [S.REOPENED],
    S.REOPENED: [S.UNDER_REVIEW, S.REJECTED],
    S.REJECTED: [S.UNDER_REVIEW],
}

# Statuses from which a complaint can be assigned or reassigned.
ASSIGNABLE = [S.SUBMITTED, S.UNDER_REVIEW, S.REOPENED, S.ASSIGNED, S.IN_PROGRESS]


def allowed_admin_statuses(complaint):
    return ADMIN_TRANSITIONS.get(complaint.status, [])


@transaction.atomic
def change_status(complaint, new_status, user, remarks=""):
    """Move the complaint to `new_status`, check the rule, and record it in the history."""
    if new_status not in allowed_admin_statuses(complaint):
        raise ValidationError(
            _("Cannot change status from “%(old)s” to “%(new)s”.") % {"old": complaint.get_status_display(), "new": S(new_status).label}
        )
    if new_status == S.REJECTED:
        if not remarks.strip():
            raise ValidationError(_("A reason is required to reject a complaint."))
        complaint.rejection_reason = remarks.strip()
    elif complaint.status == S.REJECTED:
        complaint.rejection_reason = ""  # the rejection was undone

    old_status = complaint.status
    complaint.status = new_status
    complaint.save(update_fields=["status", "rejection_reason", "updated_at"])
    message = f"{complaint.reference_number}: status changed to {complaint.get_status_display()}."
    if new_status == S.REJECTED:
        message += f" Reason: {complaint.rejection_reason}"
    notify([complaint.reporter], message, complaint)
    if new_status == S.REOPENED and complaint.department_id:
        notify(department_staff(complaint), f"{complaint.reference_number} was reopened: the problem is not fixed.", complaint)
    return StatusHistory.objects.create(
        complaint=complaint, old_status=old_status, new_status=new_status,
        changed_by=user, remarks=remarks.strip(),
    )


@transaction.atomic
def assign(complaint, department, staff, user, note=""):
    """Assign to a department (and optionally one staff member). Status becomes Assigned."""
    if complaint.status not in ASSIGNABLE:
        raise ValidationError(_("A “%(status)s” complaint cannot be assigned.") % {"status": complaint.get_status_display()})
    if not department.is_active:
        raise ValidationError(_("This department is inactive."))
    if staff is not None and (staff.department_id != department.pk or not staff.is_active):
        raise ValidationError(_("The staff member must be an active member of the chosen department."))

    Assignment.objects.create(
        complaint=complaint, department=department, staff=staff, assigned_by=user, note=note.strip()
    )
    old_status = complaint.status
    complaint.department = department
    complaint.assigned_to = staff
    complaint.status = S.ASSIGNED
    complaint.save(update_fields=["department", "assigned_to", "status", "updated_at"])
    # The timeline is visible to the citizen, so it names the department, not the staff member.
    verb = "Reassigned" if old_status in (S.ASSIGNED, S.IN_PROGRESS) else "Assigned"
    notify([complaint.reporter], f"{complaint.reference_number}: {verb.lower()} to {department.name}.", complaint)
    notify(department_staff(complaint), f"New work: {complaint.reference_number} — {complaint.title}", complaint, exclude=user)
    return StatusHistory.objects.create(
        complaint=complaint, old_status=old_status, new_status=S.ASSIGNED, changed_by=user,
        remarks=f"{verb} to {department.name}.",
    )


# --- Department staff actions ----------------------------------------------

STAFF_WORK_STATUSES = [S.ASSIGNED, S.IN_PROGRESS]


def check_staff_access(complaint, user):
    if not user.is_department_staff or complaint.department_id is None or complaint.department_id != user.department_id:
        raise ValidationError(_("This complaint is not assigned to your department."))


def _save_photos(complaint, photos, user, image_type):
    for photo in photos:
        ComplaintImage.objects.create(complaint=complaint, image=photo, uploaded_by=user, image_type=image_type)


@transaction.atomic
def start_work(complaint, user):
    check_staff_access(complaint, user)
    if complaint.status != S.ASSIGNED:
        raise ValidationError(_("Only assigned complaints can be started."))
    complaint.status = S.IN_PROGRESS
    complaint.save(update_fields=["status", "updated_at"])
    notify([complaint.reporter], f"{complaint.reference_number}: work has started.", complaint)
    return StatusHistory.objects.create(
        complaint=complaint, old_status=S.ASSIGNED, new_status=S.IN_PROGRESS, changed_by=user,
        remarks="The department has started work.",
    )


@transaction.atomic
def add_progress(complaint, user, note, photos=()):
    check_staff_access(complaint, user)
    if complaint.status not in STAFF_WORK_STATUSES:
        raise ValidationError(_("Progress can only be added while the work is open."))
    _save_photos(complaint, photos, user, ComplaintImage.ImageType.PROGRESS)
    notify([complaint.reporter], f"{complaint.reference_number}: new progress update.", complaint)
    return ProgressUpdate.objects.create(complaint=complaint, author=user, note=note.strip())


@transaction.atomic
def resolve(complaint, user, remarks, photos):
    """Resolution integrity: remarks and at least one after-repair photo are required."""
    check_staff_access(complaint, user)
    if complaint.status not in STAFF_WORK_STATUSES:
        raise ValidationError(_("Only open work can be marked resolved."))
    if not remarks.strip() or not photos:
        raise ValidationError(_("Completion remarks and at least one after-repair photo are required."))
    _save_photos(complaint, photos, user, ComplaintImage.ImageType.RESOLUTION)
    old_status = complaint.status
    complaint.status = S.RESOLVED
    complaint.save(update_fields=["status", "updated_at"])
    notify([complaint.reporter], f"{complaint.reference_number} is resolved. Please confirm whether it is fixed.", complaint)
    notify(admins(), f"{complaint.reference_number} was marked resolved by {complaint.department}.", complaint)
    return StatusHistory.objects.create(
        complaint=complaint, old_status=old_status, new_status=S.RESOLVED, changed_by=user, remarks=remarks.strip(),
    )


# --- Citizen feedback ------------------------------------------------------


def can_give_feedback(complaint, user):
    """Once per resolution: only the reporter, only while Resolved, only if not answered yet."""
    if complaint.status != S.RESOLVED or complaint.reporter_id != user.pk:
        return False
    resolved = complaint.history.filter(new_status=S.RESOLVED).order_by("-created_at", "-pk").first()
    answered = complaint.feedback.all()
    if resolved:
        answered = answered.filter(created_at__gte=resolved.created_at)
    return not answered.exists()


@transaction.atomic
def give_feedback(complaint, user, is_resolved, rating, comment=""):
    if not can_give_feedback(complaint, user):
        raise ValidationError(_("Feedback cannot be given for this complaint now."))
    if not is_resolved and not comment.strip():
        raise ValidationError(_("Please describe what is still wrong."))
    feedback = Feedback.objects.create(
        complaint=complaint, citizen=user, is_resolved=is_resolved, rating=rating, comment=comment.strip()
    )
    if is_resolved:
        notify(admins(), f"{complaint.reference_number}: the citizen confirmed the fix ({rating}/5).", complaint)
        return feedback

    # Not fixed: reopen so the administrator can review and reassign it.
    complaint.status = S.REOPENED
    complaint.save(update_fields=["status", "updated_at"])
    StatusHistory.objects.create(
        complaint=complaint, old_status=S.RESOLVED, new_status=S.REOPENED, changed_by=user,
        remarks=f"The citizen reports the problem is not fixed: {comment.strip()}",
    )
    message = f"{complaint.reference_number} was reopened by the citizen: the problem is not fixed."
    notify(admins(), message, complaint)
    if complaint.department_id:
        notify(department_staff(complaint), message, complaint)
    return feedback
