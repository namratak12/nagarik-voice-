from django.urls import path

from . import views

# app_name lets templates refer to URLs as "core:home" instead of hard-coding "/".
app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("how-it-works/", views.how_it_works, name="how_it_works"),
    path("contact/", views.contact, name="contact"),
]
