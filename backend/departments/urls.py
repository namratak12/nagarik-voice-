from django.urls import path

from . import views

app_name = "departments"

urlpatterns = [
    path("departments/", views.department_list, name="list"),
    path("departments/new/", views.department_form, name="create"),
    path("departments/<int:pk>/edit/", views.department_form, name="edit"),
    path("staff/", views.staff_list, name="staff_list"),
    path("staff/new/", views.staff_create, name="staff_create"),
    path("staff/<int:pk>/edit/", views.staff_edit, name="staff_edit"),
]
