"""
Municipalities and their departments.

The project starts with one municipality (Bharatpur, added by a data
migration). Departments belong to a municipality, so more municipalities can
be added later. Department staff are users with role "staff" whose
`department` field points here (see accounts.User).
"""

from django.core.validators import RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class Municipality(models.Model):
    name = models.CharField(max_length=120, unique=True)
    district = models.CharField(max_length=80)
    province = models.CharField(max_length=80)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "municipalities"

    def __str__(self):
        return self.name


class Department(models.Model):
    municipality = models.ForeignKey(Municipality, on_delete=models.PROTECT, related_name="departments")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(
        max_length=15, blank=True,
        validators=[RegexValidator(r"^[0-9+\- ]{6,15}$", "Enter a valid phone number.")],
    )
    is_active = models.BooleanField(default=True, help_text=_("Inactive departments cannot receive new assignments."))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["municipality", "name"], name="unique_department_per_municipality")
        ]

    def __str__(self):
        return self.name
