"""
Complaints reported by citizens.

Complaint + Location (Phase 3), ComplaintImage + StatusHistory (Phase 4).
Assignments, progress updates and feedback are added in later phases.
"""

import uuid
from pathlib import Path

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class Complaint(models.Model):
    class Category(models.TextChoices):
        ROADS = "roads", _("Roads and transportation")
        ELECTRICITY = "electricity", _("Electricity and public lighting")
        DRAINAGE = "drainage", _("Drainage and sanitation")
        WATER = "water", _("Water supply")
        FACILITIES = "facilities", _("Public facilities")
        OTHER = "other", _("Other infrastructure")

    class Status(models.TextChoices):
        SUBMITTED = "submitted", _("Submitted")
        UNDER_REVIEW = "under_review", _("Under Review")
        ASSIGNED = "assigned", _("Assigned")
        IN_PROGRESS = "in_progress", _("In Progress")
        RESOLVED = "resolved", _("Resolved")
        REOPENED = "reopened", _("Reopened")
        REJECTED = "rejected", _("Rejected")

    class Priority(models.TextChoices):
        LOW = "low", _("Low")
        MEDIUM = "medium", _("Medium")
        HIGH = "high", _("High")

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="complaints"
    )
    # Filled in automatically after the first save, e.g. NV-2026-000042.
    reference_number = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    title = models.CharField(max_length=150)
    description = models.TextField()
    category = models.CharField(max_length=20, choices=Category.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.MEDIUM)
    rejection_reason = models.TextField(blank=True)
    # Current assignment (the full assignment history is in the Assignment table).
    department = models.ForeignKey(
        "departments.Department", on_delete=models.PROTECT, null=True, blank=True, related_name="complaints"
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="assigned_complaints",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status"]), models.Index(fields=["category"])]

    def __str__(self):
        return f"{self.reference_number or 'New'} — {self.title}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.reference_number:
            self.reference_number = f"NV-{self.created_at:%Y}-{self.pk:06d}"
            super().save(update_fields=["reference_number"])

    @classmethod
    def public(cls):
        """Complaints that may be shown on public pages (rejected reports are hidden)."""
        return cls.objects.exclude(status=cls.Status.REJECTED)

    @classmethod
    def public_cards(cls):
        """Public complaints ready for cards: location, plus the citizen's photos as `cover_photos`."""
        initial = ComplaintImage.objects.filter(image_type=ComplaintImage.ImageType.INITIAL)
        return cls.public().select_related("location").prefetch_related(
            models.Prefetch("images", queryset=initial, to_attr="cover_photos")
        )


class Location(models.Model):
    """Where the problem is. Only the area/address is shown publicly, never the reporter."""

    complaint = models.OneToOneField(Complaint, on_delete=models.CASCADE, related_name="location")
    address = models.CharField(max_length=255, help_text=_("Street, landmark or area name"))
    ward_number = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(50)]
    )
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )

    def __str__(self):
        if self.ward_number:
            return f"{self.address}, Ward {self.ward_number}"
        return self.address


def complaint_image_path(instance, filename):
    """Save uploads under a random name, so the original file name is never used or exposed."""
    ext = Path(filename).suffix.lower()
    return f"complaints/{instance.complaint_id}/{uuid.uuid4().hex}{ext}"


class ComplaintImage(models.Model):
    class ImageType(models.TextChoices):
        INITIAL = "initial", _("Reported photo")
        PROGRESS = "progress", _("Progress photo")
        RESOLUTION = "resolution", _("After-repair photo")

    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to=complaint_image_path)
    image_type = models.CharField(max_length=20, choices=ImageType.choices, default=ImageType.INITIAL)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at"]

    def __str__(self):
        return f"{self.get_image_type_display()} for {self.complaint.reference_number}"


class StatusHistory(models.Model):
    """One row per status change. Shown to the citizen as the tracking timeline."""

    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="history")
    old_status = models.CharField(max_length=20, choices=Complaint.Status.choices, blank=True)
    new_status = models.CharField(max_length=20, choices=Complaint.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
        verbose_name_plural = "status history"

    def __str__(self):
        return f"{self.complaint.reference_number}: {self.old_status or '—'} → {self.new_status}"


class Assignment(models.Model):
    """One row each time an administrator assigns (or reassigns) a complaint."""

    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="assignments")
    department = models.ForeignKey("departments.Department", on_delete=models.PROTECT, related_name="assignments")
    staff = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="assignments"
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    note = models.TextField(blank=True)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-assigned_at", "-pk"]

    def __str__(self):
        return f"{self.complaint.reference_number} → {self.department}"


class ProgressUpdate(models.Model):
    """A note from department staff about the work (shown to the citizen)."""

    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="progress_updates")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]

    def __str__(self):
        return f"Update on {self.complaint.reference_number}"


class Feedback(models.Model):
    """The citizen's answer after a complaint is resolved: fixed or not, a rating and a comment."""

    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="feedback")
    citizen = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    is_resolved = models.BooleanField("the problem is fixed")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name_plural = "feedback"

    def __str__(self):
        return f"Feedback on {self.complaint.reference_number}"
