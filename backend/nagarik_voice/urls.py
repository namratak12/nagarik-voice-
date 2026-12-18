"""
Main URL configuration for Nagarik Voice.

Each app has its own urls.py; this file connects them to the website.
Docs: https://docs.djangoproject.com/en/6.0/topics/http/urls/
"""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),  # Django's built-in admin (for the developer/superuser)
    path("accounts/", include("accounts.urls")),  # register, login, logout, profile
    path("complaints/", include("complaints.urls")),  # public list, submit, my complaints
    path("dashboard/", include("dashboards.urls")),   # role dashboards
    path("manage/complaints/", include("complaints.manage_urls")),  # administrator: complaints
    path("manage/", include("departments.urls")),     # administrator: departments and staff
    path("work/", include("complaints.staff_urls")),  # department staff
    path("notifications/", include("notifications.urls")),
    path("i18n/", include("django.conf.urls.i18n")),  # language switch (English / नेपाली)
    path("", include("core.urls")),   # public website pages
]

# Uploaded photos under /media/. On by default while developing; in production
# set DJANGO_SERVE_MEDIA=False if a web server or storage service serves them.
if settings.SERVE_MEDIA:
    media_prefix = settings.MEDIA_URL.strip("/")
    urlpatterns += [
        re_path(rf"^{media_prefix}/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]
