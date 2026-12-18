"""Create notifications. Each recipient gets a link to the page for their role."""

from django.conf import settings
from django.core.mail import send_mass_mail
from django.urls import reverse

from accounts.models import User

from .models import Notification


def complaint_url(user, complaint):
    if user.is_government_admin:
        return reverse("manage:detail", args=[complaint.reference_number])
    if user.is_department_staff:
        return reverse("work:detail", args=[complaint.reference_number])
    return reverse("complaints:my_detail", args=[complaint.reference_number])


def notify(users, message, complaint=None, exclude=None):
    """Send `message` to each user (skipping `exclude`, usually the person who acted)."""
    seen = set()
    rows = []
    for user in users:
        if user is None or user.pk in seen or (exclude is not None and user.pk == exclude.pk):
            continue
        seen.add(user.pk)
        rows.append(Notification(
            recipient=user, message=message[:255], complaint=complaint,
            url=complaint_url(user, complaint) if complaint else "",
        ))
    Notification.objects.bulk_create(rows)
    _email(rows)


def _email(rows):
    """Also send each notification by email. A mail problem never breaks the action itself."""
    emails = [
        (
            f"Nagarik Voice: {n.message[:80]}",
            f"{n.message}\n\n" + (f"Open: {settings.SITE_URL}{n.url}\n" if n.url else ""),
            settings.DEFAULT_FROM_EMAIL,
            [n.recipient.email],
        )
        for n in rows
        if n.recipient.email
    ]
    if emails:
        send_mass_mail(emails, fail_silently=True)


def admins():
    return User.objects.filter(role=User.Role.ADMIN, is_active=True)


def department_staff(complaint):
    """The assigned staff member, or everyone in the department if nobody is named."""
    if complaint.assigned_to_id:
        return [complaint.assigned_to]
    return User.objects.filter(role=User.Role.STAFF, is_active=True, department_id=complaint.department_id)
