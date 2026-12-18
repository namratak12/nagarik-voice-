from django.urls import path

from . import views

app_name = "dashboards"

urlpatterns = [
    path("", views.home, name="home"),
    path("citizen/", views.citizen, name="citizen"),
    path("admin/", views.admin, name="admin"),
    path("admin/analytics/", views.analytics, name="analytics"),
]
