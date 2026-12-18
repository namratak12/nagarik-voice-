"""Department staff pages, served under /work/."""

from django.urls import path

from . import staff_views

app_name = "work"

urlpatterns = [
    path("", staff_views.work_list, name="list"),
    path("<str:reference>/", staff_views.work_detail, name="detail"),
    path("<str:reference>/<str:action>/", staff_views.work_action, name="action"),
]
