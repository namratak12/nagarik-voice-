from django.urls import path

from . import views

app_name = "complaints"

urlpatterns = [
    path("", views.public_list, name="public_list"),
    path("map/", views.public_map, name="map"),
    path("new/", views.submit, name="submit"),
    path("mine/", views.my_list, name="my_list"),
    path("mine/<str:reference>/", views.my_detail, name="my_detail"),
    path("mine/<str:reference>/feedback/", views.feedback, name="feedback"),
]
