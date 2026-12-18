"""Adds the first municipality, Bharatpur. Departments are created by the administrator."""

from django.db import migrations


def add_bharatpur(apps, schema_editor):
    Municipality = apps.get_model("departments", "Municipality")
    Municipality.objects.get_or_create(
        name="Bharatpur Metropolitan City",
        defaults={"district": "Chitwan", "province": "Bagmati"},
    )


def remove_bharatpur(apps, schema_editor):
    Municipality = apps.get_model("departments", "Municipality")
    Municipality.objects.filter(name="Bharatpur Metropolitan City", departments__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("departments", "0001_initial")]

    operations = [migrations.RunPython(add_bharatpur, remove_bharatpur)]
