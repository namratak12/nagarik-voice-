from django.contrib import admin

from .models import Assignment, Complaint, ComplaintImage, Location, StatusHistory


class AssignmentInline(admin.TabularInline):
    model = Assignment
    extra = 0
    readonly_fields = ("assigned_at",)
    fk_name = "complaint"


class LocationInline(admin.StackedInline):
    model = Location
    can_delete = False


class ComplaintImageInline(admin.TabularInline):
    model = ComplaintImage
    extra = 0
    readonly_fields = ("uploaded_at",)


class StatusHistoryInline(admin.TabularInline):
    model = StatusHistory
    extra = 0
    readonly_fields = ("created_at",)


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ("reference_number", "title", "category", "status", "priority", "created_at")
    search_fields = ("reference_number", "title", "description", "location__address")
    readonly_fields = ("reference_number", "created_at", "updated_at")
    autocomplete_fields = ("reporter",)
    list_filter = ("status", "category", "priority", "department")
    inlines = [LocationInline, ComplaintImageInline, AssignmentInline, StatusHistoryInline]
