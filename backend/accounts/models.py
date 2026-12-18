"""
User accounts for Nagarik Voice.

One custom User model is used for all three kinds of people. The `role` field
says which kind of account it is: citizen, government administrator or
department staff. People log in with their email address (there is no
separate username).
"""

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    """Creates users. Needed because we log in with email instead of a username."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)  # stores a secure hash, never the plain password
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("role", User.Role.CITIZEN)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        """Used by `manage.py createsuperuser`. A superuser is a government administrator."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.ADMIN)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


phone_validator = RegexValidator(
    regex=r"^9\d{9}$",
    message="Enter a 10-digit mobile number, for example 98XXXXXXXX.",
)


class User(AbstractUser):
    class Role(models.TextChoices):
        CITIZEN = "citizen", _("Citizen")
        ADMIN = "admin", _("Government administrator")
        STAFF = "staff", _("Department staff")

    username = None  # we use email instead
    email = models.EmailField("email address", unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CITIZEN)
    phone = models.CharField(
        "phone number", max_length=10, blank=True, validators=[phone_validator]
    )
    # Only used for department staff.
    department = models.ForeignKey(
        "departments.Department", on_delete=models.PROTECT, null=True, blank=True, related_name="staff"
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []  # createsuperuser asks only for email and password

    objects = UserManager()

    class Meta:
        ordering = ["email"]

    def __str__(self):
        return self.get_full_name() or self.email

    def save(self, *args, **kwargs):
        # Store emails in lower case so "Ram@Mail.com" and "ram@mail.com" are the same account.
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    @property
    def is_citizen(self):
        return self.role == self.Role.CITIZEN

    @property
    def is_government_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def is_department_staff(self):
        return self.role == self.Role.STAFF
