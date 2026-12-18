from django.contrib import admin

from .models import Department, Municipality


@admin.register(Municipality)
class MunicipalityAdmin(admin.ModelAdmin):
    list_display = ("name", "district", "province", "is_active")


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "municipality", "contact_email", "is_active")
    list_filter = ("municipality", "is_active")
    search_fields = ("name",)
