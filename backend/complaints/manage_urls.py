"""Administrator complaint pages, served under /manage/complaints/."""

from django.urls import path

from . import manage_views

app_name = "manage"

urlpatterns = [
    path("", manage_views.manage_list, name="list"),
    path("export.csv", manage_views.export_csv, name="export"),
    path("map/", manage_views.manage_map, name="map"),
    path("<str:reference>/", manage_views.manage_detail, name="detail"),
    path("<str:reference>/<str:action>/", manage_views.manage_action, name="action"),
]
