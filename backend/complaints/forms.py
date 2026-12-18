from decimal import Decimal

from django import forms
from django.core.validators import MaxValueValidator, MinValueValidator
from django.utils.translation import gettext_lazy as _

from accounts.forms import StyledFormMixin
from accounts.models import User
from departments.models import Department

from .models import Complaint

MAX_PHOTOS = 3
MAX_PHOTO_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}

# Rough box around Nepal. Locations outside it are rejected.
NEPAL_LAT = (Decimal("26.3"), Decimal("30.5"))
NEPAL_LNG = (Decimal("80.0"), Decimal("88.3"))
NEPALI_TYPING = {"data-nepali-typing": ""}  # Roman → Nepali typing (static/js/nepali-typing.js)


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    """An image field that accepts several files. Each one is checked by Pillow."""

    def __init__(self, *args, max_files=MAX_PHOTOS, **kwargs):
        self.max_files = max_files
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        files = [f for f in (data if isinstance(data, (list, tuple)) else [data]) if f]
        if not files:
            if self.required:
                raise forms.ValidationError(_("Please add at least one photo."), code="required")
            return []
        if len(files) > self.max_files:
            raise forms.ValidationError(_("You can upload at most %(count)s photos.") % {"count": self.max_files}, code="max_files")

        cleaned = []
        for f in files:
            if f.size > MAX_PHOTO_SIZE:
                raise forms.ValidationError(_("“%(name)s” is larger than 5 MB.") % {"name": f.name}, code="file_too_large")
            image_file = super().clean(f, initial)  # Pillow opens and verifies the file
            if image_file.image.format not in ALLOWED_IMAGE_FORMATS:
                raise forms.ValidationError(
                    _("“%(name)s” is not a JPEG, PNG or WebP image.") % {"name": f.name}, code="invalid_format"
                )
            cleaned.append(image_file)
        return cleaned


class ComplaintForm(StyledFormMixin, forms.Form):
    title = forms.CharField(max_length=150, widget=forms.TextInput(attrs=NEPALI_TYPING), help_text=_("A short summary, e.g. “Deep pothole near Narayangadh Chowk”."))
    category = forms.ChoiceField(choices=[("", "Choose a category")] + Complaint.Category.choices)
    description = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 5, **NEPALI_TYPING}),
        max_length=3000,
        help_text=_("What is the problem, how serious is it, and since when?"),
    )
    photos = MultipleImageField(label="", help_text=_("1 to 3 photos, up to 5 MB each"))
    address = forms.CharField(max_length=255, label=_("Address or landmark"), widget=forms.TextInput(attrs=NEPALI_TYPING))
    ward_number = forms.IntegerField(
        required=False, validators=[MinValueValidator(1), MaxValueValidator(50)], label=_("Ward number")
    )
    latitude = forms.DecimalField(
        max_digits=9, decimal_places=6,
        error_messages={"required": "Mark the location on the map or use your current location."},
    )
    longitude = forms.DecimalField(
        max_digits=9, decimal_places=6,
        error_messages={"required": "Mark the location on the map or use your current location."},
    )

    def clean(self):
        cleaned = super().clean()
        lat, lng = cleaned.get("latitude"), cleaned.get("longitude")
        if lat is None or lng is None:
            return cleaned
        if not (NEPAL_LAT[0] <= lat <= NEPAL_LAT[1] and NEPAL_LNG[0] <= lng <= NEPAL_LNG[1]):
            self.add_error(None, _("The selected location is outside Nepal. Please mark the correct place on the map."))
        return cleaned


# --- Administrator forms -----------------------------------------------------


class StatusChangeForm(StyledFormMixin, forms.Form):
    new_status = forms.ChoiceField(label=_("New status"))
    remarks = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3}), required=False, max_length=2000,
        help_text=_("Shown to the citizen on the tracking timeline. Required when rejecting."),
    )

    def __init__(self, *args, allowed=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_status"].choices = [(s.value, s.label) for s in allowed]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("new_status") == Complaint.Status.REJECTED and not cleaned.get("remarks", "").strip():
            self.add_error("remarks", _("Please give the reason for rejecting this complaint."))
        return cleaned


class PriorityForm(StyledFormMixin, forms.Form):
    priority = forms.ChoiceField(choices=Complaint.Priority.choices)


class AssignForm(StyledFormMixin, forms.Form):
    department = forms.ModelChoiceField(queryset=None, empty_label=_("Choose a department"))
    staff = forms.ChoiceField(
        required=False, label=_("Staff member"),
        help_text=_("Optional. Leave empty to let the department decide who does the work."),
    )
    note = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 2}), required=False, max_length=1000,
        help_text=_("Internal note for the department (not shown to the citizen)."),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        departments = Department.objects.filter(is_active=True)
        self.fields["department"].queryset = departments
        staff = User.objects.filter(role=User.Role.STAFF, is_active=True, department__in=departments)
        self._staff = {str(u.pk): u for u in staff}
        groups = {}
        for u in staff.select_related("department").order_by("department__name", "first_name"):
            groups.setdefault(u.department.name, []).append((str(u.pk), u.get_full_name() or u.email))
        self.fields["staff"].choices = [("", _("No specific person"))] + list(groups.items())

    def clean_staff(self):
        value = self.cleaned_data.get("staff")
        return self._staff.get(value) if value else None

    def clean(self):
        cleaned = super().clean()
        department, staff = cleaned.get("department"), cleaned.get("staff")
        if department and staff and staff.department_id != department.pk:
            self.add_error("staff", _("%(staff)s is not a member of %(department)s.") % {"staff": staff, "department": department})
        return cleaned


# --- Department staff forms --------------------------------------------------


class ProgressForm(StyledFormMixin, forms.Form):
    note = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3}), max_length=2000, label=_("Progress note"),
        help_text=_("Shown to the citizen."),
    )
    photos = MultipleImageField(required=False, help_text=_("Up to 3 photos, 5 MB each"))


class ResolveForm(StyledFormMixin, forms.Form):
    remarks = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3}), max_length=2000, label=_("Completion details"),
        help_text=_("What was done to fix the problem. Shown to the citizen."),
    )
    photos = MultipleImageField(label=_("After-repair photos"), help_text=_("1 to 3 photos, 5 MB each"))


# --- Citizen feedback --------------------------------------------------------


class FeedbackForm(forms.Form):
    is_resolved = forms.TypedChoiceField(
        label=_("Is the problem fixed?"), widget=forms.RadioSelect,
        choices=[("yes", "Yes, it is fixed"), ("no", "No, it is still a problem")],
        coerce=lambda v: v == "yes",
    )
    rating = forms.TypedChoiceField(
        label=_("How satisfied are you with how it was handled?"),
        choices=[("", _("Choose a rating"))] + [(str(i), f"{i} / 5") for i in range(5, 0, -1)], coerce=int,
    )
    comment = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3, "class": "field-input", **NEPALI_TYPING}), required=False, max_length=2000,
        help_text=_("Required if the problem is not fixed."),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["rating"].widget.attrs["class"] = "field-input"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("is_resolved") is False and not cleaned.get("comment", "").strip():
            self.add_error("comment", _("Please describe what is still wrong."))
        return cleaned
