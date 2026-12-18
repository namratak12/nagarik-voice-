from django import forms
from django.contrib.auth.forms import UserCreationForm

from accounts.forms import EmailCleanMixin, StyledFormMixin
from accounts.models import User

from .models import Department, Municipality


class DepartmentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Department
        fields = ("municipality", "name", "description", "contact_email", "contact_phone", "is_active")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}
        labels = {"is_active": "Active (can receive new assignments)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["municipality"].queryset = Municipality.objects.filter(is_active=True)
        self.fields["municipality"].empty_label = None  # first municipality is pre-selected
        self.fields["is_active"].widget.attrs["class"] = "size-4 rounded border-line"


class StaffCreateForm(StyledFormMixin, EmailCleanMixin, UserCreationForm):
    """Administrator creates a department staff account with a first password."""

    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    department = forms.ModelChoiceField(queryset=Department.objects.filter(is_active=True))

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("first_name", "last_name", "email", "phone", "department")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.STAFF
        if commit:
            user.save()
        return user


class StaffEditForm(StyledFormMixin, EmailCleanMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    department = forms.ModelChoiceField(queryset=Department.objects.all())

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone", "department", "is_active")
        labels = {"is_active": "Active (can log in)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["is_active"].widget.attrs["class"] = "size-4 rounded border-line"
