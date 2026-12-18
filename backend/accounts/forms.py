import hashlib

from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    UserCreationForm,
)
from django.core.cache import cache
from django.utils.translation import gettext_lazy as _

from .models import User


class StyledFormMixin:
    """Adds the shared Tailwind class to every input so all forms look the same."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "field-input")


class EmailCleanMixin:
    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        others = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise forms.ValidationError(_("An account with this email already exists."))
        return email


class CitizenRegistrationForm(StyledFormMixin, EmailCleanMixin, UserCreationForm):
    """Sign-up form. It always creates a citizen account (role cannot be chosen here)."""

    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("first_name", "last_name", "email", "phone")
        help_texts = {"phone": "Optional. 10-digit mobile number."}

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.CITIZEN
        if commit:
            user.save()
        return user


LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCK_MINUTES = 15


class LoginForm(StyledFormMixin, AuthenticationForm):
    """Login with email. After 5 wrong passwords the email is blocked for 15 minutes."""

    def clean_username(self):
        # The "username" field holds the email. Emails are stored in lower case.
        return self.cleaned_data["username"].strip().lower()

    def _attempts_key(self):
        email = (self.data.get("username") or "").strip().lower()
        return "login-failures:" + hashlib.sha256(email.encode()).hexdigest()

    def clean(self):
        key = self._attempts_key()
        if cache.get(key, 0) >= LOGIN_MAX_ATTEMPTS:
            raise forms.ValidationError(
                _("Too many failed login attempts. Please try again in %(minutes)s minutes.")
                % {"minutes": LOGIN_LOCK_MINUTES},
                code="locked",
            )
        try:
            cleaned = super().clean()
        except forms.ValidationError:
            # Count the failure; the counter expires 15 minutes after the first one.
            if not cache.add(key, 1, LOGIN_LOCK_MINUTES * 60):
                cache.incr(key)
            raise
        cache.delete(key)
        return cleaned


class ProfileForm(StyledFormMixin, EmailCleanMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone")


class StyledPasswordChangeForm(StyledFormMixin, PasswordChangeForm):
    pass
